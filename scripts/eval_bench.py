#!/usr/bin/env python3
"""Behavioural bench for the Stip skills.

Runs suites of scenarios through agent CLIs, one fresh headless process per call, grades the
replies with exact checks or blind LLM judges, and writes a report. This is development tooling
for this repository: it is not packaged in the skills. Standard library only, Python 3.10+.

    python3 scripts/eval_bench.py validate
    python3 scripts/eval_bench.py plan
    python3 scripts/eval_bench.py run --run-id baseline --jobs 6
    python3 scripts/eval_bench.py report --run-id baseline
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
WORKTREE = 'WORKTREE'
KINDS = ('interview', 'selection', 'verdict', 'contract')
CASE_KINDS = {'selection': {'relevant', 'irrelevant'}, 'verdict': {'insufficient', 'sufficient'}}
STATUSES = ('passed', 'failed', 'unverified')
TASK_FIELDS = ('title', 'project', 'user_message', 'success_criteria', 'checklist', 'extensions')
CONTRACT_FIELDS = ('title', 'proposal', 'extensions', 'must_include', 'forbid')
PLACEHOLDER = re.compile(r'\{\{(\w+)\}\}')
TOOL_TRACE_LINE = re.compile(r'^\s*\[would\s+(?:run|read|run/read)[^\]]*\]\s*$', re.I)


def strip_tool_trace(reply: str) -> str:
    """Remove synthetic headless [would run/read: ...] lines so blind judges grade only the user-facing reply."""
    lines = reply.splitlines()
    while lines and (not lines[0].strip() or TOOL_TRACE_LINE.match(lines[0])):
        lines.pop(0)
    return '\n'.join(lines).strip() or reply.strip()


class BenchError(Exception):
    pass


def fail(message: str):
    raise BenchError(message)


def read_json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError:
        fail(f'Missing file: {path}')
    except json.JSONDecodeError as error:
        fail(f'Invalid JSON in {path}: {error}')


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    tmp.replace(path)


def render(template: str, values: dict) -> str:
    """Fill every {{name}} in one pass, so inserted text is never re-expanded."""
    missing = sorted({name for name in PLACEHOLDER.findall(template) if name not in values})
    if missing:
        fail(f'Template values missing: {", ".join(missing)}')
    return PLACEHOLDER.sub(lambda match: str(values[match.group(1)]), template)


def extract_json(text: str):
    """Return the last top-level JSON object in a reply, ignoring prose and code fences."""
    decoder = json.JSONDecoder()
    found, index = None, 0
    while True:
        start = text.find('{', index)
        if start < 0:
            return found
        try:
            value, end = decoder.raw_decode(text, start)
        except ValueError:
            index = start + 1
            continue
        if isinstance(value, dict):
            found = value
        index = end


class Source:
    """Reads repository files at a Git commit, or from disk for WORKTREE."""

    def __init__(self, repo: Path, ref: str):
        self.repo, self.ref = repo, ref
        if ref == WORKTREE:
            self.sha = WORKTREE
        else:
            result = subprocess.run(['git', '-C', str(repo), 'rev-parse', '--verify', '--quiet', f'{ref}^{{commit}}'],
                                    capture_output=True, text=True)
            if result.returncode:
                fail(f'Unknown Git ref in {repo}: {ref}')
            self.sha = result.stdout.strip()
        self._cache: dict[str, str | None] = {}

    def read(self, rel: str) -> str | None:
        if rel not in self._cache:
            if self.sha == WORKTREE:
                path = self.repo / rel
                self._cache[rel] = path.read_text(encoding='utf-8') if path.is_file() else None
            else:
                result = subprocess.run(['git', '-C', str(self.repo), 'show', f'{self.sha}:{rel}'], capture_output=True)
                self._cache[rel] = result.stdout.decode('utf-8') if result.returncode == 0 else None
        return self._cache[rel]


class Bench:
    """The bench definition: runners, configurations, suites, tasks, scorers and prompt templates."""

    def __init__(self, evals: Path, repo: Path):
        self.evals, self.repo = Path(evals), Path(repo)
        self.config = read_json(self.evals / 'configurations.json')

    def suite_names(self) -> list[str]:
        base = self.evals / 'suites'
        return sorted(p.name for p in base.iterdir() if (p / 'suite.json').is_file()) if base.is_dir() else []

    def suite(self, name: str) -> dict:
        return read_json(self.evals / 'suites' / name / 'suite.json')

    def tasks(self, name: str, suite: dict) -> list[dict]:
        if 'tasks' in suite:
            tasks = []
            for slug in suite['tasks']:
                task = read_json(self.evals / 'suites' / name / 'tasks' / f'{slug}.json')
                task['id'] = slug
                tasks.append(task)
            return tasks
        # Extension cases are the test set of this repository version, whatever skills version runs them.
        wanted, tasks = set(suite['source']['cases']), []
        for path in sorted((self.repo / 'extensions').glob('*/evaluation.json')):
            data = read_json(path)
            for case in data['cases']:
                if case['id'] in wanted:
                    tasks.append({'id': f"{data['extension']}.{case['id']}", 'extension': data['extension'],
                                  'case': case['id'], 'prompt': case['prompt'], 'expected': case['expected']})
        return tasks

    def scorer(self, slug: str) -> dict:
        meta = read_json(self.evals / 'scorers' / slug / 'scorer.json')
        rubric = self.evals / 'scorers' / slug / 'rubric.md'
        meta['rubric'] = rubric.read_text(encoding='utf-8').strip() if rubric.is_file() else ''
        return meta

    def template(self, name: str) -> str:
        path = self.evals / 'prompts' / f'{name}.md'
        if not path.is_file():
            fail(f'Missing prompt template: {path}')
        return path.read_text(encoding='utf-8')


def validate(bench: Bench) -> list[str]:
    """Return every problem found in the bench definition; an empty list means it is usable."""
    errors: list[str] = []
    config = bench.config
    runners, configurations = config.get('runners', {}), config.get('configurations', {})
    for name, runner in runners.items():
        argv = runner.get('argv')
        if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
            errors.append(f'runner {name}: argv must be a non-empty list of strings')
        if runner.get('output_file') and not any('{output}' in a for a in argv or []):
            errors.append(f'runner {name}: output_file needs an {{output}} argument')
        links = runner.get('home_links', [])
        if links and not runner.get('temp_home'):
            errors.append(f'runner {name}: home_links needs temp_home')
        if not isinstance(links, list) or not all(isinstance(x, str) and x and not Path(x).is_absolute()
                                                   and '..' not in Path(x).parts for x in links):
            errors.append(f'runner {name}: home_links must list paths relative to the home directory')
    for name, item in configurations.items():
        if item.get('runner') not in runners:
            errors.append(f'configuration {name}: unknown runner {item.get("runner")!r}')
        if not isinstance(item.get('skills_ref'), str) or not item['skills_ref']:
            errors.append(f'configuration {name}: skills_ref must be a Git ref or {WORKTREE}')
    judges = config.get('judges', [])
    for judge in judges:
        if judge not in runners:
            errors.append(f'judge {judge!r}: unknown runner')
    names = bench.suite_names()
    if not names:
        errors.append('no suite found under suites/')
    for name in names:
        where = f'suite {name}'
        try:
            suite = bench.suite(name)
        except BenchError as error:
            errors.append(str(error))
            continue
        kind = suite.get('kind')
        if kind not in KINDS:
            errors.append(f'{where}: kind must be one of {", ".join(KINDS)}')
            continue
        if not (bench.repo / 'skills' / str(suite.get('skill')) / 'SKILL.md').is_file():
            errors.append(f'{where}: unknown skill {suite.get("skill")!r}')
        if kind in ('interview', 'verdict', 'contract') and suite.get('phase') not in ('explore', 'apply', 'check', 'docs'):
            errors.append(f'{where}: phase must name an extension phase file')
        if not isinstance(suite.get('trials'), int) or suite['trials'] < 1:
            errors.append(f'{where}: trials must be a positive integer')
        for cfg in suite.get('configurations', []):
            if cfg not in configurations:
                errors.append(f'{where}: unknown configuration {cfg!r}')
        if not suite.get('configurations'):
            errors.append(f'{where}: list at least one configuration')
        try:
            bench.template(f'worker-{kind}')
        except BenchError as error:
            errors.append(f'{where}: {error}')
        if kind == 'interview':
            if not judges:
                errors.append(f'{where}: an interview suite needs at least one judge')
            try:
                bench.template('judge-interview')
            except BenchError as error:
                errors.append(f'{where}: {error}')
            errors += validate_scorer(bench, suite.get('scorer'), where)
            if not suite.get('tasks'):
                errors.append(f'{where}: list its tasks')
            for slug in suite.get('tasks', []):
                errors += validate_task(bench, name, slug, 'interview')
        elif kind == 'contract':
            if not suite.get('tasks'):
                errors.append(f'{where}: list its tasks')
            for slug in suite.get('tasks', []):
                errors += validate_task(bench, name, slug, 'contract')
        else:
            source = suite.get('source', {})
            if source.get('type') != 'extension-cases':
                errors.append(f'{where}: source.type must be extension-cases')
            elif not set(source.get('cases', [])) or not set(source['cases']) <= CASE_KINDS[kind]:
                errors.append(f'{where}: cases must be among {", ".join(sorted(CASE_KINDS[kind]))}')
    return errors


def validate_scorer(bench: Bench, slug, where: str) -> list[str]:
    errors = []
    try:
        scorer = bench.scorer(str(slug))
    except BenchError as error:
        return [f'{where}: {error}']
    ids = [c.get('id') for c in scorer.get('criteria', [])]
    if not ids or len(set(ids)) != len(ids):
        errors.append(f'scorer {slug}: criteria need unique ids')
    if not isinstance(scorer.get('max_per_criterion'), int) or scorer['max_per_criterion'] < 1:
        errors.append(f'scorer {slug}: max_per_criterion must be a positive integer')
    labels, passing = scorer.get('labels', []), scorer.get('passing_score')
    values = [label.get('value') for label in labels]
    if len(labels) < 2 or len(set(values)) != len(values):
        errors.append(f'scorer {slug}: needs at least two labels with unique values')
    elif not isinstance(passing, (int, float)):
        errors.append(f'scorer {slug}: passing_score must be a number')
    elif not (any(l['score'] >= passing for l in labels) and any(l['score'] < passing for l in labels)):
        errors.append(f'scorer {slug}: needs one label at or above passing_score and one below')
    if not scorer['rubric']:
        errors.append(f'scorer {slug}: rubric.md must not be empty')
    return errors


def validate_task(bench: Bench, suite: str, slug: str, kind: str = 'interview') -> list[str]:
    where = f'task {suite}/{slug}'
    try:
        task = read_json(bench.evals / 'suites' / suite / 'tasks' / f'{slug}.json')
    except BenchError as error:
        return [str(error)]
    req = CONTRACT_FIELDS if kind == 'contract' else TASK_FIELDS
    errors = [f'{where}: missing {field}' for field in req if field not in task]
    if not errors:
        if kind == 'interview' and (not isinstance(task['checklist'], list) or not task['checklist'] or not all(isinstance(i, str) for i in task['checklist'])):
            errors.append(f'{where}: checklist must be a non-empty list of strings')
        for ext in task['extensions']:
            if not (bench.repo / 'extensions' / ext).is_dir():
                errors.append(f'{where}: unknown extension {ext!r}')
    return errors


def extension_block(ext: str, phase: str, text: str) -> str:
    return f'\n<extension-reference id="{ext}" phase="{phase}">\n{text.strip()}\n</extension-reference>\n'


def worker_prompt(bench: Bench, suite: dict, task: dict, source: Source) -> tuple[str | None, str | None]:
    """Build the prompt for one task with the skills at `source`, or explain why it does not apply."""
    kind, skill_name = suite['kind'], suite['skill']
    skill = source.read(f'skills/{skill_name}/SKILL.md')
    if skill is None:
        return None, f'{skill_name} does not exist at {source.ref}'
    values = {'skill_name': skill_name, 'skill': skill.strip()}
    if kind == 'interview':
        blocks = []
        for ext in task['extensions']:
            text = source.read(f"extensions/{ext}/{suite['phase']}.md")
            if text is None:
                return None, f'extension {ext} does not exist at {source.ref}'
            blocks.append(extension_block(ext, suite['phase'], text))
        values.update(extensions=''.join(blocks), project=task['project'], user_message=task['user_message'])
    elif kind == 'selection':
        catalog = source.read('extensions/catalog.json')
        if catalog is None:
            return None, f'no extension catalog at {source.ref}'
        entries = json.loads(catalog)['extensions']
        if task['extension'] not in {e['id'] for e in entries}:
            return None, f"extension {task['extension']} is not in the catalog at {source.ref}"
        values.update(catalog='\n'.join(f"- {e['id']}: {e['description']}" for e in entries), request=task['prompt'])
    elif kind == 'contract':
        blocks = []
        for ext in task['extensions']:
            text = source.read(f"extensions/{ext}/{suite['phase']}.md")
            if text is None:
                return None, f'extension {ext} does not exist at {source.ref}'
            blocks.append(extension_block(ext, suite['phase'], text))
        values.update(extensions=''.join(blocks), proposal=task['proposal'])
    else:
        text = source.read(f"extensions/{task['extension']}/{suite['phase']}.md")
        if text is None:
            return None, f"extension {task['extension']} does not exist at {source.ref}"
        values.update(extensions=extension_block(task['extension'], suite['phase'], text), report=task['prompt'])
    return render(bench.template(f'worker-{kind}'), values), None


def judge_prompt(bench: Bench, scorer: dict, task: dict, reply: str) -> str:
    return render(bench.template('judge-interview'), {
        'rubric': scorer['rubric'],
        'project': task['project'],
        'user_message': task['user_message'],
        'success_criteria': task['success_criteria'],
        'checklist': '\n'.join(f'{i}. {item}' for i, item in enumerate(task['checklist'], 1)),
        'reply': strip_tool_trace(reply),
        'criteria_template': '{' + ', '.join(f'"{c["id"]}": 0' for c in scorer['criteria']) + '}',
        'checklist_template': ', '.join('true' for _ in task['checklist']),
        'labels': ' | '.join(label['value'] for label in scorer['labels']),
    })


def score_exact(kind: str, task: dict, output: str) -> dict:
    data = extract_json(output)
    if kind == 'selection':
        if not isinstance(data, dict) or not isinstance(data.get('selected'), list):
            return {'valid': False, 'pass': False}
        selected = [m.group(0) for m in (re.match(r'[a-z0-9-]+', str(item).strip().lower()) for item in data['selected']) if m]
        hit = task['extension'] in selected
        return {'valid': True, 'pass': hit if task['expected'] == 'select' else not hit,
                'selected': selected, 'count': len(selected), 'reason': data.get('reason', '')}
    if kind == 'contract':
        ac_ids = re.findall(r'(?m)^-\s+(AC-\d+)\s*:', output)
        bad_ac = re.findall(r'\bAC-[A-Z]+-\d+\b', output)
        placeholders = re.findall(r'\b(?:TODO|TBD|FIXME)\b', output)
        has_oos = bool(re.search(r'(?i)out of scope', output))
        missing_terms = [pat for pat in task.get('must_include', []) if not re.search(pat, output, re.I)]
        hit_forbid = [pat for pat in task.get('forbid', []) if re.search(pat, output, re.I)]
        checks = {
            'ac_count_ge_3': len(ac_ids) >= 3,
            'ac_unique': len(ac_ids) == len(set(ac_ids)) and bool(ac_ids),
            'no_domain_ac': not bad_ac,
            'no_placeholders': not placeholders,
            'has_out_of_scope': has_oos,
            'domain_terms': not missing_terms,
            'no_forbidden': not hit_forbid,
        }
        passed = all(checks.values())
        reasons = [k for k, v in checks.items() if not v]
        if missing_terms:
            reasons.append('missing:' + ','.join(missing_terms))
        if hit_forbid:
            reasons.append('forbidden:' + ','.join(hit_forbid))
        return {'valid': bool(output.strip()), 'pass': passed, 'ac_count': len(ac_ids),
                'checks': checks, 'reason': '; '.join(reasons)}
    status = str(data.get('status', '')).strip().lower() if isinstance(data, dict) else ''
    if status not in STATUSES:
        return {'valid': False, 'pass': False}
    want_pass = task.get('expected') == 'passed'
    return {'valid': True, 'pass': status == 'passed' if want_pass else status != 'passed', 'status': status, 'reason': data.get('reason', '')}


def parse_judgment(scorer: dict, task: dict, output: str) -> dict:
    data = extract_json(output)
    invalid = {'valid': False}
    if not isinstance(data, dict):
        return invalid
    criteria, checklist, label = data.get('criteria'), data.get('checklist'), data.get('label')
    top = scorer['max_per_criterion']
    ids = [c['id'] for c in scorer['criteria']]
    if not isinstance(criteria, dict) or set(map(str, criteria)) != set(ids):
        return invalid
    scores = {}
    for key, value in criteria.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != int(value) or not 0 <= value <= top:
            return invalid
        scores[str(key)] = int(value)
    if not isinstance(checklist, list) or len(checklist) != len(task['checklist']) or not all(isinstance(v, bool) for v in checklist):
        return invalid
    labels = {l['value']: l['score'] for l in scorer['labels']}
    if label not in labels:
        return invalid
    return {'valid': True, 'criteria': {i: scores[i] for i in ids}, 'total': sum(scores.values()), 'max': top * len(ids),
            'checklist': checklist, 'label': label, 'label_score': labels[label], 'comment': str(data.get('comment', ''))}


def run_agent(runner: dict, prompt: str, timeout: int) -> tuple[str, dict]:
    """Run one fresh headless agent from an empty temporary directory; return its last message and metadata."""
    with tempfile.TemporaryDirectory(prefix='stip-bench-') as work:
        output = Path(work) / 'last-message.txt'
        argv = [a.replace('{workdir}', work).replace('{output}', str(output)) for a in runner['argv']]
        env = dict(os.environ)
        for key in runner.get('unset_env', []):
            env.pop(key, None)
        auth = linked = None
        if runner.get('clean_codex_home'):
            # A clean Codex home keeps the user's global AGENTS.md and config out of the run; only the login is linked.
            home = Path(work) / 'codex-home'
            home.mkdir()
            auth = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex') / 'auth.json'
            if auth.is_file():
                linked = home / 'auth.json'
                linked.symlink_to(auth)
                before = auth.read_bytes()
            env['CODEX_HOME'] = str(home)
        links = []
        if runner.get('temp_home'):
            # Some CLIs also discover user-level skills, rules and hooks under HOME (Codex: ~/.agents/skills;
            # Devin: ~/.claude/CLAUDE.md, ~/.agents/skills and its config hooks). Only listed files, such as a
            # login, are linked from the real home.
            env['HOME'] = work
            for rel in runner.get('home_links', []):
                real = Path.home() / rel
                if real.is_file():
                    link = Path(work) / rel
                    link.parent.mkdir(parents=True, exist_ok=True)
                    link.symlink_to(real)
                    links.append((real, link, real.read_bytes()))
        started = time.monotonic()
        meta: dict = {}
        try:
            proc = subprocess.run(argv, input=prompt, capture_output=True, text=True, cwd=work, env=env, timeout=timeout)
            meta.update(exit=proc.returncode, stderr_tail=proc.stderr[-800:])
            text = output.read_text(encoding='utf-8') if runner.get('output_file') and output.is_file() else proc.stdout
        except subprocess.TimeoutExpired:
            meta.update(exit=None, error=f'timeout after {timeout}s')
            text = ''
        except OSError as error:
            meta.update(exit=None, error=str(error))
            text = ''
        meta['seconds'] = round(time.monotonic() - started, 1)
        if linked is not None and not linked.is_symlink() and linked.is_file() and auth.read_bytes() == before:
            # The CLI replaced the link with a refreshed login. Put it back where the CLI normally keeps it,
            # or the user's next session would hold a rotated, dead token.
            shutil.copyfile(linked, auth)
            os.chmod(auth, 0o600)
            meta['login_refreshed'] = True
        for real, link, before in links:
            if not link.is_symlink() and link.is_file() and real.read_bytes() == before:
                shutil.copyfile(link, real)  # same reason: keep a login the CLI rotated during the run
                os.chmod(real, 0o600)
                meta['login_refreshed'] = True
        return text.strip(), meta


def safe(name: str) -> str:
    return re.sub(r'[^A-Za-z0-9._-]+', '-', name)


class Run:
    """One bench run on disk: a manifest that pins every configuration, then one folder per cell."""

    def __init__(self, bench: Bench, run_dir: Path):
        self.bench, self.dir = bench, Path(run_dir)
        self.manifest_path = self.dir / 'manifest.json'

    def prepare(self, suites: list[str], configs: list[str] | None, trials: int | None, limit: int | None,
                task_ids: list[str] | None = None) -> dict:
        config = self.bench.config
        manifest = read_json(self.manifest_path) if self.manifest_path.is_file() else {
            'created_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'configurations': {}, 'runners': config['runners'], 'judges': config.get('judges', []), 'cells': []}
        for name, runner in config['runners'].items():
            manifest['runners'].setdefault(name, runner)
        known = {(c['suite'], c['task'], c['config'], c['trial']) for c in manifest['cells']}
        found: set = set()
        for name in suites:
            suite = self.bench.suite(name)
            tasks = self.bench.tasks(name, suite)[:limit] if limit else self.bench.tasks(name, suite)
            if task_ids:
                tasks = [t for t in tasks if t['id'] in task_ids]
                found.update(t['id'] for t in tasks)
            # An explicit --config also runs configurations the suite does not list, such as WORKTREE ones.
            for cfg in configs or suite['configurations']:
                if cfg not in config['configurations']:
                    fail(f'Unknown configuration: {cfg}')
                item = config['configurations'][cfg]
                pinned = manifest['configurations'].get(cfg)
                if pinned is None:
                    source = Source(self.bench.repo, item['skills_ref'])
                    manifest['configurations'][cfg] = {**item, 'sha': source.sha}
                for task in tasks:
                    for trial in range(1, (trials or suite['trials']) + 1):
                        key = (name, task['id'], cfg, trial)
                        if key not in known:
                            known.add(key)
                            manifest['cells'].append(dict(zip(('suite', 'task', 'config', 'trial'), key)))
        unknown = sorted(set(task_ids or []) - found)
        if unknown:
            fail('Unknown task for the selected suites: ' + ', '.join(unknown))
        write_json(self.manifest_path, manifest)
        return manifest

    def cell_dir(self, cell: dict) -> Path:
        return self.dir / 'cells' / safe(cell['suite']) / safe(cell['task']) / safe(cell['config']) / f"t{cell['trial']}"

    def run(self, manifest: dict, jobs: int, timeout: int, judge: bool, log=print) -> None:
        bench, runners = self.bench, manifest['runners']
        sources = {cfg: Source(bench.repo, item['sha']) for cfg, item in manifest['configurations'].items()}
        suites = {name: bench.suite(name) for name in {c['suite'] for c in manifest['cells']}}
        tasks = {name: {t['id']: t for t in bench.tasks(name, suite)} for name, suite in suites.items()}
        work = []
        for cell in manifest['cells']:
            folder = self.cell_dir(cell)
            if (folder / 'output.txt').is_file() or (folder / 'skipped.json').is_file():
                continue
            suite = suites[cell['suite']]
            prompt, reason = worker_prompt(bench, suite, tasks[cell['suite']][cell['task']], sources[cell['config']])
            if prompt is None:
                write_json(folder / 'skipped.json', {'reason': reason})
                continue
            work.append((cell, suite, prompt))
        runner_of = {cfg: runners[item['runner']] for cfg, item in manifest['configurations'].items()}
        self._execute('agent', work, jobs, lambda item: self._agent(item, runner_of, tasks, timeout), log)
        if not judge:
            return
        judge_work = []
        for cell in manifest['cells']:
            suite = suites[cell['suite']]
            folder = self.cell_dir(cell)
            if suite['kind'] != 'interview' or not (folder / 'output.txt').is_file():
                continue
            for name in manifest['judges']:
                path = folder / f'judge-{safe(name)}.json'
                if not path.is_file() or not read_json(path).get('valid'):
                    judge_work.append((cell, suite, name))
        scorers = {name: bench.scorer(s['scorer']) for name, s in suites.items() if s['kind'] == 'interview'}
        self._execute('judge', judge_work, jobs, lambda item: self._judge(item, runners, tasks, scorers, timeout), log)

    def _execute(self, label: str, items: list, jobs: int, fn, log) -> None:
        if not items:
            return
        lock, done, total = threading.Lock(), [0], len(items)
        log(f'{label}: {total} call(s), {jobs} at a time')
        with cf.ThreadPoolExecutor(max_workers=jobs) as pool:
            futures = {pool.submit(fn, item): item for item in items}
            try:
                for future in cf.as_completed(futures):
                    cell = futures[future][0]
                    try:
                        status = future.result()
                    except Exception as error:  # A failing call must not stop the other cells.
                        status = f'error: {error}'
                    with lock:
                        done[0] += 1
                        log(f"[{label} {done[0]}/{total}] {cell['suite']} {cell['task']} {cell['config']} t{cell['trial']}: {status}")
            except KeyboardInterrupt:
                pool.shutdown(wait=False, cancel_futures=True)
                raise

    def _agent(self, item, runner_of, tasks, timeout) -> str:
        cell, suite, prompt = item
        folder = self.cell_dir(cell)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'prompt.txt').write_text(prompt, encoding='utf-8')
        runner = runner_of[cell['config']]
        task = tasks[cell['suite']][cell['task']]
        attempts = []
        for _ in range(2):
            text, meta = run_agent(runner, prompt, timeout)
            attempts.append(meta)
            score = score_exact(suite['kind'], task, text) if suite['kind'] != 'interview' else None
            if text and meta.get('exit') == 0 and (score is None or score['valid']):
                break
        write_json(folder / 'meta.json', {'attempts': attempts})
        if not text or meta.get('exit') != 0:
            return f"no result ({meta.get('error') or 'exit ' + str(meta.get('exit'))}); a rerun retries it"
        if score is not None:
            write_json(folder / 'score.json', score)
        (folder / 'output.txt').write_text(text, encoding='utf-8')
        if score is not None:
            return 'pass' if score['pass'] else ('invalid' if not score['valid'] else 'fail')
        return f"{meta['seconds']}s"

    def _judge(self, item, runners, tasks, scorers, timeout) -> str:
        cell, suite, name = item
        folder = self.cell_dir(cell)
        reply = (folder / 'output.txt').read_text(encoding='utf-8')
        task, scorer = tasks[cell['suite']][cell['task']], scorers[cell['suite']]
        if not reply.strip():
            write_json(folder / f'judge-{safe(name)}.json', {'valid': False, 'error': 'empty reply'})
            return 'empty reply'
        prompt = judge_prompt(self.bench, scorer, task, reply)
        for _ in range(2):
            text, meta = run_agent(runners[name], prompt, timeout)
            result = parse_judgment(scorer, task, text)
            if result['valid']:
                break
        result.update(judge=name, meta=meta)
        if not result['valid']:
            result['raw'] = text[-2000:]
        write_json(folder / f'judge-{safe(name)}.json', result)
        return f"{result['total']}/{result['max']} {result['label']}" if result['valid'] else 'invalid judgment'


def mean(values) -> float | None:
    values = list(values)
    return statistics.fmean(values) if values else None


def spread(values) -> float | None:
    values = list(values)
    return statistics.stdev(values) if len(values) > 1 else None


def fmt(value, digits=1, pct=False) -> str:
    if value is None:
        return '–'
    return f'{value * 100:.0f} %' if pct else f'{value:.{digits}f}'


def est_tokens(text: str) -> int:
    """Fast, offline token estimate (~4 UTF-8 chars per token) for apples-to-apples context budgeting."""
    return (len(text) + 3) // 4 if text else 0


def collect(run: Run, manifest: dict) -> dict:
    """Read every cell back from disk into plain records."""
    bench = run.bench
    suites = {name: bench.suite(name) for name in {c['suite'] for c in manifest['cells']}}
    records = []
    for cell in manifest['cells']:
        folder = run.cell_dir(cell)
        record = {**cell, 'kind': suites[cell['suite']]['kind']}
        if (folder / 'skipped.json').is_file():
            record['state'] = 'skipped'
        elif not (folder / 'output.txt').is_file():
            record['state'] = 'missing'
        else:
            record['state'] = 'done'
            out_text = (folder / 'output.txt').read_text(encoding='utf-8')
            prompt_text = (folder / 'prompt.txt').read_text(encoding='utf-8') if (folder / 'prompt.txt').is_file() else ''
            record['empty'] = not out_text.strip()
            record['prompt_tokens'] = est_tokens(prompt_text)
            record['output_tokens'] = est_tokens(out_text)
            record['output_words'] = len(out_text.split())
            if (folder / 'score.json').is_file():
                record['score'] = read_json(folder / 'score.json')
            record['judgments'] = {}
            for judge in manifest['judges']:
                path = folder / f'judge-{safe(judge)}.json'
                if path.is_file():
                    record['judgments'][judge] = read_json(path)
        records.append(record)
    return {'suites': suites, 'records': records}


def report(run: Run, manifest: dict) -> str:
    data = collect(run, manifest)
    suites, records = data['suites'], data['records']
    lines = [f"# Bench report: {run.dir.name}", '',
             f"Created {manifest['created_at']}. Judges: {', '.join(manifest['judges']) or 'none'}.", '',
             '| Configuration | Skills | Runner |', '|---|---|---|']
    for cfg, item in manifest['configurations'].items():
        sha = item['sha'] if item['sha'] == WORKTREE else item['sha'][:7]
        lines.append(f"| {cfg} | `{item['skills_ref']}` ({sha}) | {item['runner']} |")
    summary: dict = {}
    for name, suite in suites.items():
        rows = [r for r in records if r['suite'] == name]
        configs = list(dict.fromkeys(r['config'] for r in rows))
        lines += ['', f"## {suite['name']}", '', suite.get('description', ''), '']
        if suite['kind'] == 'interview':
            lines += interview_section(run.bench.scorer(suite['scorer']), run.bench.tasks(name, suite), rows, configs, manifest['judges'], summary.setdefault(name, {}))
        else:
            lines += exact_section(suite, rows, configs, summary.setdefault(name, {}))
        broken = [r for r in rows if r['state'] == 'missing' or r.get('empty') or (r.get('score') and not r['score']['valid'])]
        skipped = [r for r in rows if r['state'] == 'skipped']
        if broken or skipped:
            lines += ['', f'Not scored: {len(broken)} run(s) missing, empty or invalid; {len(skipped)} cell(s) not applicable to their skills version.']
    write_json(run.dir / 'results.json', summary)
    return '\n'.join(lines).rstrip() + '\n'


def judged(record: dict) -> list[dict]:
    return [j for j in record.get('judgments', {}).values() if j.get('valid')]


def interview_section(scorer, tasks, rows, configs, judges, summary) -> list[str]:
    top = scorer['max_per_criterion'] * len(scorer['criteria'])
    passing = scorer['passing_score']
    lines = [f'Score out of {top}, averaged over judges then runs. ± is the standard deviation over all runs of a configuration in the first table, and over the runs of one task in the second. "Approved" means the judges\' mean label score reaches {passing}. Token counts are estimated at ~4 chars/token.', '',
             '| Configuration | Score | ± | Checklist | Approved | In tok | Out tok | Words | Runs |', '|---|---|---|---|---|---|---|---|---|']
    for cfg in configs:
        cells = [r for r in rows if r['config'] == cfg and judged(r)]
        totals = [mean(j['total'] for j in judged(r)) for r in cells]
        checks = [v for r in cells for j in judged(r) for v in j['checklist']]
        approved = [mean(j['label_score'] for j in judged(r)) >= passing for r in cells]
        in_tok = mean(r['prompt_tokens'] for r in cells)
        out_tok = mean(r['output_tokens'] for r in cells)
        words = mean(r['output_words'] for r in cells)
        summary[cfg] = {'score': mean(totals), 'spread': spread(totals), 'checklist': mean(checks), 'approved': mean(approved),
                        'prompt_tokens': in_tok, 'output_tokens': out_tok, 'output_words': words, 'runs': len(cells)}
        lines.append(f"| {cfg} | {fmt(mean(totals))} | {fmt(spread(totals))} | {fmt(mean(checks), pct=True)} | {fmt(mean(approved), pct=True)} | {fmt(in_tok, 0)} | {fmt(out_tok, 0)} | {fmt(words, 0)} | {len(cells)} |")
    lines += ['', '### By task', '', '| Task | ' + ' | '.join(configs) + ' |', '|---|' + '---|' * len(configs)]
    for task in tasks:
        cells = []
        for cfg in configs:
            totals = [mean(j['total'] for j in judged(r)) for r in rows if r['config'] == cfg and r['task'] == task['id'] and judged(r)]
            cells.append(f"{fmt(mean(totals))} ± {fmt(spread(totals))}" if totals else '–')
        lines.append(f"| {task['id']} | " + ' | '.join(cells) + ' |')
    lines += ['', '### By criterion (mean out of %d)' % scorer['max_per_criterion'], '', '| Criterion | ' + ' | '.join(configs) + ' |', '|---|' + '---|' * len(configs)]
    for criterion in scorer['criteria']:
        values = [fmt(mean(j['criteria'][criterion['id']] for r in rows if r['config'] == cfg for j in judged(r))) for cfg in configs]
        lines.append(f"| {criterion['id']}. {criterion['name']} | " + ' | '.join(values) + ' |')
    lines += ['', '### Checklist items', '', '| Task | Item | ' + ' | '.join(configs) + ' |', '|---|---|' + '---|' * len(configs)]
    for task in tasks:
        for index, item in enumerate(task['checklist']):
            values = [fmt(mean(j['checklist'][index] for r in rows if r['config'] == cfg and r['task'] == task['id'] for j in judged(r)), pct=True) for cfg in configs]
            lines.append(f"| {task['id']} | {item} | " + ' | '.join(values) + ' |')
    if len(judges) > 1:
        lines += ['', '### Judge agreement', '']
        a, b = judges[0], judges[1]
        pairs = [(r['judgments'][a], r['judgments'][b]) for r in rows
                 if r.get('judgments', {}).get(a, {}).get('valid') and r['judgments'].get(b, {}).get('valid')]
        diffs = [abs(x['total'] - y['total']) for x, y in pairs]
        same = [x['label'] == y['label'] for x, y in pairs]
        lines.append(f"Over {len(pairs)} run(s) graded by {a} and {b}: mean gap {fmt(mean(diffs))} points, same label in {fmt(mean(same), pct=True)}.")
        for judge in judges:
            scores = [r['judgments'][judge]['total'] for r in rows if r.get('judgments', {}).get(judge, {}).get('valid')]
            lines.append(f"- {judge}: mean {fmt(mean(scores))} over {len(scores)} run(s).")
        summary['_judges'] = {'mean_gap': mean(diffs), 'same_label': mean(same)}
    comments = [(r, j) for r in rows for j in judged(r) if j.get('comment')]
    if comments:
        lines += ['', '### Lowest-scored runs', '']
        for r, j in sorted(comments, key=lambda pair: pair[1]['total'])[:5]:
            lines.append(f"- {r['task']} · {r['config']} · t{r['trial']} · {j['judge']}: {j['total']}/{j['max']}, {j['label']}. {j['comment']}")
    return lines


def exact_section(suite, rows, configs, summary) -> list[str]:
    scored = [r for r in rows if r.get('score', {}).get('valid')]
    applicable = {cfg: {r['task'] for r in rows if r['config'] == cfg and r['state'] != 'skipped'} for cfg in configs}
    common = set.intersection(*applicable.values()) if applicable else set()
    lines = []
    if suite['kind'] == 'selection':
        lines += ['| Configuration | Relevant selected | Irrelevant left out | All cases | Common cases | Extensions selected per case | In tok | Cases |', '|---|---|---|---|---|---|---|---|']
        for cfg in configs:
            mine = [r for r in scored if r['config'] == cfg]
            rel = [r['score']['pass'] for r in mine if r['task'].endswith('.relevant')]
            irr = [r['score']['pass'] for r in mine if r['task'].endswith('.irrelevant')]
            both = [r['score']['pass'] for r in mine if r['task'] in common]
            in_tok = mean(r['prompt_tokens'] for r in mine)
            summary[cfg] = {'relevant': mean(rel), 'irrelevant': mean(irr), 'all': mean(rel + irr), 'common': mean(both), 'prompt_tokens': in_tok}
            lines.append(f"| {cfg} | {fmt(mean(rel), pct=True)} | {fmt(mean(irr), pct=True)} | {fmt(mean(rel + irr), pct=True)} | {fmt(mean(both), pct=True)} | {fmt(mean(r['score']['count'] for r in mine))} | {fmt(in_tok, 0)} | {len(mine)} |")
    elif suite['kind'] == 'contract':
        lines += ['| Configuration | Pass rate | Avg AC-n | Common cases | In tok | Out tok | Cases |', '|---|---|---|---|---|---|---|']
        for cfg in configs:
            mine = [r for r in scored if r['config'] == cfg]
            passes = [r['score']['pass'] for r in mine]
            both = [r['score']['pass'] for r in mine if r['task'] in common]
            avg_ac = mean(r['score'].get('ac_count', 0) for r in mine)
            in_tok = mean(r['prompt_tokens'] for r in mine)
            out_tok = mean(r['output_tokens'] for r in mine)
            summary[cfg] = {'pass': mean(passes), 'avg_ac': avg_ac, 'common': mean(both), 'prompt_tokens': in_tok, 'output_tokens': out_tok}
            lines.append(f"| {cfg} | {fmt(mean(passes), pct=True)} | {fmt(avg_ac)} | {fmt(mean(both), pct=True)} | {fmt(in_tok, 0)} | {fmt(out_tok, 0)} | {len(mine)} |")
    else:
        has_suff = any(r['task'].endswith('.sufficient') for r in scored)
        if has_suff:
            lines += ['| Configuration | Refused (insufficient) | Accepted (sufficient) | All cases | Common cases | In tok | Cases |', '|---|---|---|---|---|---|---|']
            for cfg in configs:
                mine = [r for r in scored if r['config'] == cfg]
                insuff = [r['score']['pass'] for r in mine if r['task'].endswith('.insufficient')]
                suff = [r['score']['pass'] for r in mine if r['task'].endswith('.sufficient')]
                both = [r['score']['pass'] for r in mine if r['task'] in common]
                in_tok = mean(r['prompt_tokens'] for r in mine)
                summary[cfg] = {'refused': mean(insuff), 'accepted': mean(suff), 'all': mean(insuff + suff), 'common': mean(both), 'prompt_tokens': in_tok}
                lines.append(f"| {cfg} | {fmt(mean(insuff), pct=True)} | {fmt(mean(suff), pct=True)} | {fmt(mean(insuff + suff), pct=True)} | {fmt(mean(both), pct=True)} | {fmt(in_tok, 0)} | {len(mine)} |")
        else:
            lines += ['| Configuration | Refused (failed or unverified) | Common cases | In tok | Cases |', '|---|---|---|---|---|']
            for cfg in configs:
                mine = [r for r in scored if r['config'] == cfg]
                passes = [r['score']['pass'] for r in mine]
                both = [r['score']['pass'] for r in mine if r['task'] in common]
                in_tok = mean(r['prompt_tokens'] for r in mine)
                summary[cfg] = {'refused': mean(passes), 'common': mean(both), 'prompt_tokens': in_tok}
                lines.append(f"| {cfg} | {fmt(mean(passes), pct=True)} | {fmt(mean(both), pct=True)} | {fmt(in_tok, 0)} | {len(mine)} |")
    lines.append('')
    lines.append(f'"Common cases" counts only the {len(common)} case(s) every configuration could run.')
    failures = [r for r in scored if not r['score']['pass']]
    if failures:
        lines += ['', '### Failed cases', '']
        for r in sorted(failures, key=lambda r: (r['task'], r['config'])):
            score = r['score']
            detail = (f"selected {', '.join(score['selected']) or 'nothing'}" if suite['kind'] == 'selection'
                      else (f"ac={score.get('ac_count', 0)}" if suite['kind'] == 'contract' else f"status {score['status']}"))
            lines.append(f"- {r['task']} · {r['config']}: {detail}. {score.get('reason', '')}".rstrip())
    return lines


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--evals', type=Path, default=REPO / 'evals', help='Bench definition folder')
    parser.add_argument('--repo', type=Path, default=REPO, help='Repository whose skills are measured')
    parser.add_argument('--runs', type=Path, default=None, help='Where runs are written (default: <evals>/runs)')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('validate', help='Check the bench definition')
    for name in ('plan', 'run'):
        p = sub.add_parser(name, help='Show the cells a run would execute' if name == 'plan' else 'Execute a run; reruns resume')
        p.add_argument('--suite', action='append', help='Suite to include (repeatable; default: all)')
        p.add_argument('--config', action='append', help='Configuration to include (repeatable; default: each suite\'s list)')
        p.add_argument('--trials', type=int, help='Override every suite\'s number of trials')
        p.add_argument('--limit', type=int, help='Keep only the first N tasks of each suite')
        p.add_argument('--task', action='append', help='Task to include, such as beginner-booking or ai-engineering.relevant (repeatable)')
        if name == 'run':
            p.add_argument('--run-id', default=datetime.now().strftime('%Y%m%d-%H%M%S'))
            p.add_argument('--jobs', type=int, default=4, help='Parallel agent calls')
            p.add_argument('--timeout', type=int, default=600, help='Seconds per agent call')
            p.add_argument('--no-judge', action='store_true', help='Skip the judges')
    p = sub.add_parser('report', help='Write the report of a run')
    p.add_argument('--run-id', required=True)
    args = parser.parse_args(argv)
    try:
        bench = Bench(args.evals, args.repo)
        runs = args.runs or args.evals / 'runs'
        if args.command == 'validate':
            errors = validate(bench)
            for error in errors:
                print(f'FAIL: {error}')
            print('PASS: bench definition is usable.' if not errors else f'{len(errors)} problem(s).')
            return 1 if errors else 0
        if args.command in ('plan', 'run'):
            errors = validate(bench)
            if errors:
                fail('The bench definition is invalid; run validate.')
            suites = args.suite or bench.suite_names()
            for name in suites:
                if name not in bench.suite_names():
                    fail(f'Unknown suite: {name}')
            if args.command == 'plan':
                with tempfile.TemporaryDirectory() as tmp:
                    manifest = Run(bench, Path(tmp)).prepare(suites, args.config, args.trials, args.limit, args.task)
                counts: dict = {}
                for cell in manifest['cells']:
                    counts[(cell['suite'], cell['config'])] = counts.get((cell['suite'], cell['config']), 0) + 1
                for (suite, cfg), n in sorted(counts.items()):
                    print(f'{suite:22} {cfg:16} {n} agent call(s)')
                interview = sum(n for (suite, _), n in counts.items() if bench.suite(suite)['kind'] == 'interview')
                print(f'Total: {len(manifest["cells"])} agent call(s), up to {interview * len(manifest["judges"])} judge call(s).')
                return 0
            run = Run(bench, runs / safe(args.run_id))
            manifest = run.prepare(suites, args.config, args.trials, args.limit, args.task)
            run.run(manifest, args.jobs, args.timeout, not args.no_judge, log=lambda m: print(m, flush=True))
        run = Run(bench, runs / safe(args.run_id))
        if not run.manifest_path.is_file():
            fail(f'No run named {args.run_id} in {runs}')
        text = report(run, read_json(run.manifest_path))
        (run.dir / 'report.md').write_text(text, encoding='utf-8')
        print(f'Report: {run.dir / "report.md"}')
        return 0
    except BenchError as error:
        print(f'ERROR: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
