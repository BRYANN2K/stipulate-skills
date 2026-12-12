#!/usr/bin/env python3
"""Local, offline spec lifecycle. Python 3.10+. Evidence is an attestation, not a test runner."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime, timezone

VERSION = 1
CHANGE_VERSIONS = (1, 2)
PLAN_PHASES = ('apply', 'check', 'docs')
ACTIVE_JOB_STATUSES = {'starting', 'running', 'waiting', 'unknown', 'correction'}
TERMINAL_JOB_STATUSES = {'returned', 'failed', 'cancelled'}
JOB_STATUSES = ACTIVE_JOB_STATUSES | TERMINAL_JOB_STATUSES | {'queued'}
RESULT_LIMIT = 64 * 1024
SLUG = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
MARKER = '<!-- spec-workflow:start -->'
END = '<!-- spec-workflow:end -->'
GUIDANCE = '''<!-- spec-workflow:start -->
# AGENTS.md

## Working agreement

- Carry the task to completion within the authorized scope. Resolve routine details from context; never ask for authorization already granted, and never treat silence as approval.
- Preserve existing work. Never present an assumption, planned action, or unexecuted check as a verified result.
- Evaluate proposals independently: flag errors, contradictions, or weak approaches with facts, consequences, and a concrete alternative. Distinguish facts, hypotheses, and preferences.
- Ask only when ambiguity materially changes outcome, scope, or a hard-to-reverse decision; for minor reversible choices, state an assumption and proceed. Continue independent work while awaiting an answer.

## Communication

Respond in the user's language with low cognitive load: lead with the outcome, recommendation, or decision needed; use short paragraphs and scannable lists; reserve bold for decisive points; group questions with recommended defaults; put lengthy details in a file. Brevity never hides uncertainty, concrete risk, or incomplete work.

## Project context

Load only documents relevant to the task and verify against code:
- `.workflow/project.md` — intent, project/production map, glossary
- `.workflow/config.json` — enabled extensions and orchestration
- `.workflow/specs/` — accepted contracts
- `.workflow/changes/<id>/` — active change

Report doc-vs-code discrepancies rather than silently editing contracts. Follow the `stip-*` skills (`bootstrap`, `explore`, `validate`, `apply`, `check`, `docs`, `archive`) without duplicating their procedures here.

## Verification, delegation & blockers

- Pick checks from acceptance criteria, affected paths, and concrete risks. Broaden checks only when changes, failures, or uncertainty justify it.
- Before important decisions, look for counterexamples, weak assumptions, and failure paths.
- When delegating, assign bounded independent tasks with clear file ownership; give reviewers material without prescribing a conclusion. Agreement among agents never replaces observed evidence.
- On blockers, state precisely what blocks progress and what unblocks it, continue independent work, and cite the exact file/rule when a skill requires stopping. Closure never authorizes push, publish, or deploy.
<!-- spec-workflow:end -->
'''

class WorkflowError(Exception):
    pass

class Conflict(WorkflowError):
    def __init__(self, message, conflicts):
        super().__init__(message)
        self.details = {'conflicts': conflicts}

def require(condition, message):
    if not condition:
        raise WorkflowError(message)

def now():
    return datetime.now(timezone.utc).isoformat()

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

def read_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise WorkflowError(f'Invalid JSON at {path}: {exc}') from exc

def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.workflow-write-')
    try:
        with os.fdopen(fd, 'w') as stream:
            stream.write(content)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def write_json(path, data):
    write(path, json.dumps(data, ensure_ascii=False, indent=2) + '\n')

def safe(root, relative):
    p = Path(relative)
    require(not p.is_absolute() and '..' not in p.parts, f'Unsafe relative path: {relative}')
    current = root
    for part in p.parts:
        current = current / part
        require(not current.is_symlink(), f'Symlink not allowed in workflow path: {current}')
    return current

def slug(value):
    require(bool(SLUG.fullmatch(value)), f'Invalid id: {value}')
    return value

def git(root, *args, check=True):
    p = subprocess.run(['git', '-C', str(root), *args], capture_output=True)
    if check and p.returncode:
        raise WorkflowError(p.stderr.decode(errors='replace').strip() or 'Git command failed')
    return p

def git_root(root):
    p = git(root, 'rev-parse', '--show-toplevel', check=False)
    require(p.returncode == 0 and Path(p.stdout.decode().strip()).resolve() == root,
            'Use the Git repository root; initialize Git first for a new project.')

def snapshot(root):
    git_root(root)
    output = git(root, 'ls-files', '-z', '--cached', '--others', '--exclude-standard').stdout
    result = {}
    for raw in sorted(set(output.split(b'\0')) - {b''}):
        name = os.fsdecode(raw)
        if name == '.workflow' or name.startswith('.workflow/'):
            continue
        p = root / name
        if p.is_symlink():
            value = 'symlink:' + os.readlink(p)
        elif not p.exists():
            continue  # Absence is stable before and after Git commits a deletion.
        elif p.is_file():
            value = hashlib.sha256(p.read_bytes()).hexdigest() + ':' + oct(p.stat().st_mode & 0o111)
        else:
            raise WorkflowError(f'Unsupported tracked entry (e.g. submodule): {name}')
        result[name] = value
    return result

def changed(a, b):
    return {key for key in a.keys() | b.keys() if a.get(key) != b.get(key)}

def head(root):
    p = git(root, 'rev-parse', '--verify', 'HEAD', check=False)
    return p.stdout.decode().strip() if p.returncode == 0 else None

def dirty(root):
    # Existing modifications, including untracked files, must not enter a feature commit.
    names = set()
    for args in [('diff', '--name-only', '-z'), ('diff', '--cached', '--name-only', '-z'),
                 ('ls-files', '--others', '--exclude-standard', '-z')]:
        names.update(os.fsdecode(x) for x in git(root, *args).stdout.split(b'\0') if x)
    return sorted(names)

def config(root):
    c = read_json(safe(root, '.workflow/config.json'))
    require(c.get('schema_version') == VERSION and isinstance(c.get('extensions'), dict),
            'Unsupported config schema; expected schema_version=1 and extensions object.')
    require(c.get('settings', {}).get('require_user_approval', True) is True, 'User approval cannot be disabled in core v1.')
    return c

def change_dir(root, name):
    return safe(root, f'.workflow/changes/{slug(name)}')

def load(root, name):
    config(root)
    p = change_dir(root, name)
    s = read_json(safe(p, 'state.json'))
    require(s.get('schema_version') in CHANGE_VERSIONS and s.get('id') == name, 'Invalid change state.')
    return p, s

def save(p, s, phase):
    s['phase'] = phase
    s['updated_at'] = now()
    write_json(p / 'state.json', s)

def extension_data(root, identifiers):
    c = config(root)
    result = {}
    for name in identifiers:
        slug(name)
        entry = c['extensions'].get(name)
        require(isinstance(entry, dict) and entry.get('enabled') is True,
                f'Extension not enabled: {name}')
        base = safe(root, entry.get('path', ''))
        require(base != root, 'Extension path must identify a directory.')
        manifest = read_json(safe(root, str(base.relative_to(root) / 'extension.json')))
        require(manifest.get('schema_version') == 1 and manifest.get('id') == name,
                f'Invalid extension manifest: {name}')
        require(isinstance(manifest.get('explore'), str), f'{name} needs an explore reference.')
        refs = {}
        for key in ('explore', 'apply', 'check', 'docs'):
            if key in manifest:
                rel = manifest[key]
                require(isinstance(rel, str) and bool(rel), 'Invalid extension reference.')
                p = safe(base, rel)
                require(p.is_file(), f'Missing extension reference: {p}')
                refs[key] = {'path': str(p.relative_to(root)), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
        result[name] = {'manifest': manifest, 'references': refs}
    return result

def contract(root, p, s):
    files = {}
    for name in ('proposal.md', 'spec.md', 'tasks.md'):
        q = safe(p, name)
        if q.exists():
            files[name] = q.read_text()
    value = {'files': files, 'target': s['target'],
             'extensions': extension_data(root, s['extensions'])}
    if s.get('org'):
        value['org'] = org_files(root)  # Only changes opened under an org; others keep their digest.
    if s['schema_version'] == 2:
        value['schema_version'] = 2
        value['execution_plan'] = validate_task_plan(root, p, s)
    return digest(value)

def criteria(p):
    text = (p / 'spec.md').read_text()
    found = re.findall(r'^- (AC-[1-9][0-9]*):\s*(\S.*)$', text, re.M)
    require(found, 'Spec requires acceptance criteria: - AC-1: observable behavior')
    ids = [key for key, _ in found]
    require(len(set(ids)) == len(ids), 'Duplicate acceptance criterion id.')
    require(not re.search(r'\b(TODO|TBD|FIXME)\b|\{\{', text), 'Unresolved template placeholder in spec.')
    require((p / 'proposal.md').read_text().strip(), 'Empty proposal.')
    return ids

# --- Engineering organization as code: .workflow/org/ ---------------------------------------
# A strict YAML subset read with the standard library, the org schema, and the spec lines that
# record a change's lane and gate decisions. See docs/org.md.

ORG_DIR = '.workflow/org'
ORG_SCHEMA = 'stip-org/1'
ORG_HOSTS = ('claude-code', 'codex', 'opencode')
ROLE_NAME = re.compile(r'^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$')
NATIVE_ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,199}$')
YAML_KEY = re.compile(r'^([A-Za-z0-9_][A-Za-z0-9_.-]*)[ \t]*:(?:[ \t]+(.*)|[ \t]*)$')
LANE_LINE = re.compile(r'^Lane:[ \t]*(\S+)[ \t]+(?:—|--|-)[ \t]+(\S.*)$')
GATE_LINE = re.compile(r'^- ([^\s:]+):[ \t]*(\S+)[ \t]+(?:—|--|-)[ \t]+(\S.*)$')


class _Yaml:
    """Reader for the documented YAML subset; anything outside it is refused with its line."""

    def __init__(self, text, name, first_line=1):
        self.lines = text.lstrip('﻿').replace('\r\n', '\n').split('\n')
        self.name, self.offset, self.i = name, first_line, 0

    def fail(self, index, message):
        raise WorkflowError(f'{self.name}:{index + self.offset}: {message}')

    def significant(self):
        """(indent, content) of the next line that is neither blank nor a comment."""
        while self.i < len(self.lines):
            line = self.lines[self.i].rstrip()
            stripped = line.strip()
            if stripped and not stripped.startswith('#'):
                lead = line[:len(line) - len(line.lstrip(' \t'))]
                if '\t' in lead:
                    self.fail(self.i, 'Indent with spaces; tabs are not supported.')
                if line in ('---', '...') or line.startswith(('--- ', '%')):
                    self.fail(self.i, 'Document markers and directives are not supported; one file holds one document.')
                return len(lead), line[len(lead):]
            self.i += 1
        return None

    def parse(self):
        found = self.significant()
        if found is None:
            return None
        if found[0]:
            self.fail(self.i, 'The document must start at the first column.')
        value = self.node(0)
        if self.significant() is not None:
            self.fail(self.i, 'Unexpected content; check the indentation.')
        return value

    @staticmethod
    def item(content):
        return content == '-' or content.startswith('- ')

    def node(self, indent):
        return self.sequence(indent) if self.item(self.significant()[1]) else self.mapping(indent)

    def mapping(self, indent):
        result = {}
        while (found := self.significant()) is not None and found[0] >= indent:
            column, content = found
            if column > indent:
                self.fail(self.i, 'Unexpected indentation.')
            if self.item(content):
                self.fail(self.i, 'A list item cannot follow a key at the same indentation.')
            match = YAML_KEY.match(content)
            if not match:
                self.fail(self.i, self.unsupported_key(content))
            key, index = match.group(1), self.i
            if key in result:
                self.fail(index, f'Duplicate key: {key}')
            self.i += 1
            result[key] = self.after_key(indent, (match.group(2) or '').strip(), index)
        return result

    def unsupported_key(self, content):
        if content[0] in '&*!':
            return 'Anchors, aliases and tags are not supported.'
        if content[0] in '"\'':
            return 'Quoted keys are not supported.'
        if content[0] in '?[{':
            return 'Complex and flow keys are not supported.'
        return 'Expected "key: value".'

    def after_key(self, indent, rest, index):
        if not rest or rest.startswith('#'):
            found = self.significant()
            if found is None:
                return None
            if found[0] > indent:
                return self.node(found[0])
            if found[0] == indent and self.item(found[1]):
                return self.sequence(indent)
            return None
        return self.inline(rest, index, indent)

    def sequence(self, indent):
        result = []
        while (found := self.significant()) is not None and found[0] >= indent:
            column, content = found
            if column > indent:
                self.fail(self.i, 'Unexpected indentation.')
            if not self.item(content):
                break
            index, rest = self.i, content[1:]
            stripped = rest.strip()
            if not stripped or stripped.startswith('#'):
                self.i += 1
                found = self.significant()
                result.append(self.node(found[0]) if found and found[0] > indent else None)
                continue
            column = indent + 1 + len(rest) - len(rest.lstrip(' '))
            if YAML_KEY.match(stripped) or self.item(stripped):
                self.lines[index] = ' ' * column + stripped  # the item's first key or nested item
                result.append(self.node(column))
            else:
                self.i += 1
                result.append(self.inline(stripped, index, indent))
        return result

    def inline(self, text, index, indent):
        if text[0] in '|>':
            return self.block(text, index, indent)
        value = self.flow(text, index) if text[0] in '[{' else self.scalar(text, index)
        found = self.significant()
        if found is not None and found[0] > indent:
            self.fail(self.i, 'Unexpected indentation; a value on several lines needs | or >.')
        return value

    def trailing(self, rest, index):
        rest = rest.strip()
        if rest and not rest.startswith('#'):
            self.fail(index, f'Unexpected text after the value: {rest}')

    def scalar(self, text, index):
        head = text[0]
        if head == '"':
            j = 1
            while j < len(text) and text[j] != '"':
                j += 2 if text[j] == '\\' else 1
            if j >= len(text):
                self.fail(index, 'Close the quoted value on the same line.')
            try:
                value = json.loads(text[:j + 1])
            except ValueError:
                self.fail(index, 'Unsupported escape in a double-quoted value.')
            self.trailing(text[j + 1:], index)
            return value
        if head == "'":
            out, j = [], 1
            while j < len(text):
                if text[j] == "'":
                    if text[j + 1:j + 2] != "'":
                        break
                    j += 1
                out.append(text[j])
                j += 1
            else:
                self.fail(index, 'Close the quoted value on the same line.')
            self.trailing(text[j + 1:], index)
            return ''.join(out)
        if head in '&*!':
            self.fail(index, 'Anchors, aliases and tags are not supported.')
        if head in '@`%?' or self.item(text):
            self.fail(index, f'Quote a value that starts with {head!r}.')
        cut = re.search(r'[ \t]#', text)
        text = text[:cut.start()].rstrip() if cut else text
        if ': ' in text or text.endswith(':'):
            self.fail(index, 'Quote a value that contains ": ".')
        if text in ('null', 'Null', 'NULL', '~'):
            return None
        if text in ('true', 'True', 'TRUE', 'false', 'False', 'FALSE'):
            return text.lower() == 'true'
        if re.fullmatch(r'[-+]?[0-9]+', text):
            return int(text)
        if re.fullmatch(r'[-+]?(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[eE][-+]?[0-9]+)?', text):
            return float(text)
        return text

    def flow(self, text, index):
        close = {'[': ']', '{': '}'}[text[0]]
        parts, current, quote, end, j = [], '', None, None, 1
        while j < len(text):
            ch = text[j]
            if quote:
                current += ch
                if (ch == '\\' and quote == '"' or ch == quote == "'" and text[j + 1:j + 2] == "'") and j + 1 < len(text):
                    current += text[j + 1]  # an escaped character, or '' inside a single-quoted value
                    j += 1
                elif ch == quote:
                    quote = None
            elif ch in '"\'' and (not current.strip() or re.search(r':[ \t]*$', current)):
                quote, current = ch, current + ch
            elif ch in '[{':
                self.fail(index, 'Nested flow collections are not supported; use block style.')
            elif ch in ']}':
                if ch != close:
                    self.fail(index, 'Mismatched flow brackets.')
                end = j
                break
            elif ch == ',':
                parts.append(current)
                current = ''
            else:
                current += ch
            j += 1
        if end is None:
            self.fail(index, 'Close the flow collection on the same line.')
        self.trailing(text[end + 1:], index)
        parts = [x.strip() for x in parts + [current]]
        if parts == ['']:
            return [] if close == ']' else {}
        if not all(parts):
            self.fail(index, 'Empty item in a flow collection.')
        if close == ']':
            return [self.scalar(x, index) for x in parts]
        result = {}
        for part in parts:
            match = YAML_KEY.match(part)
            if not match:
                self.fail(index, 'Expected "key: value" in a flow mapping.')
            if match.group(1) in result:
                self.fail(index, f'Duplicate key: {match.group(1)}')
            result[match.group(1)] = self.scalar(match.group(2).strip(), index) if match.group(2) else None
        return result

    def block(self, header, index, indent):
        match = re.fullmatch(r'([|>])(-?)(?:[ \t]+#.*)?', header)
        if not match:
            self.fail(index, 'Supported block scalars: |, |-, > and >-.')
        lines, column = [], None
        while self.i < len(self.lines):
            line = self.lines[self.i].rstrip()
            if not line.strip():
                lines.append('')
                self.i += 1
                continue
            lead = line[:len(line) - len(line.lstrip(' \t'))]
            current = len(line) - len(line.lstrip(' '))
            if column is None:
                if current <= indent:
                    break
                column = current
            elif current < column:
                break
            if '\t' in lead[:column]:
                self.fail(self.i, 'Indent with spaces; tabs are not supported.')
            lines.append(line[column:])
            self.i += 1
        while lines and lines[-1] == '':
            lines.pop()
        text = '\n'.join(lines) if match.group(1) == '|' else _fold(lines)
        return text if match.group(2) or not text else text + '\n'


def _fold(lines):
    """YAML folding: single breaks between text lines become spaces, blank lines become breaks."""
    out = ''
    for k, line in enumerate(lines):
        if k:
            prev = lines[k - 1]
            indented = prev.startswith((' ', '\t')) or line.startswith((' ', '\t'))
            if prev and not line:
                following = next((x for x in lines[k:] if x), '')
                out += '\n' if prev.startswith((' ', '\t')) or following.startswith((' ', '\t')) else ''
            elif not prev:
                out += '\n'
            else:
                out += '\n' if indented else ' '
        out += line
    return out


def parse_yaml(text, name, first_line=1):
    """Parse the documented YAML subset; refusals name the file and the line."""
    return _Yaml(text, name, first_line).parse()


def _org_keys(value, allowed, where):
    require(isinstance(value, dict), f'{where} must be a mapping.')
    unknown = sorted(k for k in value if k not in allowed and not k.startswith('x-'))
    require(not unknown, f'{where}: unknown key {unknown[0] if unknown else ""} (extension keys start with x-).')
    return value


def _org_text(value, where):
    require(isinstance(value, str) and bool(value.strip()), f'{where} must be non-empty text.')
    return value.strip()


def _org_id(value, where, pattern=SLUG):
    require(isinstance(value, str) and bool(pattern.fullmatch(value)),
            f'{where}: {value!r} must be a slug of lowercase letters, digits and hyphens.')
    return value


def has_org(root):
    return safe(root, ORG_DIR + '/org.yaml').is_file()


def org_files(root):
    """sha256 of every file under .workflow/org/, dot files excepted; bound into an org change's contract."""
    base = safe(root, ORG_DIR)
    require(base.is_dir(), f'Missing {ORG_DIR}/; this change was opened under an org. Restore it, or explore a new change.')
    files = {}
    for current, dirs, names in os.walk(base):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.'))
        for name in dirs + names:
            require(not os.path.islink(os.path.join(current, name)), f'Symlink not allowed in {ORG_DIR}/: {name}')
        for name in sorted(n for n in names if not n.startswith('.')):
            path = Path(current) / name
            files[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def _role_file(root, path):
    rel = path.relative_to(root).as_posix()
    text = path.read_text().lstrip('\ufeff').replace('\r\n', '\n')
    lines = text.split('\n')
    require(lines[0] == '---', f'{rel}:1: A role file starts with a --- line, then its frontmatter.')
    end = next((k for k in range(1, len(lines)) if lines[k] == '---'), None)
    require(end is not None, f'{rel}: Close the frontmatter with a --- line.')
    meta = parse_yaml('\n'.join(lines[1:end]), rel, 2)
    meta = _org_keys({} if meta is None else meta, {'description', 'phases', 'tier', 'effort', 'extensions', 'access', 'skills'}, rel)
    phases = meta.get('phases')
    require(isinstance(phases, list) and phases and all(x in PLAN_PHASES for x in phases)
            and len(set(phases)) == len(phases), f'{rel}: phases must list apply, check or docs, each once.')
    extensions = meta.get('extensions', [])
    require(isinstance(extensions, list), f'{rel}: extensions must be a list of extension ids.')
    for value in extensions:
        _org_id(value, f'{rel}: extension')
    access = meta.get('access', 'write')
    require(access in ('read-only', 'write'), f'{rel}: access must be read-only or write.')
    skills = meta.get('skills', [])
    require(isinstance(skills, list), f'{rel}: skills must be a list of skill slugs.')
    for value in skills:
        _org_id(value, f'{rel}: skill')
    for key in ('tier', 'effort'):
        if meta.get(key) is not None:
            _org_id(meta[key], f'{rel}: {key}', SLUG if key == 'tier' else NATIVE_ID)
    body = '\n'.join(lines[end + 1:]).strip()
    require(bool(body), f'{rel}: The role needs a body: the craft this role brings.')
    return {'description': _org_text(meta.get('description'), f'{rel}: description'), 'phases': phases,
            'tier': meta.get('tier'), 'effort': meta.get('effort'), 'extensions': extensions,
            'access': access, 'skills': skills, 'body': body, 'path': rel}


def _scorer_file(root, path):
    rel = path.relative_to(root).as_posix()
    text = path.read_text().lstrip('\ufeff').replace('\r\n', '\n')
    lines = text.split('\n')
    require(lines[0] == '---', f'{rel}:1: A scorer file starts with a --- line, then its frontmatter.')
    end = next((k for k in range(1, len(lines)) if lines[k] == '---'), None)
    require(end is not None, f'{rel}: Close the frontmatter with a --- line.')
    meta = parse_yaml('\n'.join(lines[1:end]), rel, 2)
    meta = _org_keys({} if meta is None else meta, {'name', 'stage', 'labels', 'passing_score', 'sampling_rate', 'tier'}, rel)
    name = _org_text(meta.get('name'), f'{rel}: name')
    stage = meta.get('stage')
    require(stage in ('explore', 'validate', 'check', 'task'), f'{rel}: stage must be explore, validate, check or task.')
    passing = meta.get('passing_score')
    require(isinstance(passing, (int, float)) and not isinstance(passing, bool) and 0 <= passing <= 1,
            f'{rel}: passing_score must be a number between 0 and 1.')
    rate = meta.get('sampling_rate', 100)
    require(type(rate) is int and 0 <= rate <= 100, f'{rel}: sampling_rate must be an integer from 0 to 100.')
    tier = meta.get('tier')
    if tier is not None:
        _org_id(tier, f'{rel}: tier')
    raw_labels = meta.get('labels')
    labels = []
    label_pat = re.compile(r'^[a-z0-9][a-z0-9_-]*$')
    if isinstance(raw_labels, list):
        for item in raw_labels:
            _org_keys(item, {'value', 'score'}, f'{rel}: labels')
            val = _org_id(item.get('value'), f'{rel}: labels.value', label_pat)
            sc = item.get('score')
            require(isinstance(sc, (int, float)) and not isinstance(sc, bool) and 0 <= sc <= 1,
                    f'{rel}: labels.{val}.score must be a number between 0 and 1.')
            labels.append({'value': val, 'score': float(sc)})
    elif isinstance(raw_labels, dict):
        for k, sc in raw_labels.items():
            val = _org_id(k, f'{rel}: labels', label_pat)
            require(isinstance(sc, (int, float)) and not isinstance(sc, bool) and 0 <= sc <= 1,
                    f'{rel}: labels.{val} must be a number between 0 and 1.')
            labels.append({'value': val, 'score': float(sc)})
    else:
        require(False, f'{rel}: labels must be a list of {{value, score}} or a mapping of label to score.')
    require(len(labels) >= 2 and len({x['value'] for x in labels}) == len(labels),
            f'{rel}: labels needs at least 2 unique entries.')
    require(any(x['score'] >= passing for x in labels) and any(x['score'] < passing for x in labels),
            f'{rel}: labels needs one entry >= passing_score and one < passing_score.')
    rubric = '\n'.join(lines[end + 1:]).strip()
    require(bool(rubric), f'{rel}: The scorer needs a non-empty Markdown rubric body.')
    return {'name': name, 'stage': stage, 'labels': labels, 'passing_score': float(passing),
            'sampling_rate': rate, 'tier': tier, 'rubric': rubric, 'path': rel}


def load_org(root):
    """Read and validate .workflow/org/. Unknown keys are refused unless they start with x-."""
    base = safe(root, ORG_DIR)
    require(has_org(root), f'No {ORG_DIR}/org.yaml; run org init to create the default org.')
    org_files(root)  # refuses symlinks before anything is read
    for entry in sorted(base.iterdir()):
        require(entry.name.startswith(('.', 'x-')) or entry.name in ('org.yaml', 'README.md')
                or entry.name in ('roles', 'scorers') and entry.is_dir(),
                f'{ORG_DIR}/{entry.name}: unexpected entry; the org holds org.yaml, roles/, scorers/, README.md and x- entries.')
    rel = ORG_DIR + '/org.yaml'
    data = parse_yaml(safe(root, rel).read_text(), rel)
    _org_keys(data, {'schema', 'name', 'tiers', 'lanes', 'gates', 'stages'}, rel)
    require(data.get('schema') == ORG_SCHEMA, f'{rel}: schema must be {ORG_SCHEMA}.')
    org = {'schema': ORG_SCHEMA, 'name': _org_text(data.get('name'), f'{rel}: name'),
           'tiers': {}, 'lanes': [], 'gates': {}, 'stages': {}, 'roles': {}, 'scorers': {}}
    tiers = data.get('tiers') or {}
    require(isinstance(tiers, dict), f'{rel}: tiers must be a mapping of tier names.')
    for tier, hosts in tiers.items():
        _org_id(tier, f'{rel}: tier')
        _org_keys(hosts, set(ORG_HOSTS), f'{rel}: tiers.{tier}')
        for host in ORG_HOSTS:
            if host in hosts:
                _org_id(hosts[host], f'{rel}: tiers.{tier}.{host}', NATIVE_ID)
        org['tiers'][tier] = {h: hosts.get(h, 'inherit') for h in ORG_HOSTS}
    lanes = data.get('lanes') or []
    require(isinstance(lanes, list), f'{rel}: lanes must be a list.')
    for lane in lanes:
        _org_keys(lane, {'lane', 'when', 'prompt'}, f'{rel}: lane')
        name = _org_id(lane.get('lane'), f'{rel}: lane')
        require(name not in [x['lane'] for x in org['lanes']], f'{rel}: lane {name} is declared twice.')
        entry = {'lane': name, 'when': _org_text(lane.get('when'), f'{rel}: lanes.{name}.when')}
        if lane.get('prompt') is not None:
            entry['prompt'] = _org_text(lane['prompt'], f'{rel}: lanes.{name}.prompt')
        org['lanes'].append(entry)
    gates = data.get('gates') or {}
    require(isinstance(gates, dict), f'{rel}: gates must be a mapping of gate ids.')
    for gate, spec in gates.items():
        _org_id(gate, f'{rel}: gate')
        _org_keys(spec, {'stage', 'when', 'prompt', 'by', 'on_fail'}, f'{rel}: gates.{gate}')
        require(spec.get('stage') in ('validate', 'check'), f'{rel}: gates.{gate}.stage must be validate or check.')
        require(spec.get('by', 'person') in ('person', 'agent'), f'{rel}: gates.{gate}.by must be person or agent.')
        on_fail = spec.get('on_fail')
        if on_fail is not None:
            require(spec['stage'] == 'check', f'{rel}: gates.{gate}.on_fail is allowed only on check gates.')
            require(on_fail in ('apply', 'validate'), f'{rel}: gates.{gate}.on_fail must be apply or validate.')
        entry = {'stage': spec['stage'], 'when': _org_text(spec.get('when'), f'{rel}: gates.{gate}.when'),
                 'prompt': _org_text(spec.get('prompt'), f'{rel}: gates.{gate}.prompt'),
                 'by': spec.get('by', 'person')}
        if spec['stage'] == 'check':
            entry['on_fail'] = on_fail or 'apply'
        org['gates'][gate] = entry
    roles_dir = base / 'roles'
    role_skill_dirs = {}
    if roles_dir.is_dir():
        for path in sorted(roles_dir.iterdir()):
            if path.name.startswith('.'):
                continue
            where = f'{ORG_DIR}/roles/{path.name}'
            if path.is_dir():
                rname = _org_id(path.name, where, ROLE_NAME)
                skills_sub = path / 'skills'
                require(skills_sub.is_dir() and all(c.name.startswith('.') or c.name == 'skills' for c in path.iterdir()),
                        f'{where}: role directory may hold only skills/.')
                found_skills = sorted(f.relative_to(root).as_posix() for f in skills_sub.rglob('SKILL.md'))
                role_skill_dirs[rname] = found_skills
                continue
            require(path.is_file() and path.suffix == '.md', f'{where}: roles/ holds only <role>.md files and optional <role>/skills/.')
            name = _org_id(path.stem, where, ROLE_NAME)
            require(len(name) <= 48 and name not in ('discovery', 'coordinator'),
                    f'{where}: discovery and coordination stay with the main session; pick another role name.')
            org['roles'][name] = _role_file(root, path)
    for rname, found_skills in role_skill_dirs.items():
        require(rname in org['roles'], f'{ORG_DIR}/roles/{rname}/: role skill directory requires roles/{rname}.md.')
        org['roles'][rname]['role_skills'] = found_skills
    for name, role in org['roles'].items():
        role.setdefault('role_skills', [])
        require(role['tier'] is None or role['tier'] in org['tiers'],
                f'{role["path"]}: tier {role["tier"]} is not defined in org.yaml tiers.')
    scorers_dir = base / 'scorers'
    if scorers_dir.is_dir():
        seen_names = set()
        for path in sorted(scorers_dir.iterdir()):
            if path.name.startswith('.'):
                continue
            where = f'{ORG_DIR}/scorers/{path.name}'
            require(path.is_file() and path.suffix == '.md', f'{where}: scorers/ holds only <slug>.md files.')
            sid = _org_id(path.stem, where)
            sc = _scorer_file(root, path)
            require(sc['name'] not in seen_names, f'{where}: duplicate scorer name {sc["name"]!r}.')
            seen_names.add(sc['name'])
            require(sc['tier'] is None or sc['tier'] in org['tiers'],
                    f'{sc["path"]}: tier {sc["tier"]} is not defined in org.yaml tiers.')
            org['scorers'][sid] = sc
    stages = data.get('stages') or {}
    _org_keys(stages, set(PLAN_PHASES), f'{rel}: stages')
    for phase in PLAN_PHASES:
        if phase in stages:
            role = stages[phase]
            require(isinstance(role, str), f'{rel}: stages.{phase} must name one role.')
            require(role in org['roles'], f'{rel}: stages.{phase} names role {role!r}, which has no roles/{role}.md.')
            require(phase in org['roles'][role]['phases'], f'{rel}: stages.{phase}: role {role} does not list {phase} in its phases.')
            org['stages'][phase] = role
    return org


def org_summary(org):
    roles = {name: {k: v for k, v in role.items() if k != 'body'} for name, role in org['roles'].items()}
    scorers = {name: {k: v for k, v in sc.items() if k != 'rubric'} for name, sc in org.get('scorers', {}).items()}
    return {**{k: v for k, v in org.items() if k not in ('roles', 'scorers')}, 'roles': roles, 'scorers': scorers}


def _unfenced(text):
    """Spec lines with fenced code blocks blanked, so examples never count as decisions."""
    lines, fenced = [], False
    for line in text.split('\n'):
        if line.lstrip().startswith(('```', '~~~')):
            fenced = not fenced
            lines.append('')
        else:
            lines.append('' if fenced else line.rstrip())
    return lines


def spec_lane(lines, org):
    found = [line for line in lines if line.startswith('Lane:')]
    names = [lane['lane'] for lane in org['lanes']]
    if not names:
        require(not found, 'spec.md declares a lane, but the org declares no lanes.')
        return None
    require(len(found) == 1, f'spec.md needs exactly one line "Lane: <lane> — <reason>"; found {len(found)}. Lanes: {", ".join(names)}.')
    require(not re.fullmatch(r'Lane:[ \t]*\S*[ \t]*(?:(?:—|--|-)[ \t]*)?', found[0]), 'The lane needs a reason: "Lane: <lane> — <reason>".')
    match = LANE_LINE.match(found[0])
    require(match, 'Malformed lane line; expected "Lane: <lane> — <reason>".')
    require(match.group(1) in names, f'Unknown lane {match.group(1)}; the org declares: {", ".join(names)}.')
    return {'lane': match.group(1), 'reason': match.group(2).strip()}


def spec_gates(lines, org):
    gates = sorted(k for k, g in org['gates'].items() if g['stage'] == 'validate')
    heads = [k for k, line in enumerate(lines) if re.fullmatch(r'##[ \t]+Gates[ \t]*', line)]
    require(len(heads) <= 1, 'spec.md has more than one "## Gates" section.')
    if not heads:
        require(not gates, 'spec.md needs a "## Gates" section with one line per validate gate: ' + ', '.join(gates) + '.')
        return []
    decisions, seen = [], set()
    for line in lines[heads[0] + 1:]:
        if re.match(r'#{1,2}[ \t]', line):
            break
        if not line.startswith('- '):
            continue
        match = GATE_LINE.match(line)
        require(match, f'Malformed gate line "{line}"; expected "- <gate>: applies — <answer>" '
                       'or "- <gate>: not-applicable — <reason>", with non-empty text.')
        gate, decision, text = match.groups()
        require(gate in gates, f'Unknown gate {gate}; the org\'s validate gates are: {", ".join(gates) or "none"}.')
        require(gate not in seen, f'Gate {gate} is decided twice.')
        require(decision in ('applies', 'not-applicable'), f'Gate {gate}: the decision is applies or not-applicable.')
        seen.add(gate)
        decisions.append({'id': gate, 'decision': decision, 'text': text.strip()})
    missing = [g for g in gates if g not in seen]
    require(not missing, 'spec.md must decide every validate gate; missing: ' + ', '.join(missing) + '.')
    return decisions


def org_decisions(root, p, s):
    """Lane and validate-gate decisions of a change opened under the org; None for any other change."""
    if not s.get('org'):
        return None
    org = load_org(root)
    lines = _unfenced((p / 'spec.md').read_text())
    return {'lane': spec_lane(lines, org), 'gates': spec_gates(lines, org)}


def check_gates(root, s, report):
    """Validate the check report's gate results; returns them, or [] for a change without an org."""
    if not s.get('org'):
        return []
    org = load_org(root)
    gates = {k: g for k, g in org['gates'].items() if g['stage'] == 'check'}
    entries = report.get('gates', [])
    require(isinstance(entries, list) and all(isinstance(x, dict) for x in entries), 'Expected a gates array of objects.')
    require(gates or not entries, 'The org declares no check gates; leave the gates array out.')
    seen = set()
    for item in entries:
        require(set(item) <= {'id', 'status', 'evidence', 'by'}, 'A gate result holds only id, status, evidence and by.')
        gate = item.get('id')
        require(gate in gates, f'Unknown check gate: {gate}. The org\'s check gates are: {", ".join(sorted(gates))}.')
        require(gate not in seen, f'Gate {gate} is reported twice.')
        seen.add(gate)
        require(item.get('status') in ('passed', 'failed', 'not-applicable'), f'Gate {gate}: status is passed, failed or not-applicable.')
        require(isinstance(item.get('evidence'), str) and bool(item['evidence'].strip()), f'Gate {gate} needs evidence or a reason.')
        require(item.get('by', 'agent') in ('person', 'agent'), f'Gate {gate}: by is person or agent.')
        if gates[gate]['by'] == 'person' and item['status'] == 'passed':
            require(item.get('by') == 'person', f'Gate {gate} belongs to a person: record "by": "person" only after the person answered.')
    missing = sorted(set(gates) - seen)
    require(not missing, 'Report every check gate; missing: ' + ', '.join(missing) + '.')
    return entries


def check_scores(root, s, report):
    """Validate optional project scorer results reported during check."""
    entries = report.get('scores', [])
    if not entries:
        return []
    require(s.get('org'), 'scores requires a change opened under .workflow/org/ with scorers/.')
    org = load_org(root)
    scorers = org.get('scorers', {})
    require(isinstance(entries, list) and all(isinstance(x, dict) for x in entries), 'Expected a scores array of objects.')
    seen = set()
    validated = []
    for item in entries:
        require(set(item) <= {'scorer', 'label', 'comment'}, 'A score result holds only scorer, label and optional comment.')
        sid = item.get('scorer')
        require(sid in scorers, f'Unknown scorer: {sid}. Declared scorers: {", ".join(sorted(scorers)) or "none"}.')
        require(sid not in seen, f'Scorer {sid} is reported twice.')
        seen.add(sid)
        sc = scorers[sid]
        label_map = {x['value']: x['score'] for x in sc['labels']}
        lbl = item.get('label')
        require(lbl in label_map, f'Scorer {sid}: unknown label {lbl!r}; expected one of {", ".join(label_map)}.')
        comment = item.get('comment', '')
        require(isinstance(comment, str), f'Scorer {sid}: comment must be text.')
        score_val = label_map[lbl]
        validated.append({'scorer': sid, 'label': lbl, 'score': score_val, 'passed': score_val >= sc['passing_score'], 'comment': comment.strip()})
    return validated


DEFAULT_ORG = {
    'org.yaml': '''# How this project builds software: lanes, gates and the role behind each phase.
# Read by Stip's engine and skills. Format and keys: docs/org.md in the Stip repository.
schema: stip-org/1
name: {name}

# Model tiers map one model per client; a role picks a tier. A missing client keeps its own model.
# tiers:
#   strong: {{claude-code: opus, codex: inherit, opencode: inherit}}

# Lanes: the path a change takes. Each change records one, with its reason, in spec.md.
lanes:
  - lane: bug
    when: Something that used to work is broken.
    prompt: Reproduce the failure with a test first, then fix the cause and keep the test.
  - lane: fast
    when: A small, reversible change in one place, with no effect on stored data, security or a public interface.
    prompt: Keep the contract short, with one criterion per visible effect and no tasks.md unless it helps.
  - lane: full
    when: Any other change, and whenever in doubt.
    prompt: Follow every step in full, from exploration to documentation.

# Gates: questions a person or an agent answers at validate or check. None by default.
# gates:
#   schema-signoff:
#     stage: validate
#     when: The change alters a database schema, stored data or a public API.
#     prompt: Confirm the migration plan and its rollback.
#     by: person

# The role that does each phase by default.
stages:
  apply: implementer
  check: reviewer
  docs: writer
''',
    'roles/researcher.md': '''---
description: Answers one bounded question about the code, the documents or the domain, and returns sourced findings.
phases: [apply, check, docs]
access: read-only
---

Answer the question you were given, and only that one. Read before you conclude. Name the file, line, command or page behind each finding, and keep what you observed apart from what you infer. Say what you could not check. Change no file.
''',
    'roles/implementer.md': '''---
description: Implements one slice of the approved contract, with the tests that prove its criteria.
phases: [apply]
---

Implement the slice you were given, inside its write paths. When the behaviour can be tested, start with a failing test on the agreed seam, then make it pass with the simplest change that fits the project's conventions. Keep the behaviour the contract does not change. Run the checks the project uses, and report what you ran and what you saw. When the contract turns out to be wrong or incomplete, stop and report it instead of working around it.
''',
    'roles/reviewer.md': '''---
description: Checks a change against its acceptance criteria and looks for what breaks it.
phases: [check]
access: read-only
---

Check each acceptance criterion against current evidence: run the test, read the output, open the file. Mark a criterion passed only when you observed it. Then look for what the criteria missed: edge cases, error paths, data and security risks, and behaviour the change broke elsewhere. Report each finding with its evidence and its severity. Do not fix findings yourself unless you are asked to.
''',
    'roles/writer.md': '''---
description: Updates the documentation for verified behaviour, for the people who use, maintain or run the project.
phases: [docs]
---

Document only behaviour that was verified. Find the documents the change affects and update them for their readers: users need what to do, maintainers need why and how, operators need how to run and recover. Keep the project's voice and structure, with short sections and concrete examples. List every file you changed.
''',
}


def require_single_source(root):
    require('orchestration' not in config(root),
            'Remove the "orchestration" block from .workflow/config.json: with .workflow/org/, roles, models '
            'and phases live in the org files. Move its settings into org.yaml tiers and roles/ first.')


def _org_retro(root):
    """Aggregate archived check gates and scorer labels to surface recurring guardrail candidates."""
    archive_dir = safe(root, '.workflow/archive')
    changes, failed_gates, low_scores = 0, {}, {}
    if archive_dir.is_dir():
        for folder in sorted(archive_dir.iterdir()):
            sf = folder / 'state.json'
            if not folder.is_dir() or not sf.is_file():
                continue
            changes += 1
            st = read_json(sf)
            rep = st.get('check', {}).get('report', {})
            for g in rep.get('gates', []):
                if g.get('status') == 'failed':
                    failed_gates[g['id']] = failed_gates.get(g['id'], 0) + 1
            for sc in st.get('check', {}).get('scores', []):
                if not sc.get('passed', True):
                    key = f"{sc['scorer']}:{sc['label']}"
                    low_scores[key] = low_scores.get(key, 0) + 1
    candidates = [f'Add guardrail for recurring failed gate {gid} ({n}x)' for gid, n in sorted(failed_gates.items(), key=lambda x: -x[1])]
    candidates += [f'Add guardrail for recurring scorer signal {k} ({n}x)' for k, n in sorted(low_scores.items(), key=lambda x: -x[1])]
    return {'archived_changes': changes, 'failed_gates': failed_gates, 'failing_scores': low_scores, 'guardrail_candidates': candidates}


def _yaml_quote(text):
    return json.dumps(str(text), ensure_ascii=False)


def _org_export_ofs(root, data, out_dir=None):
    """Render a portable Open Factory Spec (v0.1) tree from .workflow/org/."""
    files = {}
    stages_yaml = ['    explore:', '      worker: foreman',
                   '      prompt: "Run stip-explore: frame the problem, decisions, lane and guardrails."',
                   '      to:', '        - to: validate']
    v_gates = [(gid, g) for gid, g in sorted(data['gates'].items()) if g['stage'] == 'validate']
    c_gates = [(gid, g) for gid, g in sorted(data['gates'].items()) if g['stage'] == 'check']
    stages_yaml += ['    validate:', '      worker: foreman',
                    '      prompt: "Run stip-validate: write spec.md with AC-n criteria and record explicit approval."']
    if v_gates:
        stages_yaml.append('      gates:')
        for gid, g in v_gates:
            stages_yaml += [f'        - name: {gid}', f'          when: {_yaml_quote(g["when"])}',
                            f'          prompt: {_yaml_quote(g["prompt"])}']
    stages_yaml += ['      to:', '        - to: apply']
    for phase, next_phase, default_prompt in (
        ('apply', 'check', 'Run stip-apply: implement the approved vertical slices test-first.'),
        ('check', 'docs', 'Run stip-check: verify every AC-n against fresh observed evidence.'),
        ('docs', 'end', 'Run stip-docs and stip-archive: update affected docs and create a scoped commit.'),
    ):
        worker = data['stages'].get(phase, 'foreman')
        stages_yaml += [f'    {phase}:', f'      worker: {worker}', f'      prompt: {_yaml_quote(default_prompt)}']
        if phase == 'check' and c_gates:
            stages_yaml.append('      gates:')
            for gid, g in c_gates:
                stages_yaml += [f'        - name: {gid}', f'          when: {_yaml_quote(g["when"])}',
                                f'          prompt: {_yaml_quote(g["prompt"])}']
        stages_yaml += ['      to:', f'        - to: {next_phase}']
    factory_lines = [
        'schemaVersion: "0.1"',
        f'name: {_yaml_quote(data["name"])}',
        'repositories:',
        f'  - name: {_yaml_quote(root.name or data["name"])}',
        'workerDefaults:',
        '  model: inherit',
        'blueprint:',
        '  worker: foreman',
        '  start:',
        '    to: explore',
        '  stages:',
        *stages_yaml,
    ]
    if data['lanes']:
        factory_lines.append('x-stip-lanes:')
        for ln in data['lanes']:
            factory_lines += [f'  - lane: {ln["lane"]}', f'    when: {_yaml_quote(ln["when"])}']
            if ln.get('prompt'):
                factory_lines.append(f'    prompt: {_yaml_quote(ln["prompt"])}')
    files['factory.yaml'] = '\n'.join(factory_lines) + '\n'
    files['workers/foreman/worker.md'] = (
        '---\nworkerRole: foreman\ndescription: "Stip coordinator: discovery, contract approval, delegation, and archive."\n---\n\n'
        'Coordinate the Stip lifecycle (`stip-explore` → `stip-validate` → `stip-apply` → `stip-check` → `stip-docs` → `stip-archive`). '
        'Never bypass user approval or observed evidence.\n'
    )
    for rname, role in sorted(data['roles'].items()):
        fm = ['---', 'workerRole: custom', f'description: {_yaml_quote(role["description"])}',
              f'x-stip-phases: [{", ".join(role["phases"])}]', f'x-stip-access: {role["access"]}']
        if role.get('tier'):
            fm.append(f'x-stip-tier: {role["tier"]}')
        if role.get('extensions'):
            fm.append(f'x-stip-extensions: [{", ".join(role["extensions"])}]')
        fm.append('---')
        files[f'workers/{rname}/worker.md'] = '\n'.join(fm) + '\n\n' + role['body'] + '\n'
    for sid, sc in sorted(data.get('scorers', {}).items()):
        fm = ['---', f'name: {_yaml_quote(sc["name"])}']
        if sc['stage'] == 'task':
            fm.append('scopeMode: task')
        else:
            fm.append(f'stages: [{sc["stage"]}]')
        fm.append(f'passingScore: {sc["passing_score"]}')
        fm.append(f'samplingRate: {sc["sampling_rate"]}')
        fm.append('labels:')
        for lbl in sc['labels']:
            fm += [f'  - value: {lbl["value"]}', f'    score: {lbl["score"]}']
        fm.append('---')
        files[f'scorers/{sid}/scorer.md'] = '\n'.join(fm) + '\n\n' + sc['rubric'] + '\n'
    written = []
    if out_dir:
        dest = Path(out_dir).expanduser().absolute()
        for rel, content in sorted(files.items()):
            write(dest / rel, content)
            written.append(str(dest / rel))
    return {'format': 'ofs', 'schemaVersion': '0.1', 'written': written, 'files': sorted(files) if written else files}


def export_bench(root, args):
    """Export an archived Stip change into a reproducible benchmark task (Stip JSON or OFS v0.1 YAML)."""
    cid = slug(args.id)
    folder = safe(root, f'.workflow/archive/{cid}')
    require(folder.is_dir() and (folder / 'state.json').is_file(), f'Archived change not found: .workflow/archive/{cid}')
    st = read_json(folder / 'state.json')
    spec_text = (folder / 'spec.md').read_text() if (folder / 'spec.md').is_file() else ''
    prop_text = (folder / 'proposal.md').read_text() if (folder / 'proposal.md').is_file() else ''
    ac_lines = [line.strip()[2:].strip() for line in spec_text.splitlines() if re.match(r'^-\s+AC-\d+\s*:', line.strip())]
    title = next((l.lstrip('#').strip() for l in prop_text.splitlines() if l.startswith('# ')), cid)
    base_sha = st.get('base_head') or ''
    if args.format == 'ofs':
        lines = [
            f'title: {_yaml_quote(title)}',
            f'prompt: {_yaml_quote(prop_text.strip() or title)}',
            'successCriteria:',
            *(f'  - {_yaml_quote(c)}' for c in (ac_lines or ['Acceptance criteria from spec.md pass.'])),
            'startingRepoRefs:',
            f'  - repository: {_yaml_quote(root.name or "repo")}',
            f'    commit: {_yaml_quote(base_sha)}',
            f'tags: [{", ".join(st.get("extensions", []) or ["stip-archive"])}]',
        ]
        payload = '\n'.join(lines) + '\n'
        if args.out:
            out_path = Path(args.out).expanduser().absolute()
            write(out_path, payload)
            return {'format': 'ofs', 'archive': cid, 'out': str(out_path)}
        return {'format': 'ofs', 'archive': cid, 'yaml': payload}
    task = {
        'id': cid,
        'title': title,
        'starting_commit': base_sha,
        'extensions': st.get('extensions', []),
        'project': f'Repository at commit {base_sha[:12]} (target spec: {st.get("target", cid)}).',
        'user_message': prop_text.strip() or title,
        'success_criteria': ' '.join(ac_lines) or 'All archived acceptance criteria pass.',
        'checklist': ac_lines or ['Meets archived contract.'],
    }
    if args.out:
        out_path = Path(args.out).expanduser().absolute()
        write_json(out_path, task)
        return {'format': 'stip', 'archive': cid, 'out': str(out_path)}
    return {'format': 'stip', 'archive': cid, 'task': task}


def _extract_ac_lines(spec_text, wanted=None):
    out = []
    for line in spec_text.splitlines():
        m = re.match(r'^-\s+(AC-\d+)\s*:\s*(.*)$', line.strip())
        if m and (wanted is None or m.group(1) in wanted):
            out.append(f'- {m.group(1)}: {m.group(2).strip()}')
    return out


def _route_docs_index(root, paths):
    """Return matching rows from docs/INDEX.md whose scope covers any of `paths` (or whole system)."""
    idx = safe(root, 'docs/INDEX.md')
    if not idx.is_file():
        return []
    matched = []
    norm_paths = [p.rstrip('/') for p in paths]
    for line in idx.read_text().splitlines():
        if not line.strip().startswith('|') or line.strip().startswith('|---') or 'Scope' in line and 'Document' in line:
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) < 2:
            continue
        scope_cell, doc_cell = cells[0], cells[1]
        status_cell = cells[3].lower() if len(cells) >= 4 else ''
        if status_cell in ('deprecated', 'superseded'):
            continue
        sc = scope_cell.strip('` ').rstrip('/')
        if sc in ('.', 'Whole system', 'whole system', '*') or not norm_paths:
            matched.append({'scope': scope_cell, 'doc': doc_cell})
            continue
        if any(p == sc or p.startswith(sc + '/') or sc.startswith(p + '/') for p in norm_paths):
            matched.append({'scope': scope_cell, 'doc': doc_cell})
    return matched


def brief(root, args):
    """Compile a minimal, prompt-cache-ordered context brief for one phase or v2 task (0 LLM tokens)."""
    p, s = load(root, args.id)
    phase = args.phase
    spec_text = (p / 'spec.md').read_text() if (p / 'spec.md').is_file() else ''
    task = None
    if args.task:
        require(s['schema_version'] == 2, f'Change {args.id} has no v2 execution plan for --task {args.task}.')
        plan_data = validate_task_plan(root, p, s)
        task = next((t for t in plan_data['tasks'] if t['id'] == args.task), None)
        require(task is not None, f'Unknown task in execution plan: {args.task}')
        phase = task['phase']
    wanted_ac = set(task['criteria']) if task else None
    ac_lines = _extract_ac_lines(spec_text, wanted_ac)
    ext_refs = {k: v['references'][phase]['path'] for k, v in extension_data(root, s['extensions']).items()
                if phase in v['references']}
    lane_info, phase_gates = None, []
    if s.get('org') and has_org(root):
        org_data = load_org(root)
        dec = org_decisions(root, p, s)
        if dec and dec.get('lane'):
            ln = next((x for x in org_data['lanes'] if x['lane'] == dec['lane']['lane']), None)
            lane_info = {**dec['lane'], **({'prompt': ln['prompt']} if ln and ln.get('prompt') else {})}
        phase_gates = [{'id': gid, 'when': g['when'], 'prompt': g['prompt'], 'by': g['by'],
                        **({'on_fail': g['on_fail']} if 'on_fail' in g else {})}
                       for gid, g in sorted(org_data['gates'].items()) if g['stage'] == phase]
    focus_paths = []
    if task:
        focus_paths = list(task.get('write_paths', [])) + list(task.get('read_paths', [])) + [
            x['path'] for x in task.get('inputs', [])]
    routed_docs = _route_docs_index(root, focus_paths)

    # Order from stable prefix to dynamic task slice for optimal prompt caching.
    md = [f'# Stip Brief: {args.id} ({phase})', '']
    if ext_refs:
        md.append('## Extension references (read only these)')
        md += [f'- `{k}`: `{path}`' for k, path in sorted(ext_refs.items())]
        md.append('')
    if lane_info:
        md.append(f"**Lane:** `{lane_info['lane']}` — {lane_info['reason']}" +
                  (f" ({lane_info['prompt']})" if lane_info.get('prompt') else ''))
    if phase_gates:
        md.append('## Gates for this phase')
        md += [f"- `{g['id']}` ({g['by']}): {g['prompt']} *(when: {g['when']})*" for g in phase_gates]
        md.append('')
    if routed_docs:
        md.append('## Routed docs (from docs/INDEX.md)')
        md += [f"- {d['scope']}: {d['doc']}" for d in routed_docs]
        md.append('')
    if task:
        md += ['## Task', f"- **ID:** `{task['id']}` · **Role:** `{task['role']}` · **Phase:** `{task['phase']}`",
               f"- **Objective:** {task['objective']}",
               f"- **Write paths:** {', '.join(f'`{x}`' for x in task['write_paths']) or 'none (read-only)'}"]
        if task.get('inputs'):
            md.append('- **Bounded inputs:** ' + ', '.join(
                f"`{i['path']}`" + (f" ({i['note']})" if i.get('note') else '') for i in task['inputs']))
        elif task.get('read_paths'):
            md.append('- **Read paths:** ' + ', '.join(f'`{x}`' for x in task['read_paths']))
        if task.get('expected_output'):
            md.append(f"- **Expected output:** {task['expected_output']}")
        md.append('')
    md.append('## Acceptance criteria')
    md += ac_lines or ['- (none declared yet)']
    brief_md = '\n'.join(md).strip() + '\n'
    return {
        'change': args.id, 'phase': phase, 'task': task['id'] if task else None,
        'criteria': ac_lines, 'extensions': ext_refs, 'lane': lane_info, 'gates': phase_gates,
        'routed_docs': routed_docs, 'estimated_tokens': (len(brief_md) + 3) // 4,
        'brief': brief_md,
    }


def doctor(root, args):
    """Fast, offline health & token-budget audit of a Stip repository."""
    errors, warnings = [], []
    wf = root / '.workflow'
    if not wf.is_dir():
        return {'ok': False, 'errors': ['Missing .workflow/; run stip-bootstrap first.'], 'warnings': [], 'summary': {}}
    cfg = None
    try:
        cfg = config(root)
    except WorkflowError as exc:
        errors.append(str(exc))
    if not (wf / 'project.md').is_file():
        warnings.append('Missing .workflow/project.md.')
    agents_path = root / 'AGENTS.md'
    agents_tok = (len(agents_path.read_text()) + 3) // 4 if agents_path.is_file() else 0
    if not agents_path.is_file():
        warnings.append('Missing AGENTS.md.')
    elif agents_tok > 1000:
        warnings.append(f'AGENTS.md is ~{agents_tok} tokens (loaded every turn); keep under ~800 tokens.')
    org_info = {'present': has_org(root)}
    if has_org(root):
        try:
            require_single_source(root)
            od = load_org(root)
            org_info.update(valid=True, roles=len(od['roles']),
                            read_only_roles=sum(1 for r in od['roles'].values() if r.get('access') == 'read-only'),
                            lanes=len(od['lanes']), gates=len(od['gates']), scorers=len(od.get('scorers', {})))
        except WorkflowError as exc:
            org_info['valid'] = False
            errors.append(f'org invalid: {exc}')
    enabled_ids = [k for k, v in (cfg or {}).get('extensions', {}).items() if isinstance(v, dict) and v.get('enabled') is True]
    ext_explore_toks = []
    if enabled_ids:
        try:
            edata = extension_data(root, enabled_ids)
            for v in edata.values():
                ep = root / v['references']['explore']['path']
                if ep.is_file():
                    ext_explore_toks.append((len(ep.read_text()) + 3) // 4)
        except WorkflowError as exc:
            errors.append(f'extensions invalid: {exc}')
    active_changes, stale_approvals = 0, []
    cdir = wf / 'changes'
    if cdir.is_dir():
        for ch in sorted(cdir.iterdir()):
            if ch.is_dir() and (ch / 'state.json').is_file():
                active_changes += 1
                try:
                    p, s = load(root, ch.name)
                    if s.get('approval') and s['approval'].get('digest') != digest(contract(root, p, s)):
                        stale_approvals.append(ch.name)
                except WorkflowError:
                    pass
    if stale_approvals:
        warnings.append('Changes with stale approval: ' + ', '.join(stale_approvals))
    docs_index = (root / 'docs/INDEX.md').is_file()
    if (root / 'docs').is_dir() and not docs_index:
        warnings.append('docs/ exists without docs/INDEX.md (agent router missing).')
    avg_ext = sum(ext_explore_toks) // len(ext_explore_toks) if ext_explore_toks else 0
    return {
        'ok': not errors,
        'errors': errors,
        'warnings': warnings,
        'token_budget': {
            'agents_md_tokens': agents_tok,
            'enabled_extensions': len(enabled_ids),
            'avg_explore_ext_tokens': avg_ext,
        },
        'summary': {
            'org': org_info,
            'active_changes': active_changes,
            'docs_index': docs_index,
        },
    }


def org(root, args):
    config(root)
    base = safe(root, ORG_DIR)
    if args.org_action == 'init':
        require(not base.exists(), f'{ORG_DIR}/ already exists; edit it, then run org check.')
        require_single_source(root)
        name = json.dumps(root.name or 'project', ensure_ascii=False)
        for rel, text in DEFAULT_ORG.items():
            write(base / rel, text.format(name=name) if rel == 'org.yaml' else text)
        result = load_org(root)
        return {'status': 'created', 'files': sorted(org_files(root)), 'org': org_summary(result)}
    if args.org_action == 'retro':
        return _org_retro(root)
    require(has_org(root), f'No {ORG_DIR}/org.yaml; run org init to create the default org.')
    require_single_source(root)
    data = load_org(root)
    if args.org_action == 'check':
        return {'status': 'valid', 'org': org_summary(data), 'files': org_files(root)}
    if args.org_action == 'export':
        return _org_export_ofs(root, data, args.out)
    helper = Path(__file__).resolve().with_name('configure_agents.py')
    require(helper.is_file(), 'org sync needs configure_agents.py next to workflow.py; run it from a Stip skill\'s scripts directory.')
    import importlib.util
    spec = importlib.util.spec_from_file_location('stip_configure_agents', helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    capabilities = read_json(Path(args.capabilities)) if args.capabilities else None
    try:
        return module.configure(root, args.host, capabilities, args.coordinator_model, args.dry_run, org=data)
    except (ValueError, TypeError) as exc:
        raise WorkflowError(str(exc)) from exc


def task_path(root, value, writable=False):
    require(isinstance(value, str) and bool(value) and value == value.strip(), 'Task paths must be nonempty relative paths.')
    require('\\' not in value and not any(x in value for x in '*?[]\x00\n\r'), 'Task paths must be literal paths, not globs.')
    path = Path(value)
    require(path.as_posix() == value and value != '.', 'Task paths must use canonical relative paths.')
    safe(root, value)
    require(path.parts[0].casefold() != '.git', 'Tasks cannot access Git internals.')
    require(not writable or path.parts[0].casefold() != '.workflow', 'Workers cannot own workflow metadata.')
    return value

def validate_task_plan(root, p, s, data=None):
    """Validate the semantic task contract; progress and model settings live elsewhere."""
    if data is None:
        data = read_json(safe(p, 'execution-plan.json'))
    require(isinstance(data, dict) and set(data) == {'version', 'tasks'} and type(data.get('version')) is int and data['version'] == 1,
            'Execution plan expects version=1 and tasks only.')
    tasks = data['tasks']
    require(isinstance(tasks, list) and 0 < len(tasks) <= 200, 'Execution plan requires 1 to 200 tasks.')
    criterion_ids = set(criteria(p))
    roles = load_org(root)['roles'] if s.get('org') else None
    by_id = {}
    normalized = []
    fields = {'id', 'role', 'phase', 'criteria', 'depends_on', 'write_paths', 'objective'}
    optional = {'read_paths', 'inputs', 'expected_output'}
    for task in tasks:
        require(isinstance(task, dict) and fields <= task.keys() and task.keys() <= fields | optional,
                'Task requires id, role, phase, criteria, depends_on, write_paths, objective; only read_paths, inputs and expected_output are optional.')
        identifier, role = task['id'], task['role']
        require(isinstance(identifier, str) and isinstance(role, str), 'Task id and role must be strings.')
        slug(identifier); slug(role)
        require(identifier not in by_id, f'Duplicate task id: {identifier}')
        require(role != 'discovery', 'Discovery stays with the main coordinator; use research for a bounded helper task.')
        require(task['phase'] in PLAN_PHASES, f'Invalid task phase for {identifier}: use apply, check or docs.')
        if roles is not None:
            require(role in roles, f'Task {identifier}: role {role} is not a role of the org ({", ".join(sorted(roles)) or "none"}).')
            require(task['phase'] in roles[role]['phases'], f'Task {identifier}: role {role} does not list the {task["phase"]} phase.')
            if roles[role].get('access') == 'read-only':
                require(not task['write_paths'], f'Task {identifier}: read-only role {role} cannot declare write_paths.')
        require(isinstance(task['objective'], str) and bool(task['objective'].strip()), f'Task {identifier} needs an objective.')
        require(isinstance(task['criteria'], list) and task['criteria'] and all(isinstance(x, str) for x in task['criteria'])
                and len(set(task['criteria'])) == len(task['criteria']) and set(task['criteria']) <= criterion_ids,
                f'Task {identifier} must reference existing unique acceptance criteria.')
        dependencies = task['depends_on']
        require(isinstance(dependencies, list) and all(isinstance(x, str) for x in dependencies)
                and len(set(dependencies)) == len(dependencies) and identifier not in dependencies,
                f'Task {identifier} has invalid dependencies.')
        for key in ('write_paths', 'read_paths'):
            paths = task.get(key, [])
            require(isinstance(paths, list) and all(isinstance(x, str) for x in paths) and len(paths) == len(set(paths)),
                    f'Task {identifier} needs a unique {key} array.')
            for path in paths:
                task_path(root, path, writable=key == 'write_paths')
        if 'inputs' in task:
            raw_inputs = task['inputs']
            require(isinstance(raw_inputs, list) and len(raw_inputs) <= 50, f'Task {identifier}: inputs must be a list of at most 50 entries.')
            norm_inputs = []
            for entry in raw_inputs:
                if isinstance(entry, str):
                    norm_inputs.append({'path': task_path(root, entry, writable=False)})
                elif isinstance(entry, dict) and set(entry) <= {'path', 'note'} and 'path' in entry:
                    item = {'path': task_path(root, entry['path'], writable=False)}
                    if 'note' in entry:
                        require(isinstance(entry['note'], str) and bool(entry['note'].strip()), f'Task {identifier}: input note must be nonempty text.')
                        item['note'] = entry['note'].strip()
                    norm_inputs.append(item)
                else:
                    require(False, f'Task {identifier}: each input must be a relative path or {{path, note}}.')
        if 'expected_output' in task:
            require(isinstance(task['expected_output'], str) and bool(task['expected_output'].strip()), 'Expected output must be nonempty text.')
        normalized_task = dict(task)
        for key in ('criteria', 'depends_on', 'write_paths'):
            normalized_task[key] = sorted(task[key])
        normalized_task['read_paths'] = sorted(task.get('read_paths', []))
        if 'inputs' in task:
            normalized_task['inputs'] = sorted(norm_inputs, key=lambda x: (x['path'], x.get('note', '')))
        normalized.append(normalized_task)
        by_id[identifier] = normalized_task
    require(set().union(*(set(t['criteria']) for t in tasks)) == criterion_ids, 'Task plan must cover every acceptance criterion.')
    ancestors = {}
    visiting = set()
    def visit(identifier):
        require(identifier not in visiting, 'Execution plan contains a dependency cycle.')
        if identifier in ancestors:
            return ancestors[identifier]
        visiting.add(identifier)
        result = set()
        task = by_id[identifier]
        for dependency in task['depends_on']:
            require(dependency in by_id, f'Unknown dependency: {dependency}')
            require(PLAN_PHASES.index(by_id[dependency]['phase']) <= PLAN_PHASES.index(task['phase']),
                    f'Task {identifier} depends on a later phase: {dependency}')
            result.add(dependency)
            result.update(visit(dependency))
        visiting.remove(identifier)
        ancestors[identifier] = result
        return result
    for identifier in by_id:
        visit(identifier)
    for index, task in enumerate(normalized):
        for other in normalized[index + 1:]:
            if task['phase'] != other['phase'] or task['id'] in ancestors[other['id']] or other['id'] in ancestors[task['id']]:
                continue
            for left in task['write_paths']:
                for right in other['write_paths']:
                    a, b = left.casefold(), right.casefold()
                    require(not (a == b or a.startswith(b + '/') or b.startswith(a + '/')),
                            f'Independent tasks {task["id"]} and {other["id"]} have overlapping write ownership: {left}, {right}')
    return {'version': 1, 'tasks': sorted(normalized, key=lambda t: t['id'])}

def runtime_state(root, p, s, required=False, orphans=None):
    """Validate the private registry; with an orphans list, jobs of tasks absent from the plan are collected, not refused."""
    path = safe(root, f'.workflow/.runtime/{s["id"]}/state.json')
    if not path.exists():
        require(not required, 'Orchestration runtime state is missing; reconcile native sessions before finalizing.')
        return None
    data = read_json(path)
    require(isinstance(data, dict) and type(data.get('version')) is int and data.get('version') == 1
            and data.get('change_id') == s['id'] and isinstance(data.get('jobs'), list)
            and isinstance(data.get('retired_jobs', []), list), 'Invalid orchestration runtime state.')
    for job in data.get('retired_jobs', []):  # Moved aside by rebase: shape only, never gates.
        require(isinstance(job, dict) and isinstance(job.get('task_id'), str) and type(job.get('attempt')) is int and job['attempt'] >= 1
                and job.get('status') in JOB_STATUSES - ACTIVE_JOB_STATUSES and job.get('acceptance') in {'pending', 'accepted', 'rejected'},
                'Invalid retired worker record.')
    # Only the installed task ids matter here; criterion coverage is checked by the contract, so a spec revision
    # in progress (spec edited before its replacement plan) cannot lock the registry or block plan --file.
    installed = read_json(safe(p, 'execution-plan.json'))
    require(isinstance(installed, dict) and isinstance(installed.get('tasks'), list)
            and all(isinstance(t, dict) and isinstance(t.get('id'), str) for t in installed['tasks']), 'Invalid installed execution plan.')
    tasks = {t['id'] for t in installed['tasks']}
    seen = set()
    sessions = {}
    for job in data['jobs']:
        require(isinstance(job, dict), 'Invalid worker record.')
        identifier, attempt = job.get('task_id'), job.get('attempt')
        require(isinstance(identifier, str) and type(attempt) is int and attempt >= 1,
                'Worker record needs a known task_id and a positive attempt.')
        if identifier not in tasks:
            require(orphans is not None, f'Worker record needs a known task_id and a positive attempt (task {identifier} is not in the plan; run runtime rebase).')
            orphans.append(identifier)
        require((identifier, attempt) not in seen, 'Duplicate task attempt in orchestration runtime state.')
        seen.add((identifier, attempt))
        require(job.get('status') in JOB_STATUSES and job.get('acceptance') in {'pending', 'accepted', 'rejected'},
                'Invalid worker status or acceptance.')
        session = job.get('session_id')
        require(session is None or isinstance(session, str) and bool(session.strip()), 'Invalid native worker session id.')
        if session:
            require(session not in sessions or sessions[session] == identifier, 'A native session cannot own unrelated tasks.')
            sessions[session] = identifier
        if job['acceptance'] == 'accepted':
            require(job['status'] == 'returned' and session, 'An accepted contribution requires a returned native session.')
    return data

def latest_attempts(jobs):
    latest = {}
    for job in jobs:
        if job['attempt'] > latest.get(job['task_id'], {}).get('attempt', 0):
            latest[job['task_id']] = job
    return latest

def quiescent(root, p, s, phases=()):
    if s['schema_version'] != 2:
        return None
    data = runtime_state(root, p, s, required=True)
    require(data.get('contract_digest') == contract(root, p, s), 'Worker registry belongs to a different contract; reconcile it before finalizing.')
    require(not any(j['status'] in ACTIVE_JOB_STATUSES for j in data['jobs']),
            'Workers are active or their outcome is unknown; reconcile native sessions before finalizing.')
    latest = latest_attempts(data['jobs'])
    for job in latest.values():
        require(not (job.get('isolated') is True and job['acceptance'] == 'accepted' and job.get('integrated') is not True),
                f'Task {job["task_id"]} has an accepted isolated contribution that is not integrated; run runtime integrate first.')
    for task in validate_task_plan(root, p, s)['tasks']:
        if task['phase'] in phases:
            require(latest.get(task['id'], {}).get('acceptance') == 'accepted',
                    f'Task {task["id"]} has no accepted contribution for its latest attempt.')
    return data

def execution_summary(root, p, s, registry, subject):
    """Export a bounded public provenance projection, never the private registry."""
    def text(value, field, limit=512):
        require(value is None or isinstance(value, str) and len(value.encode('utf-8')) <= limit
                and not any(c in value for c in '\x00\n\r'), f'Invalid or oversized execution summary {field}.')
        return value

    def model(value):
        if isinstance(value, dict):
            identifier = text(value.get('id'), 'model id')
            provider = text(value.get('providerID'), 'model provider')
            variant = text(value.get('variant'), 'model variant')
            value = ((provider + '/' if provider else '') + identifier + ('#' + variant if variant else '')) if identifier else None
        elif not isinstance(value, str):
            value = None
        return text(None if value in ('', 'inherit') else value, 'model reference')

    latest = {}
    for job in registry['jobs']:
        if job['attempt'] > latest.get(job['task_id'], {}).get('attempt', 0):
            latest[job['task_id']] = job
    tasks = []
    for task in validate_task_plan(root, p, s)['tasks']:
        job = latest[task['id']]
        profile = job.get('profile') if isinstance(job.get('profile'), dict) else {}
        effort = profile.get('effort')
        tasks.append({'task_id': task['id'], 'role': task['role'], 'phase': task['phase'],
                      'criteria': task['criteria'], 'attempt': job['attempt'],
                      'session_id': text(job['session_id'], 'session id'),
                      'status': job['status'], 'acceptance': job['acceptance'],
                      'requested_model': model(profile.get('model')),
                      'actual_model': model(job.get('actual_model')),
                      'effort': text(None if effort in ('inherit', 'model default') else effort, 'effort', 64),
                      'fast': profile.get('fast') if type(profile.get('fast')) is bool else None,
                      'native_outcome': job.get('native_outcome') if job.get('native_outcome') in ('succeeded', 'failed', 'interrupted') else None})
    summary = {'version': 1, 'change_id': s['id'], 'contract_digest': registry['contract_digest'],
               'subject_digest': digest(subject), 'archived_at': now(), 'tasks': tasks}
    require(len((json.dumps(summary, ensure_ascii=False, indent=2) + '\n').encode('utf-8')) <= 256 * 1024,
            'Execution summary exceeds 256 KiB; reconcile the public provenance before archive.')
    return summary

def plan(root, args):
    p, s = load(root, args.id)
    if not args.file:
        require(s['schema_version'] == 2, 'This change uses schema v1; enable orchestration with plan --file before approval.')
        return {'change': s['id'], 'schema_version': 2, 'plan': validate_task_plan(root, p, s)}
    require(s['schema_version'] == 2 or not (s.get('approval') or 'baseline' in s) or args.migrate,
            'An approved v1 change needs explicit --migrate; this invalidates its approval.')
    value = read_json(Path(args.file)) if args.file != '-' else json.load(sys.stdin)
    validated = validate_task_plan(root, p, s, value)
    runtime_path = safe(root, f'.workflow/.runtime/{s["id"]}/state.json')
    if runtime_path.exists():
        existing = runtime_state(root, p, s, orphans=[])
        require(not any(j['status'] in ACTIVE_JOB_STATUSES for j in existing['jobs']), 'Stop and reconcile workers before changing their contract.')
    old_plan = safe(p, 'execution-plan.json')
    before = old_plan.read_bytes() if old_plan.exists() else None
    state_before = (p / 'state.json').read_bytes()
    try:
        write_json(old_plan, validated)
        s['schema_version'] = 2
        for key in ('approval', 'check', 'documentation'):
            s.pop(key, None)
        save(p, s, 'draft')
    except Exception:
        if before is None:
            old_plan.unlink(missing_ok=True)
        else:
            write(old_plan, before.decode())
        write(p / 'state.json', state_before.decode())
        raise
    return {'change': s['id'], 'schema_version': 2, 'phase': 'draft', 'plan': validated,
            'note': 'Review and explicitly approve the task contract before apply; any existing source baseline was preserved.'}

def status(root, args):
    p, s = load(root, args.id)
    value = contract(root, p, s)
    result = dict(s) if not args.compact else {
        key: s[key] for key in ('schema_version', 'id', 'target', 'extensions', 'phase', 'updated_at') if key in s}
    result['approval_current'] = s.get('approval', {}).get('contract_digest') == value
    result['contract_digest'] = value
    if s.get('org'):
        try:
            result['org'] = {**org_decisions(root, p, s),
                             'check_gates': s.get('check', {}).get('report', {}).get('gates', [])}
        except WorkflowError as exc:
            result['org'] = {'error': str(exc)}
    if s['schema_version'] == 2:
        result['plan'] = validate_task_plan(root, p, s)
        try:
            runtime = runtime_state(root, p, s)
            result['runtime'] = None if runtime is None else {
                'contract_current': runtime.get('contract_digest') == value,
                'jobs': [{key: j[key] for key in ('task_id', 'session_id', 'status', 'acceptance', 'attempt') if key in j}
                         for j in runtime['jobs']]}
        except WorkflowError as exc:
            result['runtime'] = {'error': str(exc)}
    return result

def approved(root, p, s):
    require(s.get('approval', {}).get('contract_digest') == contract(root, p, s),
            'Contract or selected extension changed. Validate and obtain user approval again.')

def bootstrap(root, args):
    safe(root, 'AGENTS.md')
    for name in ('project.md', 'config.json', 'specs', 'changes', 'archive'):
        safe(root, '.workflow/' + name)
    cfg = root / '.workflow/config.json'
    if cfg.exists():
        config(root)
    else:
        write_json(cfg, {'schema_version': 1, 'extensions': {}, 'settings': {'require_user_approval': True}})
    for name in ('specs', 'changes', 'archive'):
        (root / '.workflow' / name).mkdir(parents=True, exist_ok=True)
    project = root / '.workflow/project.md'
    if not project.exists():
        write(project, '# Project\n\n## Intent\n\nNot assessed yet.\n\n## Project map\n\n'
              '| Area | Status | Evidence |\n|---|---|---|\n\n'
              'Use established, inferred, incomplete, missing, or not-applicable.\n'
              'Record actual paths and observations; code is not proof of desired behavior.\n')
    agents = root / 'AGENTS.md'
    existing = agents.read_text() if agents.exists() else ''
    require(existing.count(MARKER) == existing.count(END) and existing.count(MARKER) <= 1,
            'Malformed existing workflow block in AGENTS.md; repair it explicitly.')
    if MARKER not in existing:
        write(agents, existing.rstrip() + ('\n\n' if existing.strip() else '') + GUIDANCE)
    return {'status': 'bootstrapped', 'assessment': 'Agent must inspect and populate project.md; no maturity inferred.'}

def explore(root, args):
    config(root)
    p = change_dir(root, args.id)
    require(not p.exists(), 'Change already exists; edit its proposal or spec to continue exploration.')
    require(not safe(root, f'.workflow/archive/{args.id}').exists(), 'Id already archived; use a new change id.')
    selected = list(dict.fromkeys(args.extension))
    ext = extension_data(root, selected)
    organization = load_org(root) if has_org(root) else None
    target = slug(args.target or args.id)
    current = safe(root, f'.workflow/specs/{target}.md')
    proposal = '# ' + (args.title or args.id) + '\n\n## Problem\n\n## Scope\n\n## Decisions and open questions\n'
    write(p / 'proposal.md', proposal)
    write(p / 'spec.md', current.read_text() if current.exists() else '# ' + (args.title or args.id) + '\n\n## Intent\n\n## Acceptance criteria\n')
    write(p / 'evidence.md', '# Evidence\n\nNo verification recorded.\n')
    s = {'schema_version': 1, 'id': args.id, 'target': target, 'extensions': selected,
         'target_before': hashlib.sha256(current.read_bytes()).hexdigest() if current.exists() else None,
         'created_at': now()}
    result = {'change': args.id, 'phase': 'exploring', 'extensions': ext}
    if organization:
        s['org'] = True
        result['org'] = {'name': organization['name'], 'lanes': organization['lanes'], 'gates': organization['gates'],
                         'stages': organization['stages'], 'roles': sorted(organization['roles'])}
    save(p, s, 'exploring')
    return result

def select(root, args):
    p, s = load(root, args.id)
    selected = list(dict.fromkeys(args.extension))
    result = extension_data(root, selected)
    s['extensions'] = selected
    for key in ('approval', 'check', 'documentation'):
        s.pop(key, None)
    save(p, s, 'exploring')
    return {'phase': 'exploring', 'extensions': result}

def validate(root, args):
    p, s = load(root, args.id)
    ids = criteria(p)
    decisions = org_decisions(root, p, s)
    value = contract(root, p, s)
    if s.get('approval', {}).get('contract_digest') != value:
        for key in ('approval', 'check', 'documentation'):
            s.pop(key, None)
        save(p, s, 'draft')
    result = {'criteria': ids, 'contract_digest': value, 'phase': s['phase'],
              'semantic_review': 'User and agent must review meaning, scope and unresolved decisions.'}
    if decisions is not None:
        result['org'] = decisions
    return result

def approve(root, args):
    require(bool(args.by.strip()), 'Approval attribution is required.')
    require(args.ack_user_approval, 'Record approval only after explicit user agreement to this contract.')
    p, s = load(root, args.id)
    criteria(p)
    org_decisions(root, p, s)
    s['approval'] = {'contract_digest': contract(root, p, s), 'by': args.by, 'recorded_at': now()}
    for key in ('check', 'documentation'):
        s.pop(key, None)
    save(p, s, 'approved')
    return {'phase': 'approved', 'approval': s['approval']}

def start(root, args):
    p, s = load(root, args.id)
    require(s['phase'] in ('approved', 'applying', 'checked', 'documented'), 'Approval is required before apply.')
    approved(root, p, s)
    if 'baseline' not in s:
        s['baseline'] = snapshot(root)
        s['preexisting_dirty'] = dirty(root)
        s['base_head'] = head(root)
    s.pop('check', None)
    s.pop('documentation', None)
    save(p, s, 'applying')
    return {'phase': 'applying', 'extensions': extension_data(root, s['extensions'])}

def check(root, args):
    p, s = load(root, args.id)
    require(s['phase'] in ('applying', 'checked', 'documented'), 'Start apply first.')
    approved(root, p, s)
    quiescent(root, p, s, ('apply', 'check'))
    ids = criteria(p)
    report = json.load(sys.stdin) if args.results == '-' else read_json(Path(args.results))
    subject = snapshot(root)
    require(report.get('subject_digest') == digest(subject), 'Evidence refers to a different working tree.')
    entries = report.get('criteria')
    require(isinstance(entries, list), 'Expected criteria array.')
    require(all(isinstance(x, dict) for x in entries), 'Invalid criterion record.')
    require(len(entries) == len(ids) and {x.get('id') for x in entries} == set(ids), 'Report must cover every criterion exactly once.')
    allowed = {'passed', 'failed', 'unverified', 'not-applicable', 'pending-docs'}
    for item in entries:
        require(item.get('status') in allowed and isinstance(item.get('evidence'), str)
                and bool(item['evidence'].strip()), 'Every result needs a status and inspectable evidence or gap explanation.')
    gates = check_gates(root, s, report)
    scores = check_scores(root, s, report)
    pending = sorted(x['id'] for x in entries if x['status'] == 'pending-docs')
    if pending:
        docs_only = docs_only_criteria(root, p, s)
        refused = [x for x in pending if x not in docs_only]
        require(not refused, 'pending-docs is allowed only for criteria covered exclusively by docs-phase tasks of a v2 execution plan: '
                + ', '.join(refused))
    s['check'] = {'subject': subject, 'report': report, 'at': now()}
    if scores:
        s['check']['scores'] = scores
    s.pop('documentation', None)
    gates_ok = all(x['status'] in ('passed', 'not-applicable') for x in gates)
    passed = all(x['status'] == 'passed' for x in entries) and gates_ok
    ready = all(x['status'] in ('passed', 'pending-docs') for x in entries) and gates_ok
    write(p / 'evidence.md', '# Evidence\n\nSubject: `' + digest(subject) + '`\n\n' +
          '\n'.join(f"- {x['id']}: {x['status']} — {x['evidence']}" for x in entries) + '\n' +
          ('\n## Gates\n\n' + '\n'.join(f"- {x['id']}: {x['status']} ({x.get('by', 'agent')}) — {x['evidence']}"
                                        for x in gates) + '\n' if gates else '') +
          ('\n## Scores\n\n' + '\n'.join(f"- {x['scorer']}: {x['label']} ({x['score']:.2f})" + (f" — {x['comment']}" if x['comment'] else '')
                                         for x in scores) + '\n' if scores else ''))
    save(p, s, 'checked' if ready else 'applying')
    result = {'phase': s['phase'], 'all_passed': passed, 'pending_docs': pending,
              'note': 'Report consistency verified; evidence truth requires actual observations.'}
    if gates:
        org_gates = load_org(root)['gates'] if s.get('org') else {}
        result['gates'] = [{'id': x['id'], 'status': x['status'],
                            **({'on_fail': org_gates[x['id']]['on_fail']} if x['status'] == 'failed' and x['id'] in org_gates else {})}
                           for x in gates]
        if any(x['status'] == 'failed' and org_gates.get(x['id'], {}).get('on_fail') == 'validate' for x in gates):
            result['next_phase'] = 'validate'
    if scores:
        result['scores'] = scores
    if pending:
        result['next'] = ('Dispatch the docs-phase tasks, then re-run check with these criteria passed before docs or archive.')
    return result

def docs_only_criteria(root, p, s):
    """Criteria whose every covering plan task is a docs-phase task; empty for schema v1."""
    if s['schema_version'] != 2:
        return set()
    phases = {}
    for task in validate_task_plan(root, p, s)['tasks']:
        for criterion in task['criteria']:
            phases.setdefault(criterion, set()).add(task['phase'])
    return {c for c, found in phases.items() if found == {'docs'}}

def require_no_pending_docs(s, action):
    pending = sorted(x['id'] for x in s.get('check', {}).get('report', {}).get('criteria', [])
                     if isinstance(x, dict) and x.get('status') == 'pending-docs')
    require(not pending, f'Criteria still pending-docs: {", ".join(pending)}. Complete the docs-phase tasks, then re-run '
            f'check with these criteria recorded passed and their evidence before {action}.')

def docs(root, args):
    p, s = load(root, args.id)
    require(s['phase'] == 'checked', 'A successful check is required before documenting completion.')
    approved(root, p, s)
    require_no_pending_docs(s, 'docs')
    quiescent(root, p, s, PLAN_PHASES)
    require(bool(args.summary.strip()), 'Documentation evidence summary is required.')
    current = snapshot(root)
    differences = changed(s['check']['subject'], current)
    declared = set(args.paths)
    require(all(not Path(x).is_absolute() and '..' not in Path(x).parts and Path(x).suffix.lower() in ('.md', '.rst', '.txt') for x in declared),
            'Documentation paths must be relative Markdown, reStructuredText or text files.')
    require(differences <= declared, 'Non-documentation or undeclared changes after check; run check again.')
    s['documentation'] = {'subject': current, 'paths': sorted(declared), 'summary': args.summary, 'at': now()}
    save(p, s, 'documented')
    return {'phase': 'documented', 'documentation': s['documentation']}

def archive(root, args):
    p, s = load(root, args.id)
    require(s['phase'] == 'documented', 'Check and documentation must complete before archive.')
    approved(root, p, s)
    require_no_pending_docs(s, 'archive')
    registry = quiescent(root, p, s, PLAN_PHASES)
    current = snapshot(root)
    require(current == s['documentation']['subject'], 'Working tree changed after verification/documentation.')
    require(head(root) == s['base_head'], 'HEAD changed during this change. Reconcile the baseline explicitly before archive.')
    require(not git(root, 'diff', '--cached', '--name-only').stdout.strip(), 'Git index contains staged work; preserve it and archive later.')
    source_paths = changed(s['baseline'], current)
    requested = set(args.paths)
    require(requested == source_paths, 'Commit paths must exactly match changes since apply: ' + ', '.join(sorted(source_paths)))
    require(not source_paths.intersection(s['preexisting_dirty']), 'A selected file already contained work before apply; separate it before automatic archive.')
    require(all(not Path(x).is_absolute() and '..' not in Path(x).parts for x in requested), 'Unsafe commit path.')
    target = safe(root, f".workflow/specs/{slug(s['target'])}.md")
    before = target.read_bytes() if target.exists() else None
    require((hashlib.sha256(before).hexdigest() if before is not None else None) == s['target_before'],
            'Current accepted spec changed concurrently; reconcile before archive.')
    dest = safe(root, f'.workflow/archive/{args.id}')
    require(not dest.exists(), 'Archive already exists.')
    commit_paths = sorted(requested | {str(p.relative_to(root)), str(dest.relative_to(root)), str(target.relative_to(root))})
    # Change metadata can be new or tracked; do not stage unrelated .workflow content.
    tracked_change = bool(git(root, 'ls-files', '--', str(p.relative_to(root))).stdout.strip())
    state_before = (p / 'state.json').read_bytes()
    summary_path = safe(p, 'execution-summary.json')
    summary = execution_summary(root, p, s, registry, current) if s['schema_version'] == 2 else None
    summary_before = summary_path.read_bytes().decode('utf-8') if summary is not None and summary_path.exists() else None
    try:
        save(p, s, 'archived')
        if summary is not None:
            write_json(summary_path, summary)
        write(target, (p / 'spec.md').read_text())
        p.rename(dest)
        add_paths = [x for x in commit_paths if x != str(p.relative_to(root)) or tracked_change]
        git(root, 'add', '-A', '--', *add_paths)
        staged = set(os.fsdecode(x) for x in git(root, 'diff', '--cached', '--no-renames', '--name-only', '-z').stdout.split(b'\0') if x)
        require(all(x in requested or x == str(target.relative_to(root)) or x.startswith(str(p.relative_to(root)) + '/') or x.startswith(str(dest.relative_to(root)) + '/') for x in staged), 'Unexpected staged path.')
        git(root, 'commit', '-m', args.message)
    except Exception:
        # Index was empty before this operation. Only unstage the paths owned by this transaction.
        if head(root) == s['base_head']:
            if s['base_head']:
                git(root, 'reset', '-q', 'HEAD', '--', *commit_paths, check=False)
            else:
                git(root, 'rm', '-r', '--cached', '--ignore-unmatch', '--', *commit_paths, check=False)
            if dest.exists():
                dest.rename(p)
            write(p / 'state.json', state_before.decode())
            if summary is not None:
                if summary_before is None:
                    summary_path.unlink(missing_ok=True)
                else:
                    write(summary_path, summary_before)
            if before is None:
                target.unlink(missing_ok=True)
            else:
                write(target, before.decode())
        raise
    commit = head(root)
    require(snapshot(root) == current, 'Commit hook changed the working tree; archive committed but needs review.')
    committed = set(os.fsdecode(x) for x in git(root, 'diff-tree', '--root', '--no-renames', '--no-commit-id', '--name-only', '-r', '-z', commit).stdout.split(b'\0') if x)
    require(committed == staged, 'Commit hook changed commit scope; inspect the created commit before proceeding.')
    require(not git(root, 'diff', 'HEAD', '--', *sorted(requested)).stdout, 'Committed content differs from verified content.')
    return {'phase': 'archived', 'commit': commit, 'archive': str(dest),
            'note': 'No push or deployment performed. Git history identifies the archive commit.'}

# --- Host-neutral worker runtime: dispatch gates, registry, isolation and integration. ---

def bounded(value, field, limit, required=False):
    require(value is None and not required or isinstance(value, str) and (bool(value.strip()) or not required)
            and len(value) <= limit and '\x00' not in value, f'Invalid {field}: expected at most {limit} characters.')
    return value

def runtime_limits(root, args):
    orchestration = config(root).get('orchestration') or {}
    defaults = orchestration.get('defaults') or {} if isinstance(orchestration, dict) else None
    require(isinstance(defaults, dict), 'Invalid orchestration defaults in .workflow/config.json.')
    result = {}
    for key, fallback in (('max_workers', 2), ('max_shared_writers', 1)):
        value = getattr(args, key, None)
        value = defaults.get(key, fallback) if value is None else value
        require(type(value) is int and 1 <= value <= 8, f'{key} must be between 1 and 8.')
        result[key] = value
    return result

def registry_file(root, change):
    return safe(root, f'.workflow/.runtime/{slug(change)}/state.json')

def read_helpers(path):
    if not path.exists():
        return {'version': 1, 'jobs': []}
    data = read_json(path)
    require(isinstance(data, dict) and data.get('version') == 1 and isinstance(data.get('jobs'), list)
            and all(isinstance(j, dict) for j in data['jobs']), f'Invalid helper registry: {path}')
    return data

def all_jobs(root, exclude=None):
    """(owner, job) for every recorded worker: change registries by change id, helpers as 'helper'."""
    jobs = []
    base = safe(root, '.workflow/.runtime')
    for folder in sorted(base.iterdir()) if base.is_dir() else []:
        if folder.name == exclude or not SLUG.fullmatch(folder.name) or folder.is_symlink() or not folder.is_dir():
            continue
        path = registry_file(root, folder.name)
        if path.exists():
            data = read_json(path)
            require(isinstance(data, dict) and isinstance(data.get('jobs'), list) and all(isinstance(j, dict) for j in data['jobs']),
                    f'Invalid worker registry: {folder.name}')
            jobs += [(folder.name, j) for j in data['jobs']]
    for name in ('helpers.json', 'engine-helpers.json'):
        jobs += [('helper', j) for j in read_helpers(safe(root, '.workflow/.runtime/' + name))['jobs']]
    return jobs

def overlaps(left, right):
    return any(a.casefold() == b.casefold() or a.casefold().startswith(b.casefold() + '/') or b.casefold().startswith(a.casefold() + '/')
               for a in left for b in right)

def owned(path, write_paths):
    return any(path == w or path.startswith(w + '/') for w in write_paths)

def done(job):
    return bool(job) and job['acceptance'] == 'accepted' and (job.get('isolated') is not True or job.get('integrated') is True)

def blocker(task, tasks, latest, phase):
    if not (phase in ('checked', 'documented') if task['phase'] == 'docs' else phase == 'applying'):
        return 'Task is not eligible in the current lifecycle phase.'
    for dependency in task['depends_on']:
        if not done(latest.get(dependency)):
            return f'Dependency {dependency} has not been accepted and integrated.'
    if task['phase'] != 'apply' and not all(done(latest.get(t['id'])) for t in tasks if t['phase'] == 'apply'):
        return 'Accept and integrate all implementation work before verification or documentation.'
    if task['phase'] == 'docs' and not all(done(latest.get(t['id'])) for t in tasks if t['phase'] == 'check'):
        return 'Accept every verification contribution before documentation.'
    return None

def fingerprint(p):
    if p.is_symlink():
        return 'symlink:' + os.readlink(p)
    if not p.exists():
        return None
    if not p.is_file():
        return 'unsupported'
    return hashlib.sha256(p.read_bytes()).hexdigest() + ':' + oct(p.stat().st_mode & 0o111)

def listed(root, paths, tracked=True):
    if not paths:
        return []
    output = git(root, '--literal-pathspecs', 'ls-files', '-z', '--others', '--exclude-standard',
                 *(['--cached'] if tracked else []), '--', *paths).stdout
    names = {os.fsdecode(x) for x in output.split(b'\0') if x}
    return sorted(x for x in names if not x.endswith('/') and not x.startswith('.workflow/.runtime/'))

def worktree_path(root, change, job):
    rel = job.get('worktree')
    if not isinstance(rel, str):
        return None
    require(rel.startswith(f'.workflow/.runtime/{change}/worktrees/') and '..' not in Path(rel).parts, 'Invalid recorded worktree path.')
    return safe(root, rel)

def remove_worktree(root, change, job):
    path = worktree_path(root, change, job)
    if path is None:
        return
    if path.exists():
        if git(root, 'worktree', 'remove', '--force', str(path), check=False).returncode and path.exists():
            shutil.rmtree(path)
        git(root, 'worktree', 'prune', check=False)
    job['worktree_removed'] = True

def create_worktree(root, change, task, attempt):
    """Snapshot the working tree (tracked edits plus untracked owned/read files) into a detached worktree."""
    require(head(root), 'Isolation needs an initial commit.')
    rel = f'.workflow/.runtime/{change}/worktrees/{task["id"]}-{attempt}'
    path = safe(root, rel)
    require(not path.exists(), f'Worktree path already exists: {rel}')
    base_commit = git(root, 'stash', 'create').stdout.decode().strip() or head(root)
    base = {name: fingerprint(root / name) for name in listed(root, task['write_paths'])}
    path.parent.mkdir(parents=True, exist_ok=True)
    git(root, 'worktree', 'add', '--detach', str(path), base_commit)
    job = {'worktree': rel}
    try:
        copied = {}
        for name in listed(root, task['write_paths'] + task.get('read_paths', []) + [f'.workflow/changes/{change}'], tracked=False):
            source = safe(root, name)
            if source.is_file():
                target = safe(path, name)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
                copied[name] = fingerprint(target)
    except Exception:
        remove_worktree(root, change, job)
        raise
    return {'worktree': rel, 'base_commit': base_commit, 'base': base, 'copied': copied}

def refresh_worktree(root, change, task, previous):
    """Bring every path outside write_paths in a reused worktree to the main checkout's current content.

    Tracked content comes from the same snapshot as creation (stash create or HEAD); untracked read/change
    files are copied again. Owned paths and the owned part of `base`/`copied` are left alone, so the worker's
    uncommitted work survives and integrate still compares owned files with the original snapshot.
    """
    wt = worktree_path(root, change, previous)
    old = previous['base_commit']
    new = git(root, 'stash', 'create').stdout.decode().strip() or head(root)
    owned_paths = task['write_paths']

    def names(output):
        return {os.fsdecode(x) for x in output.split(b'\0') if x}

    def eligible(name):
        parts = Path(name).parts
        return bool(parts) and parts[0].casefold() != '.git' and not name.startswith('.workflow/.runtime/') and not owned(name, owned_paths)

    def regular(base, name):
        """True when base/name is a regular file reached without crossing a symlink."""
        try:
            path = safe(base, name)
        except WorkflowError:
            return False
        return path.is_file() and not path.is_symlink()

    def entry(name):
        """The worktree path for name, or None when an ancestor is not a real directory (never followed)."""
        path = wt
        for part in Path(name).parts[:-1]:
            path = path / part
            if path.is_symlink() or not path.is_dir():
                return None
        return path / Path(name).parts[-1]

    def clear(name):
        """Remove a non-owned entry without following it: symlinks and special files are unlinked, directories pruned."""
        path = wt / name
        if path.is_symlink() or not path.is_dir():
            path.unlink()
            return
        require(not any(w.startswith(name + '/') for w in owned_paths),
                f'Cannot refresh {name}: it is a directory that contains owned paths.')
        shutil.rmtree(path)

    def clear_ancestors(name):
        """Make every ancestor of name a real directory, removing non-owned symlinks or files in the way."""
        parts = Path(name).parts
        for index in range(1, len(parts)):
            prefix = '/'.join(parts[:index])
            path = wt / prefix
            if path.is_symlink() or os.path.lexists(path) and not path.is_dir():
                require(not any(w == prefix or w.startswith(prefix + '/') for w in owned_paths),
                        f'Cannot refresh {name}: {prefix} is not a directory and holds owned paths.')
                path.unlink()
                removed.add(prefix)

    copy_set = {n for n in listed(root, owned_paths + task.get('read_paths', []) + [f'.workflow/changes/{change}'], tracked=False)
                if eligible(n) and regular(root, n)}
    copied = dict(previous.get('copied') or {})
    candidates = names(git(root, 'diff', '--no-renames', '--name-only', '-z', old, new).stdout)
    candidates |= names(git(wt, 'diff', '--no-ext-diff', '--no-renames', '--name-only', '-z', old).stdout)
    candidates |= names(git(wt, 'ls-files', '-z', '--others', '--exclude-standard').stdout)
    candidates |= set(copied) | copy_set
    candidates = sorted(n for n in candidates if eligible(n))
    in_new = names(git(root, '--literal-pathspecs', 'ls-tree', '-r', '-z', '--name-only', new, '--', *candidates).stdout) if candidates else set()
    written, removed, checkout, untrack = [], set(), [], []
    for name in candidates:
        target = entry(name)
        before = fingerprint(target) if target is not None else None
        regular_before = target is not None and target.is_file() and not target.is_symlink()
        if name in copy_set or name in in_new:
            if target is None:
                clear_ancestors(name)
                target = wt / name
            if os.path.lexists(target) and not target.is_file() or target.is_symlink():
                clear(name)  # Never write through a symlink or into a special entry.
                removed.add(name)
            if name in copy_set:
                source = safe(root, name)
                if before != fingerprint(source) or not regular_before:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
                    written.append(name)
                copied[name] = fingerprint(target)
            else:
                copied.pop(name, None)
                checkout.append((name, before if regular_before else None))
            continue
        copied.pop(name, None)
        untrack.append(name)
        if target is not None and os.path.lexists(target):
            clear(name)
            removed.add(name)
            parent = target.parent
            while parent != wt and parent.is_dir() and not parent.is_symlink() and not any(parent.iterdir()):
                parent.rmdir(); parent = parent.parent
    for start in range(0, len(checkout), 200):
        chunk = checkout[start:start + 200]
        git(wt, '--literal-pathspecs', 'checkout', '-q', new, '--', *[n for n, _ in chunk])
        written += [n for n, before in chunk if fingerprint(wt / n) != before]
    for start in range(0, len(untrack), 200):
        git(wt, '--literal-pathspecs', 'rm', '-q', '--cached', '--ignore-unmatch', '--', *untrack[start:start + 200])
    deleted = removed - set(written)
    git(wt, 'reset', '-q', '--soft', new)  # HEAD follows the refreshed snapshot; the index and owned files are kept.
    refreshed = {'from_commit': old, 'to_commit': new, 'written': sorted(written), 'deleted': sorted(deleted), 'at': now()}
    return {'worktree': previous['worktree'], 'base_commit': new, 'base': previous.get('base') or {}, 'copied': copied,
            'refreshed': refreshed}

def worktree_exists(root, change, job):
    path = worktree_path(root, change, job)
    return path is not None and path.is_dir() and job.get('worktree_removed') is not True

def text_input(value):
    raw = sys.stdin.buffer.read() if value == '-' else Path(value).read_bytes()
    return raw.decode('utf-8', errors='replace')

def store_result(root, rel, text):
    raw = text.encode('utf-8')
    truncated = len(raw) > RESULT_LIMIT
    body = raw[:RESULT_LIMIT].decode('utf-8', errors='ignore')
    if truncated:
        body += f'\n\n[truncated by Stip: {len(raw) - RESULT_LIMIT} bytes omitted]\n'
    write(safe(root, rel), body)
    return {'result_path': rel, 'result_bytes': len(raw), 'result_truncated': truncated}

def load_v2(root, name):
    p, s = load(root, name)
    require(s['schema_version'] == 2, 'Install and approve an execution plan before delegation.')
    return p, s

def task_job(root, args):
    """Locate the latest attempt of a change task; --attempt must name it."""
    p, s = load_v2(root, args.id)
    data = runtime_state(root, p, s)
    jobs = [j for j in data['jobs'] if j['task_id'] == args.task] if data else []
    require(jobs, f'No worker record for task {args.task}.')
    job = max(jobs, key=lambda j: j['attempt'])
    attempt = getattr(args, 'attempt', None)
    require(attempt is None or job['attempt'] == attempt, f'Attempt {attempt} is not the latest attempt of {args.task}.')
    return p, s, data, job

def helper_job(root, args):
    path = safe(root, '.workflow/.runtime/engine-helpers.json')
    data = read_helpers(path)
    job = next((j for j in data['jobs'] if j.get('helper_id') == args.helper), None)
    require(job is not None, f'Unknown engine-managed helper: {args.helper}')
    return path, data, job

def target(root, args):
    """Return (registry path, registry, job, owner) for --task or --helper."""
    require(bool(args.task) != bool(args.helper), 'Name exactly one of --task or --helper.')
    if args.helper:
        path, data, job = helper_job(root, args)
        return path, data, job, 'helper'
    require(getattr(args, 'attempt', None) is not None or args.runtime_action == 'cancel', '--attempt is required with --task.')
    _, s, data, job = task_job(root, args)
    return registry_file(root, s['id']), data, job, s['id']

def reserve_task(root, args):
    p, s = load_v2(root, args.id)
    approved(root, p, s)
    value = contract(root, p, s)
    tasks = validate_task_plan(root, p, s)['tasks']
    task = next((t for t in tasks if t['id'] == args.task), None)
    require(task is not None, 'Task is not in the approved execution plan.')
    data = runtime_state(root, p, s) or {'version': 1, 'change_id': s['id'], 'contract_digest': value, 'jobs': []}
    require(data.get('contract_digest') == value, 'Registry belongs to another contract; reconcile it first.')
    latest = latest_attempts(data['jobs'])
    reason = blocker(task, tasks, latest, s['phase'])
    require(reason is None, reason)
    previous = latest.get(task['id'])
    require(not previous or previous['status'] not in ACTIVE_JOB_STATUSES, 'This task already has an active or unknown native run.')
    require(not previous or previous['status'] != 'returned' or previous['acceptance'] != 'pending' or args.correction,
            'Review the returned attempt before dispatching another one.')
    require(not previous or previous['acceptance'] != 'accepted' or args.correction,
            'Use --correction to resume an accepted task within its approved contract.')
    require(not args.correction or previous, 'A correction needs a previous attempt of this task.')
    reuse = bool(args.correction and worktree_exists(root, s['id'], previous))
    isolate = args.isolate or reuse
    require(not isolate or task['write_paths'], 'Isolation applies only to tasks with write_paths.')
    limits = runtime_limits(root, args)
    active = [j for _, j in all_jobs(root, exclude=s['id']) if j.get('status') in ACTIVE_JOB_STATUSES]
    active += [j for j in data['jobs'] if j['status'] in ACTIVE_JOB_STATUSES]
    require(len(active) < limits['max_workers'], f'Worker limit reached ({len(active)}/{limits["max_workers"]} active).')
    if task['write_paths']:
        writers = [j for j in active if j.get('write_paths')]
        require(isolate or not any(j.get('isolated') is not True for j in writers),
                'Another worker owns the shared checkout writer slot; wait for it or use --isolate.')
        require(len(writers) < limits['max_shared_writers'],
                f'Writer limit reached ({len(writers)}/{limits["max_shared_writers"]} active writers).')
    if args.correction:
        affected, grew = {task['id']}, True
        while grew:
            grew = False
            for t in tasks:
                if t['id'] not in affected and set(t['depends_on']) & affected:
                    affected.add(t['id']); grew = True
        require(not any(j['task_id'] in affected and j['status'] in ACTIVE_JOB_STATUSES for j in data['jobs']), 'A dependent task is still active.')
        for j in data['jobs']:
            if j['task_id'] in affected:
                j['acceptance'] = 'rejected'
    profile = None
    if args.profile_json is not None:
        profile = json.loads(bounded(args.profile_json, 'profile JSON', 8192, True))
        require(isinstance(profile, dict), 'Profile must be a JSON object.')
    attempt = previous['attempt'] + 1 if previous else 1
    created = None
    if previous and not reuse:
        remove_worktree(root, s['id'], previous)  # A fresh attempt never inherits a rejected or failed checkout.
    if reuse:
        isolation = refresh_worktree(root, s['id'], task, previous)
    elif isolate:
        isolation = created = create_worktree(root, s['id'], task, attempt)
    stamp = now()
    job = {'run_id': str(uuid.uuid4()), 'task_id': task['id'], 'attempt': attempt, 'role': task['role'], 'phase': task['phase'],
           'objective': task['objective'], 'write_paths': task['write_paths'], 'read_paths': task['read_paths'],
           'criteria': task['criteria'], 'depends_on': task['depends_on'], 'status': 'starting', 'acceptance': 'pending', 'launch_confirmed': False,
           'session_id': previous.get('session_id') if args.correction else None, 'parent_id': args.parent,
           'host': args.host, 'profile': profile, 'isolated': isolate, 'created_at': stamp, 'updated_at': stamp}
    if isolate:
        job.update(isolation, integrated=False)
    data['jobs'].append(job)
    try:
        write_json(registry_file(root, s['id']), data)
    except Exception:
        if created:
            remove_worktree(root, s['id'], created)
        raise
    return {'change_id': s['id'], 'job': job, 'cwd': str(root / job['worktree']) if isolate else str(root)}

def reserve_helper(root, args):
    require(not (args.correction or args.isolate), 'Helpers are read-only single attempts.')
    role = slug(args.helper)
    require(role not in ('coordinator', 'discovery'), 'Discovery stays with the main coordinator.')
    change = None if args.id == '-' else slug(args.id)
    require(change is None or safe(root, f'.workflow/changes/{change}/state.json').exists(),
            'Research context must name an existing active change.')
    bounded(args.question, 'question', 8000)
    limits = runtime_limits(root, args)
    active = [j for _, j in all_jobs(root) if j.get('status') in ACTIVE_JOB_STATUSES]
    require(len(active) < limits['max_workers'], f'Worker limit reached ({len(active)}/{limits["max_workers"]} active).')
    profile = json.loads(bounded(args.profile_json, 'profile JSON', 8192, True)) if args.profile_json is not None else None
    require(profile is None or isinstance(profile, dict), 'Profile must be a JSON object.')
    identifier, stamp = f'helper-{uuid.uuid4()}', now()
    job = {'kind': 'helper', 'helper_id': identifier, 'run_id': identifier, 'task_id': identifier, 'change_id': change,
           'role': role, 'phase': args.phase, 'objective': (args.question or '').strip(), 'write_paths': [], 'read_paths': [],
           'criteria': [], 'parent_id': args.parent, 'session_id': None, 'attempt': 1, 'launch_confirmed': False,
           'status': 'starting', 'host': args.host, 'profile': profile, 'created_at': stamp, 'updated_at': stamp}
    path = safe(root, '.workflow/.runtime/engine-helpers.json')
    data = read_helpers(path)
    data['jobs'].append(job)
    write_json(path, data)
    return {'change_id': change, 'job': job, 'cwd': str(root)}

def runtime_confirm(root, args):
    session = bounded(args.session, 'session id', 512, True).strip()
    bounded(args.model, 'model', 512)
    path, data, job, owner = target(root, args)
    require(job['status'] in ('starting', 'unknown') and job.get('cancellation') is None,
            'Only a starting or unresolved launch can be confirmed.')
    for other_owner, other in all_jobs(root):
        require(other.get('session_id') != session or (other_owner, other.get('task_id')) == (owner, job['task_id']),
                'Native session already owns an unrelated task.')
    job.update(session_id=session, launch_confirmed=True, status='running', confirmed_at=now(), updated_at=now())
    if args.model:
        job['actual_model'] = args.model
    job.pop('error', None)
    write_json(path, data)
    return {'change_id': None if owner == 'helper' else owner, 'job': job}

def runtime_settle(root, args):
    bounded(args.last_tool, 'last tool', 256)
    bounded(args.error, 'error', 2000)
    path, data, job, owner = target(root, args)
    status = args.status
    require(job['status'] not in TERMINAL_JOB_STATUSES or (status == job['status'] and job.get('acceptance', 'pending') == 'pending'),
            'A finished attempt cannot change state; reserve a new attempt instead.')
    require(status not in ('running', 'waiting', 'returned') or job.get('session_id'),
            'Confirm the native session before recording its activity.')
    stamp = now()
    job.update(status=status, updated_at=stamp, last_activity_at=stamp)
    if status in TERMINAL_JOB_STATUSES:
        job['finished_at'] = job.get('finished_at') or stamp
    if status == 'cancelled':
        job['stop_confirmed'] = True
    if args.last_tool is not None:
        job['last_tool'] = args.last_tool
    if args.error is not None:
        job['error'] = args.error
    if args.result_file is not None:
        rel = (f'.workflow/.runtime/helper-results/{job["helper_id"]}.md' if owner == 'helper'
               else f'.workflow/.runtime/{owner}/results/{job["task_id"]}-{job["attempt"]}.md')
        job.update(store_result(root, rel, text_input(args.result_file)))
    write_json(path, data)
    return {'change_id': None if owner == 'helper' else owner, 'job': job}

def runtime_review(root, args):
    require(len(args.reason.strip()) >= 8, 'Record the integration/verification reason (at least 8 characters).')
    require(not args.discard or args.decision == 'rejected', '--discard applies only to a rejection.')
    p, s, data, job = task_job(root, args)
    approved(root, p, s)
    require(data['contract_digest'] == contract(root, p, s), 'Registry contract mismatch; reconcile it first.')
    require(job['status'] == 'returned' and job.get('session_id'), 'Only a returned native contribution can be reviewed.')
    require(job['acceptance'] == 'pending', 'This attempt was already reviewed; reserve a correction to change it.')
    job['acceptance'] = args.decision
    job['review'] = {'decision': args.decision, 'reason': args.reason.strip(), 'at': now()}
    job['updated_at'] = now()
    if args.discard:
        remove_worktree(root, s['id'], job)
    write_json(registry_file(root, s['id']), data)
    return {'change_id': s['id'], 'job': job}

def runtime_cancel(root, args):
    bounded(args.reason, 'cancellation reason', 2000)
    path, data, job, owner = target(root, args)
    require(job['status'] in ACTIVE_JOB_STATUSES, 'No active attempt to cancel.')
    stamp = now()
    job.update(status='cancelled', acceptance='pending', stop_confirmed=False, finished_at=job.get('finished_at') or stamp,
               cancellation={'reason': (args.reason or '').strip() or None, 'at': stamp}, updated_at=stamp)
    if owner != 'helper':
        remove_worktree(root, owner, job)
    write_json(path, data)
    return {'change_id': None if owner == 'helper' else owner, 'job': job,
            'note': 'Recorded only; the host must stop the native session and deny its further tool calls.'}

def worktree_changes(root, change, job):
    """Paths the worker changed in its worktree relative to the snapshot, with conflicts for anything unsafe."""
    wt = worktree_path(root, change, job)
    require(wt is not None and wt.is_dir() and job.get('worktree_removed') is not True, 'The isolated worktree no longer exists.')
    names = {os.fsdecode(x) for x in git(wt, 'diff', '--no-ext-diff', '--no-renames', '--name-only', '-z', job['base_commit']).stdout.split(b'\0') if x}
    untracked = {os.fsdecode(x) for x in git(wt, 'ls-files', '-z', '--others', '--exclude-standard').stdout.split(b'\0') if x}
    copied = job.get('copied') or {}
    untracked |= set(copied)
    names |= untracked
    changes, conflicts, skipped = [], [], []
    for name in sorted(names):
        parts = Path(name).parts
        if name in untracked and name not in copied and (
                '.pytest_cache' in parts[:-1] or '__pycache__' in parts[:-1] and name.endswith('.pyc')):
            skipped.append({'path': name, 'reason': 'build artefact'}); continue
        try:
            source = safe(wt, name)
            current = fingerprint(source)
        except WorkflowError as exc:
            conflicts.append({'path': name, 'reason': str(exc)}); continue
        if name in copied and current == copied[name]:
            continue
        if Path(name).parts[0].casefold() in ('.git', '.workflow') or not owned(name, job['write_paths']):
            conflicts.append({'path': name, 'reason': 'Changed outside the task write_paths.', **({'untracked': True} if name in untracked else {})})
        elif current is not None and (current == 'unsupported' or current.startswith('symlink:')):
            conflicts.append({'path': name, 'reason': 'Only regular files and deletions can be integrated.'})
        else:
            changes.append((name, 'delete' if current is None else 'write'))
    # Ignored output (caches, builds) is never integrated, but the host is told what stayed behind.
    ignored = git(wt, '--literal-pathspecs', 'ls-files', '-z', '--others', '--ignored', '--exclude-standard', '--', *job['write_paths']).stdout
    skipped += [{'path': name, 'reason': 'gitignored'} for name in sorted({os.fsdecode(x) for x in ignored.split(b'\0') if x})]
    return wt, changes, conflicts, skipped

def apply_changes(root, wt, changes, finish):
    """Stage every write next to its target, swap all in, run finish(); restore everything on any failure."""
    staged, journal, created = {}, [], []
    try:
        for name, action in changes:
            path = root / name
            missing, parent = [], path.parent
            while not parent.exists():
                missing.append(parent); parent = parent.parent
            for folder in reversed(missing):
                folder.mkdir(); created.append(folder)
            if action == 'write':
                fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.workflow-integrate-'); os.close(fd)
                staged[name] = tmp
                shutil.copy2(wt / name, tmp)
        for name, action in changes:
            path = root / name
            entry = {'path': path, 'backup': None, 'moved': False}
            journal.append(entry)
            if path.exists():
                fd, entry['backup'] = tempfile.mkstemp(dir=path.parent, prefix='.workflow-backup-'); os.close(fd)
                os.replace(path, entry['backup'])
            entry['moved'] = True
            if action == 'write':
                os.replace(staged[name], path)
                del staged[name]
        finish()
    except BaseException:
        for entry in reversed(journal):
            if entry['moved']:
                if os.path.lexists(entry['path']):
                    entry['path'].unlink()
                if entry['backup']:
                    os.replace(entry['backup'], entry['path'])
            elif entry['backup']:
                os.unlink(entry['backup'])
        for tmp in staged.values():
            if os.path.exists(tmp):
                os.unlink(tmp)
        for folder in reversed(created):
            with contextlib.suppress(OSError):
                folder.rmdir()
        raise
    for entry in journal:
        if entry['backup']:
            os.unlink(entry['backup'])

def runtime_integrate(root, args):
    p, s, data, job = task_job(root, args)
    approved(root, p, s)
    require(data['contract_digest'] == contract(root, p, s), 'Registry contract mismatch; reconcile it first.')
    require(job.get('isolated') is True, 'Only an isolated attempt needs integration; shared-checkout work is already in place.')
    require(job['acceptance'] == 'accepted' and job['status'] == 'returned', 'Accept the returned contribution before integrating it.')
    require(job.get('integrated') is not True, 'This attempt is already integrated.')
    wt, changes, conflicts, skipped = worktree_changes(root, s['id'], job)
    base = job.get('base') or {}
    for name in sorted(set(listed(root, job['write_paths'])) | set(base)):
        try:
            current = fingerprint(safe(root, name))
        except WorkflowError as exc:
            conflicts.append({'path': name, 'reason': str(exc)}); continue
        if current != base.get(name):
            conflicts.append({'path': name, 'reason': 'Changed in the main checkout since the snapshot.'})
    for name, _ in changes:
        try:
            path = safe(root, name)
            require(not path.exists() or path.is_file() and not path.is_symlink(), f'Main checkout entry is not a regular file: {name}')
        except WorkflowError as exc:
            conflicts.append({'path': name, 'reason': str(exc)})
    for owner, other in all_jobs(root):
        if (owner, other.get('task_id')) != (s['id'], job['task_id']) and other.get('status') in ACTIVE_JOB_STATUSES \
                and other.get('isolated') is not True and other.get('write_paths') and overlaps(other['write_paths'], job['write_paths']):
            conflicts.append({'path': ', '.join(other['write_paths']), 'reason': f'Active shared-checkout writer {owner}/{other.get("task_id")} owns overlapping paths.'})
    if conflicts:
        raise Conflict(f'Integration of {job["task_id"]} refused; nothing was written.', conflicts)
    written = [n for n, a in changes if a == 'write']
    deleted = [n for n, a in changes if a == 'delete']
    job.update(integrated=True, integrated_at=now(), updated_at=now(), integration={'written': written, 'deleted': deleted, 'skipped': skipped})
    apply_changes(root, wt, changes, lambda: write_json(registry_file(root, s['id']), data))
    remove_worktree(root, s['id'], job)
    write_json(registry_file(root, s['id']), data)
    return {'change_id': s['id'], 'task_id': job['task_id'], 'written': written, 'deleted': deleted, 'skipped': skipped, 'job': job}

def runtime_show(root, args):
    p, s = load_v2(root, args.id)
    value = contract(root, p, s)
    tasks = validate_task_plan(root, p, s)['tasks']
    orphans = []
    data = runtime_state(root, p, s, orphans=orphans)
    latest = {k: j for k, j in (latest_attempts(data['jobs']) if data else {}).items() if k not in orphans}
    ready = [t['id'] for t in tasks if blocker(t, tasks, latest, s['phase']) is None and (
        t['id'] not in latest or latest[t['id']]['status'] in ('failed', 'cancelled') or latest[t['id']]['acceptance'] == 'rejected')]
    active = [(o, j) for o, j in all_jobs(root) if j.get('status') in ACTIVE_JOB_STATUSES]
    result = {'change_id': s['id'], 'phase': s['phase'], 'contract_digest': value,
              'approval_current': s.get('approval', {}).get('contract_digest') == value,
              'registry': data, 'registry_current': data is None or data.get('contract_digest') == value and not orphans,
              'orphan_tasks': sorted(set(orphans)),
              'latest': latest, 'ready': ready,
              'awaiting_review': [k for k, j in latest.items() if j['status'] == 'returned' and j['acceptance'] == 'pending'],
              'awaiting_integration': [k for k, j in latest.items() if j['acceptance'] == 'accepted' and not done(j)],
              'active': {'change': sum(o == s['id'] for o, _ in active), 'helpers': sum(o == 'helper' for o, _ in active),
                         'total': len(active), 'writers': sum(bool(j.get('write_paths')) for _, j in active)},
              'limits': runtime_limits(root, args)}
    if args.task:
        jobs = [j for j in (data or {'jobs': []})['jobs'] if j['task_id'] == args.task and (args.attempt is None or j['attempt'] == args.attempt)]
        require(jobs, f'No worker record for task {args.task}.')
        job = max(jobs, key=lambda j: j['attempt'])
        result['job'] = job
        path = safe(root, job['result_path']) if isinstance(job.get('result_path'), str) and job['result_path'].startswith(f'.workflow/.runtime/{s["id"]}/results/') else None
        result['result'] = path.read_text(errors='replace') if path and path.is_file() else None
    return result

def runtime_revoke(root, args):
    reason = bounded(args.reason, 'revocation reason', 2000, True).strip()
    p, s = load(root, args.id)
    require(isinstance(s.get('approval'), dict), 'This change has no approval to revoke.')
    require(s['phase'] == 'approved' or s['phase'] in ('applying', 'checked', 'documented') and args.force_phase,
            f'Approval can be revoked from phase approved; phase {s["phase"]} needs --force-phase.')
    revoked = {'reason': reason, 'at': now(), 'digest': s['approval'].get('contract_digest'), 'phase': s['phase']}
    for key in ('approval', 'check', 'documentation'):
        s.pop(key, None)  # Same reset as validate for a stale approval; the source baseline is kept.
    s['approval_revoked'] = revoked
    save(p, s, 'draft')
    return {'change': s['id'], 'phase': 'draft', 'approval_revoked': revoked}

TASK_DEFINITION = ('role', 'phase', 'objective', 'criteria', 'depends_on', 'write_paths', 'read_paths')

def definition_changed(task, job):
    """A task changed when a recorded field differs; core fields must be recorded, older records may lack depends_on/read_paths."""
    for key in TASK_DEFINITION:
        if key not in job:
            if key in ('depends_on', 'read_paths'):
                continue
            return True
        value = job[key]
        if isinstance(task[key], list):
            if not isinstance(value, list) or sorted(map(str, value)) != task[key]:
                return True
        elif value != task[key]:
            return True
    return False

def runtime_rebase(root, args):
    """Carry a registry over to a re-approved contract: retire removed tasks, reopen changed ones and their dependants."""
    reason = bounded(args.reason, 'rebase reason', 2000)
    p, s = load_v2(root, args.id)
    approved(root, p, s)
    value = contract(root, p, s)
    orphans = []
    data = runtime_state(root, p, s, orphans=orphans)
    require(data is not None, 'No worker registry to rebase.')
    tasks = validate_task_plan(root, p, s)['tasks']
    latest = latest_attempts([j for j in data['jobs'] if j['task_id'] not in orphans])
    if data.get('contract_digest') == value and not orphans:
        return {'change_id': s['id'], 'contract_digest': value, 'changed': False, 'registry_current': True,
                'kept': sorted(latest), 'reopened': [], 'retired': [], 'retired_integrated_paths': {}}
    require(not any(j['status'] in ACTIVE_JOB_STATUSES for j in data['jobs']),
            'Workers are active or their outcome is unknown; reconcile them before rebasing the registry.')
    stamp = now()
    retired = sorted(set(orphans))
    integrated_paths = {}  # What each retired task already wrote or deleted in the main checkout stays there.
    for job in data['jobs']:
        if job['task_id'] in retired:
            paths = integrated_paths.setdefault(job['task_id'], set())
            integration = job.get('integration') if job.get('integrated') is True else None
            if isinstance(integration, dict):
                paths.update(x for key in ('written', 'deleted') for x in integration.get(key) or [] if isinstance(x, str))
    integrated_paths = {k: sorted(v) for k, v in integrated_paths.items()}
    for job in [j for j in data['jobs'] if j['task_id'] in retired]:
        remove_worktree(root, s['id'], job)
        data.setdefault('retired_jobs', []).append(dict(job, retired_reason='task removed from the revised contract', retired_at=stamp,
                                                        retired_integrated_paths=integrated_paths[job['task_id']]))
    data['jobs'] = [j for j in data['jobs'] if j['task_id'] not in retired]
    reopened = {t['id']: 'task changed in revised contract' for t in tasks if t['id'] in latest and definition_changed(t, latest[t['id']])}
    grew = True
    while grew:
        grew = False
        for t in tasks:
            if t['id'] in latest and t['id'] not in reopened and set(t['depends_on']) & set(reopened):
                reopened[t['id']] = 'dependency changed'; grew = True
    for identifier, why in reopened.items():
        job = latest[identifier]
        if job.get('review'):
            job['superseded_review'] = job['review']
        job.update(acceptance='rejected', review={'decision': 'rejected', 'reason': why, 'at': stamp}, updated_at=stamp)
    kept = sorted(set(latest) - set(reopened))
    entry = {'from': data.get('contract_digest'), 'to': value, 'at': stamp, 'reason': (reason or '').strip() or None,
             'kept': kept, 'reopened': sorted(reopened), 'retired': retired, 'retired_integrated_paths': integrated_paths}
    data['contract_digest'] = value
    data.setdefault('rebases', []).append(entry)
    write_json(registry_file(root, s['id']), data)
    return {'change_id': s['id'], 'contract_digest': value, 'changed': True, 'registry_current': True, 'rebase': entry,
            'kept': kept, 'reopened': sorted(reopened), 'retired': retired, 'retired_integrated_paths': integrated_paths}

def runtime(root, args):
    action = args.runtime_action
    if action == 'reserve':
        require(bool(args.task) != bool(args.helper), 'Name exactly one of --task or --helper.')
        require(args.host is None or bool(re.fullmatch(r'[a-z0-9][a-z0-9._-]{0,63}', args.host)), 'Invalid host name.')
        bounded(args.parent, 'parent session id', 512)
        return reserve_helper(root, args) if args.helper else reserve_task(root, args)
    return {'show': runtime_show, 'confirm': runtime_confirm, 'settle': runtime_settle, 'review': runtime_review,
            'cancel': runtime_cancel, 'integrate': runtime_integrate, 'revoke-approval': runtime_revoke, 'rebase': runtime_rebase}[action](root, args)

@contextlib.contextmanager
def lock(root):
    folder = safe(root, '.workflow')
    folder.mkdir(exist_ok=True)
    for base, dirs, files in os.walk(folder):
        for name in dirs + files:
            require(not os.path.islink(os.path.join(base, name)), f'Symlink inside managed workflow: {os.path.join(base, name)}')
        parts = Path(base).relative_to(folder).parts
        if len(parts) == 2 and parts[0] == '.runtime':
            dirs[:] = [d for d in dirs if d != 'worktrees']  # Isolated checkouts are Git-managed copies of the project.
    p = safe(root, '.workflow/.lock')
    try:
        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise WorkflowError('Workflow is locked. If a prior process crashed, confirm it stopped before removing .workflow/.lock.') from exc
    try:
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        yield
    finally:
        p.unlink(missing_ok=True)

def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', default='.', help='Target project root')
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('bootstrap')
    e = sub.add_parser('explore'); e.add_argument('id'); e.add_argument('--title'); e.add_argument('--target'); e.add_argument('--extension', action='append', default=[])
    for name in ('validate', 'start'):
        sub.add_parser(name).add_argument('id')
    st = sub.add_parser('status'); st.add_argument('id'); st.add_argument('--compact', action='store_true')
    pl = sub.add_parser('plan'); pl.add_argument('id'); pl.add_argument('--file', help='Execution plan JSON file, or - for stdin; omit to read the current plan')
    pl.add_argument('--migrate', action='store_true', help='Explicitly migrate an approved v1 change, invalidating approval')
    e = sub.add_parser('select'); e.add_argument('id'); e.add_argument('--extension', action='append', default=[])
    a = sub.add_parser('approve'); a.add_argument('id'); a.add_argument('--by', required=True); a.add_argument('--ack-user-approval', action='store_true')
    c = sub.add_parser('check'); c.add_argument('id'); c.add_argument('--results', required=True)
    d = sub.add_parser('docs'); d.add_argument('id'); d.add_argument('--summary', required=True); d.add_argument('--paths', nargs='*', default=[])
    a = sub.add_parser('archive'); a.add_argument('id'); a.add_argument('--message', required=True); a.add_argument('--paths', nargs='*', default=[])
    sub.add_parser('snapshot')
    ex = sub.add_parser('extensions')
    ex.add_argument('--compact', action='store_true', help='Return only {id: description} without paths or digests')
    o = sub.add_parser('org', help='Engineering organization in .workflow/org/: check, sync native agents, init the default org',
                       description='Read, validate and apply .workflow/org/. JSON on stdout; {"error"} on stderr with exit 1 on refusal.')
    org_actions = o.add_subparsers(dest='org_action', required=True)
    org_actions.add_parser('check', help='Validate the org files and print the parsed org')
    org_actions.add_parser('init', help='Write the default org into a project that has none')
    y = org_actions.add_parser('sync', help='Compile the org roles into one client\'s native agents')
    y.add_argument('--host', choices=ORG_HOSTS, required=True)
    y.add_argument('--capabilities', help='Verified, host-scoped model/option snapshot JSON, needed for explicit models or efforts')
    y.add_argument('--coordinator-model', help='Known active model when a role sets an effort on an inherited model')
    y.add_argument('--dry-run', action='store_true', help='Report what would change and write nothing')
    org_actions.add_parser('retro', help='Summarize recurring failed gates and scorer signals across .workflow/archive/')
    exp = org_actions.add_parser('export', help='Export .workflow/org/ to Open Factory Spec (OFS v0.1)')
    exp.add_argument('--format', choices=('ofs',), default='ofs')
    exp.add_argument('--out', help='Output directory; omit to print generated files as JSON')
    eb = sub.add_parser('export-bench', help='Export an archived change into a reproducible benchmark task (Stip JSON or OFS YAML)')
    eb.add_argument('id', help='Archived change id under .workflow/archive/')
    eb.add_argument('--format', choices=('stip', 'ofs'), default='stip')
    eb.add_argument('--out', help='Write task file to this path instead of stdout JSON')
    br = sub.add_parser('brief', help='Compile a minimal, prompt-cache-ordered context brief for one phase or v2 task')
    br.add_argument('id', help='Active change id')
    br.add_argument('--phase', choices=('explore', 'validate', 'apply', 'check', 'docs'), default='apply')
    br.add_argument('--task', help='Optional v2 execution-plan task id (scopes criteria, paths and routed docs)')
    sub.add_parser('doctor', help='Fast offline health and token-budget audit of this Stip repository')
    r = sub.add_parser('runtime', help='Host-neutral worker dispatch gates and registry',
                       description='Worker registry at .workflow/.runtime/<id>/state.json. JSON on stdout; {"error"} on stderr with exit 1 on refusal. '
                                   'Mutations take .workflow/.lock and replace files atomically.')
    actions = r.add_subparsers(dest='runtime_action', required=True)
    def action(name, text):
        return actions.add_parser(name, help=text, description=text)
    def who(x, task_required=False, helper=True):
        x.add_argument('id', help='Change id, or - for a helper without change context')
        x.add_argument('--task', required=task_required, help='Approved plan task id')
        if helper:
            x.add_argument('--helper', help='Helper role (reserve) or helper id (confirm, settle, cancel)')
    x = action('show', 'Registry, latest attempt per task, ready tasks and active counts; --task adds the job and its captured result.')
    x.add_argument('id'); x.add_argument('--task'); x.add_argument('--attempt', type=int)
    x = action('reserve', 'Apply every dispatch gate and record a starting job before launch (or a read-only helper with --helper ROLE).')
    who(x)
    x.add_argument('--correction', action='store_true', help='New attempt of an accepted/rejected task; rejects it and its dependants, reuses session and worktree')
    x.add_argument('--isolate', action='store_true', help='Run a writing task in its own git worktree snapshot of the working tree')
    x.add_argument('--max-workers', type=int, help='Override orchestration.defaults.max_workers (1-8, default 2)')
    x.add_argument('--max-shared-writers', type=int, help='Override orchestration.defaults.max_shared_writers (1-8, default 1)')
    x.add_argument('--host', help='Host name recorded on the job, e.g. claude-code')
    x.add_argument('--parent', help='Coordinator session id recorded as parent_id')
    x.add_argument('--profile-json', help='Resolved worker profile as a JSON object')
    x.add_argument('--question', help='Helper question (1-8000 characters)')
    x.add_argument('--phase', choices=('explore', 'validate'), default='explore', help='Helper phase')
    x = action('confirm', 'Record the real native session of a starting job: starting -> running.')
    who(x); x.add_argument('--attempt', type=int); x.add_argument('--session', required=True); x.add_argument('--model', help='Actual model observed')
    x = action('settle', 'Record observed native state; terminal states only change through a new attempt.')
    who(x); x.add_argument('--attempt', type=int)
    x.add_argument('--status', required=True, choices=('running', 'waiting', 'returned', 'failed', 'cancelled', 'unknown'))
    x.add_argument('--result-file', help='Final answer file, or - for stdin; stored bounded to 64 KiB')
    x.add_argument('--last-tool'); x.add_argument('--error')
    x = action('review', 'Accept or reject the latest returned attempt of a task.')
    who(x, True, False); x.add_argument('--decision', required=True, choices=('accepted', 'rejected'))
    x.add_argument('--reason', required=True, help='At least 8 characters'); x.add_argument('--discard', action='store_true', help='Remove a rejected worktree instead of keeping it for a correction')
    x = action('integrate', 'Apply an accepted isolated attempt to the main checkout, all-or-nothing, refusing conflicts.')
    who(x, True, False)
    x = action('cancel', 'Mark the latest active attempt cancelled and remove its worktree; the host must stop the session.')
    who(x); x.add_argument('--reason')
    x = action('revoke-approval', 'Remove the approval and return the change to draft (from approved; later phases need --force-phase).')
    x.add_argument('id'); x.add_argument('--reason', required=True)
    x.add_argument('--force-phase', action='store_true', help='Also revoke from applying, checked or documented; the source baseline is kept')
    x = action('rebase', 'Move the registry to the currently approved contract after a re-approval: jobs of removed tasks move to retired_jobs, changed tasks and their dependants are reopened (rejected), unchanged tasks keep acceptance and integration. No-op when current.')
    x.add_argument('id'); x.add_argument('--reason')
    return p

def main():
    args = parser().parse_args()
    root = Path(args.root).absolute()
    require(root.is_dir(), 'Project directory does not exist.')
    require(root.resolve() == root, 'Use the physical project path, not a symlink alias.')
    read_only = args.command in ('snapshot', 'status', 'extensions', 'export-bench', 'brief', 'doctor') or args.command == 'plan' and not args.file \
        or args.command == 'runtime' and args.runtime_action == 'show' \
        or args.command == 'org' and (args.org_action in ('check', 'retro') or args.org_action == 'export' and not args.out or args.org_action == 'sync' and args.dry_run)
    require(read_only or not os.environ.get('STIP_WORKER'),
            'STIP_WORKER is set: workers cannot mutate the workflow lifecycle or worker registry; report to the coordinator.')
    if args.command == 'snapshot':
        files = snapshot(root); result = {'subject_digest': digest(files), 'files': files}
    elif args.command == 'status':
        result = status(root, args)
    elif args.command == 'plan' and not args.file:
        result = plan(root, args)
    elif args.command == 'runtime' and args.runtime_action == 'show':
        result = runtime_show(root, args)
    elif args.command == 'org' and read_only:
        result = org(root, args)
    elif args.command == 'export-bench':
        result = export_bench(root, args)
    elif args.command == 'brief':
        result = brief(root, args)
    elif args.command == 'doctor':
        result = doctor(root, args)
    elif args.command == 'extensions':
        data = extension_data(root, [k for k,v in config(root)['extensions'].items() if isinstance(v,dict) and v.get('enabled') is True])
        result = {k: v['manifest']['description'] for k, v in data.items()} if args.compact else data
    else:
        with lock(root):
            result = globals()[args.command](root, args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.command == 'check' and result['phase'] != 'checked':
        sys.exit(2)

if __name__ == '__main__':
    try:
        main()
    except (WorkflowError, OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({'error': str(exc), **getattr(exc, 'details', {})}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
