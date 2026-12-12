"""Engineering organization as code: the YAML subset, .workflow/org/, org sync, lanes and gates."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/workflow.py'
HELPER = ROOT / 'scripts/configure_agents.py'
FIXTURE = ROOT / 'tests/fixtures/pre-org'
spec = importlib.util.spec_from_file_location('stip_workflow', SCRIPT)
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)

GATED_ORG = '''schema: stip-org/1
name: acme
tiers:
  strong: {claude-code: opus, codex: gpt-6.2-sol}
lanes:
  - lane: bug
    when: Something broke.
  - lane: full
    when: Default.
gates:
  schema-signoff:
    stage: validate
    when: The change alters stored data.
    prompt: Confirm the migration and its rollback.
  security-review:
    stage: check
    when: The change touches authentication.
    prompt: Confirm the threat model was reviewed.
    by: person
  smoke-run:
    stage: check
    when: Always.
    prompt: Run the smoke script.
    by: agent
stages:
  apply: implementer
x-team: platform
'''
ROLE = '''---
description: Implements one slice.
phases: [apply]
---

Write the failing test first.
'''


class Project(unittest.TestCase):
    """A disposable Git project driven through the CLI."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / 'project'
        self.root.mkdir()
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Org Test')
        (self.root / 'app.py').write_text('value = 1\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'initial')
        self.cli('bootstrap')

    def git(self, *args):
        p = subprocess.run(['git', '-C', str(self.root), *args], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def cli(self, *args, ok=True, script=SCRIPT, env=None):
        p = subprocess.run([sys.executable, str(script), '--root', str(self.root), *args],
                           capture_output=True, text=True, env=env)
        if ok:
            self.assertEqual(p.returncode, 0, p.stderr)
            return json.loads(p.stdout)
        self.assertNotEqual(p.returncode, 0, p.stdout)
        try:
            return json.loads(p.stderr)['error']
        except (ValueError, KeyError):
            return p.stderr

    def org(self, text=GATED_ORG, roles=None):
        base = self.root / '.workflow/org'
        (base / 'roles').mkdir(parents=True, exist_ok=True)
        (base / 'org.yaml').write_text(text)
        for name, body in (roles if roles is not None else {'implementer': ROLE}).items():
            (base / 'roles' / f'{name}.md').write_text(body)

    def change(self, spec_text, name='sample'):
        self.cli('explore', name)
        p = self.root / '.workflow/changes' / name
        (p / 'proposal.md').write_text('# Sample\n\n## Problem\n\nA test change.\n')
        (p / 'spec.md').write_text(spec_text)
        return p

    def report(self, gates=None, status='passed'):
        path = self.root.parent / 'results.json'
        value = {'subject_digest': self.cli('snapshot')['subject_digest'],
                 'criteria': [{'id': 'AC-1', 'status': status, 'evidence': 'Observed value 2.'}]}
        if gates is not None:
            value['gates'] = gates
        path.write_text(json.dumps(value))
        return str(path)


GOOD_SPEC = '''# Sample

Lane: bug — the value regressed.

## Gates

- schema-signoff: not-applicable — no stored data changes.

## Acceptance criteria

- AC-1: The value is 2.
'''


class YamlSubsetTests(unittest.TestCase):
    """AC-2: every accepted construct, and each refusal with its file and line."""

    def parse(self, text):
        return engine.parse_yaml(text, 'sample.yaml')

    def refused(self, text, line, words):
        with self.assertRaises(engine.WorkflowError) as caught:
            self.parse(text)
        self.assertIn(f'sample.yaml:{line}:', str(caught.exception))
        self.assertIn(words, str(caught.exception))

    def test_block_collections_scalars_and_comments(self):
        text = '''# heading comment
name: acme   # trailing comment
count: 3
ratio: 0.8
on: true
off: false
none: null
tilde: ~
nested:
  key: value
  deeper:
    leaf: x
items:
  - one
  - two
same-indent:
- a
- b
records:
  - lane: bug
    when: Broken.
  - lane: full
    when: Default.
x-note: kept
'''
        self.assertEqual(self.parse(text), {
            'name': 'acme', 'count': 3, 'ratio': 0.8, 'on': True, 'off': False, 'none': None, 'tilde': None,
            'nested': {'key': 'value', 'deeper': {'leaf': 'x'}}, 'items': ['one', 'two'], 'same-indent': ['a', 'b'],
            'records': [{'lane': 'bug', 'when': 'Broken.'}, {'lane': 'full', 'when': 'Default.'}], 'x-note': 'kept'})

    def test_quoted_scalars(self):
        self.assertEqual(self.parse('a: "x: \\"y\\" \\u00e9 # not a comment"\nb: \'it\'\'s # kept\'\n'),
                         {'a': 'x: "y" é # not a comment', 'b': "it's # kept"})

    def test_block_scalars(self):
        text = '''literal: |
  line one
    indented

  line three
strip: |-
  no final newline
folded: >
  one
  two

  three
    kept
  four
folded-strip: >-
  a
  b
after: done
'''
        self.assertEqual(self.parse(text), {
            'literal': 'line one\n  indented\n\nline three\n', 'strip': 'no final newline',
            'folded': 'one two\nthree\n  kept\nfour\n', 'folded-strip': 'a b', 'after': 'done'})

    def test_flat_flow_collections(self):
        self.assertEqual(self.parse('a: [apply, "check", \'docs\']\nb: {claude-code: opus, codex: inherit}\nc: []\nd: {}\n'
                                    'e: {note: "x, y", other: \'it\'\'s, ok\'}\nf: [don\'t, "a, b"]\n'),
                         {'a': ['apply', 'check', 'docs'], 'b': {'claude-code': 'opus', 'codex': 'inherit'}, 'c': [], 'd': {},
                          'e': {'note': 'x, y', 'other': "it's, ok"}, 'f': ["don't", 'a, b']})

    def test_refusals_name_file_and_line(self):
        self.refused('a: 1\nb: &anchor x\n', 2, 'Anchors, aliases and tags')
        self.refused('a: 1\nb: *anchor\n', 2, 'Anchors, aliases and tags')
        self.refused('a: !!str x\n', 1, 'Anchors, aliases and tags')
        self.refused('a: 1\n---\nb: 2\n', 2, 'one file holds one document')
        self.refused('a: [x, [y]]\n', 1, 'Nested flow collections')
        self.refused('a: {b: {c: d}}\n', 1, 'Nested flow collections')
        self.refused('a: 1\nb: 2\na: 3\n', 3, 'Duplicate key: a')
        self.refused('a:\n\tb: 1\n', 2, 'tabs are not supported')
        self.refused('a: "open\n', 1, 'Close the quoted value')
        self.refused('when: Default: anything\n', 1, 'Quote a value that contains ": "')
        self.refused('a: one\n  two\n', 2, 'needs | or >')
        self.refused('a: |+\n  x\n', 1, 'Supported block scalars')


class OrgCheckTests(Project):
    """AC-1: org check prints the parsed org, or refuses naming the file and the key."""

    def test_valid_org_is_printed(self):
        self.org()
        result = self.cli('org', 'check')
        self.assertEqual(result['status'], 'valid')
        org = result['org']
        self.assertEqual(org['name'], 'acme')
        self.assertEqual(org['tiers']['strong'], {'claude-code': 'opus', 'codex': 'gpt-6.2-sol', 'opencode': 'inherit'})
        self.assertEqual([x['lane'] for x in org['lanes']], ['bug', 'full'])
        self.assertEqual(org['gates']['schema-signoff']['by'], 'person')
        self.assertEqual(org['stages'], {'apply': 'implementer'})
        self.assertEqual(org['roles']['implementer']['phases'], ['apply'])
        self.assertNotIn('body', org['roles']['implementer'])
        self.assertIn('.workflow/org/roles/implementer.md', result['files'])

    def refused(self, words, text=GATED_ORG, roles=None):
        self.org(text, roles)
        error = self.cli('org', 'check', ok=False)
        self.assertIn(words, error)
        return error

    def test_schema_errors_name_file_and_key(self):
        cases = [
            (GATED_ORG.replace('schema: stip-org/1\n', ''), 'org.yaml: schema must be stip-org/1'),
            (GATED_ORG.replace('name: acme\n', ''), 'org.yaml: name must be non-empty text'),
            (GATED_ORG + 'lanez: []\n', 'org.yaml: unknown key lanez'),
            (GATED_ORG.replace('  - lane: bug', '  - lane: Bug Fix'), "'Bug Fix' must be a slug"),
            (GATED_ORG.replace('stage: check\n    when: The change touches', 'stage: apply\n    when: The change touches'),
             'gates.security-review.stage must be validate or check'),
            (GATED_ORG.replace('apply: implementer', 'apply: builder'), 'stages.apply names role \'builder\''),
            (GATED_ORG.replace('apply: implementer', 'check: implementer'), 'stages.check: role implementer does not list check'),
        ]
        for text, words in cases:
            with self.subTest(words=words):
                self.refused(words, text)

    def test_role_errors(self):
        cases = [
            (ROLE.replace('description: Implements one slice.\n', ''), 'implementer.md: description must be non-empty text'),
            (ROLE.replace('phases: [apply]\n', ''), 'implementer.md: phases must list apply, check or docs'),
            (ROLE.replace('\nWrite the failing test first.\n', ''), 'implementer.md: The role needs a body'),
            (ROLE.replace('phases: [apply]\n', 'phases: [apply]\ntier: huge\n'), 'tier huge is not defined'),
            (ROLE.replace('phases: [apply]\n', 'phases: [apply]\nmodel: opus\n'), 'implementer.md: unknown key model'),
        ]
        for body, words in cases:
            with self.subTest(words=words):
                self.refused(words, roles={'implementer': body})

    def test_extension_keys_are_accepted(self):
        self.org(roles={'implementer': ROLE.replace('phases: [apply]\n', 'phases: [apply]\nx-owner: team\n')})
        self.assertEqual(self.cli('org', 'check')['status'], 'valid')


class SyncTests(Project):
    """AC-3, AC-4 and AC-5: roles compiled into the native agents of each client."""

    HOSTS = {'claude-code': '.claude/agents/stip-role-{}.md', 'codex': '.codex/agents/stip-role-{}.toml',
             'opencode': '.opencode/agents/stip-role-{}.md'}

    def agents(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for d in ('.claude', '.codex', '.opencode') for p in (self.root / d).rglob('*') if p.is_file()}

    def test_one_role_edit_changes_that_agent_in_every_client(self):
        self.cli('org', 'init')
        for host in self.HOSTS:
            self.cli('org', 'sync', '--host', host)
        before = self.agents()
        self.assertEqual(len(before), 12)
        text = (self.root / self.HOSTS['claude-code'].format('reviewer')).read_text()
        self.assertIn('description: "Checks a change against its acceptance criteria', text)
        self.assertLess(text.index('Do not run lifecycle transitions'), text.index('Mark a criterion passed only'))
        manifests = {h: (self.root / f'.workflow/native-agents/{h}.json').read_text() for h in self.HOSTS}
        role = self.root / '.workflow/org/roles/reviewer.md'
        role.write_text(role.read_text() + '\nAlso read the migration notes.\n')
        for host in self.HOSTS:
            dry = self.cli('org', 'sync', '--host', host, '--dry-run')
            self.assertEqual(dry['updated'], [self.HOSTS[host].format('reviewer')])
        self.assertEqual(self.agents(), before)
        for host in self.HOSTS:
            result = self.cli('org', 'sync', '--host', host)
            self.assertEqual((result['added'], result['updated'], result['removed']),
                             ([], [self.HOSTS[host].format('reviewer')], []))
            self.assertNotEqual((self.root / f'.workflow/native-agents/{host}.json').read_text(), manifests[host])
        after = self.agents()
        changed = sorted(k for k in after if after[k] != before[k])
        self.assertEqual(changed, sorted(p.format('reviewer') for p in self.HOSTS.values()))
        self.assertIn('migration notes', (self.root / self.HOSTS['codex'].format('reviewer')).read_text())

    def test_tiers_resolve_per_client_and_keep_the_safeguards(self):
        roles = {'implementer': ROLE.replace('phases: [apply]\n', 'phases: [apply]\ntier: strong\n')}
        self.org(roles=roles)
        error = self.cli('org', 'sync', '--host', 'claude-code', ok=False)
        self.assertIn('opus is not present in the selected host capability snapshot', error)
        caps = self.root.parent / 'caps.json'
        caps.write_text(json.dumps({'version': 1, 'host': 'claude-code',
                                    'models': {'opus': {'efforts': ['high'], 'default_effort': 'high'}}}))
        result = self.cli('org', 'sync', '--host', 'claude-code', '--capabilities', str(caps))
        self.assertEqual(result['bindings'], {'*/implementer': 'stip-role-implementer', 'apply/*': 'stip-role-implementer'})
        text = (self.root / '.claude/agents/stip-role-implementer.md').read_text()
        self.assertIn('model: "opus"', text)
        (self.root / '.opencode/agents').mkdir(parents=True)
        unowned = self.root / '.opencode/agents/stip-role-implementer.md'
        unowned.write_text('mine\n')
        self.assertIn('Unowned agent collision', self.cli('org', 'sync', '--host', 'opencode', ok=False))
        self.assertEqual(unowned.read_text(), 'mine\n')
        unowned.unlink()
        self.cli('org', 'sync', '--host', 'opencode')  # tier unmapped for opencode: the client keeps its model
        self.assertNotIn('model', (self.root / '.opencode/agents/stip-role-implementer.md').read_text().split('---')[1])
        agent = self.root / '.claude/agents/stip-role-implementer.md'
        agent.write_text(text + '\nlocal tweak\n')
        self.assertIn('Customized generated agent', self.cli('org', 'sync', '--host', 'claude-code', '--capabilities', str(caps), ok=False))
        self.assertIn('local tweak', agent.read_text())

    def test_one_source_of_truth(self):
        self.cli('org', 'init')
        config = self.root / '.workflow/config.json'
        data = json.loads(config.read_text())
        data['orchestration'] = {'version': 1, 'clients': {}}
        config.write_text(json.dumps(data))
        for args in (('org', 'check'), ('org', 'sync', '--host', 'codex')):
            self.assertIn('Remove the "orchestration" block', self.cli(*args, ok=False))
        shutil.rmtree(self.root / '.workflow/org')
        self.assertIn('Remove the "orchestration" block', self.cli('org', 'init', ok=False))
        del data['orchestration']
        config.write_text(json.dumps(data))
        self.cli('org', 'init')
        p = subprocess.run([sys.executable, str(HELPER), '--project', str(self.root), '--host', 'codex'],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn('org sync --host codex', p.stderr)


class LifecycleTests(Project):
    """AC-6 to AC-11: lanes and gates recorded, enforced and bound to approval."""

    def approved(self, spec_text=GOOD_SPEC):
        self.org()
        p = self.change(spec_text)
        self.cli('validate', 'sample')
        self.cli('approve', 'sample', '--by', 'user', '--ack-user-approval')
        return p

    def test_org_files_are_bound_to_approval(self):
        p = self.approved()
        self.assertTrue(json.loads((p / 'state.json').read_text())['org'])
        base = self.root / '.workflow/org'
        edits = [lambda: (base / 'org.yaml').write_text(GATED_ORG + 'x-more: 1\n'),
                 lambda: (base / 'README.md').write_text('# Org\n'),
                 lambda: (base / 'README.md').unlink()]
        for edit in edits:
            edit()
            self.assertIn('Validate and obtain user approval again', self.cli('start', 'sample', ok=False))
            self.cli('validate', 'sample')
            self.cli('approve', 'sample', '--by', 'user', '--ack-user-approval')
        self.assertEqual(self.cli('start', 'sample')['phase'], 'applying')
        (base / 'roles/implementer.md').write_text(ROLE + '\nMore craft.\n')
        self.assertIn('Validate and obtain user approval again',
                      self.cli('check', 'sample', '--results', self.report(), ok=False))

    def test_changes_without_org_keep_their_digest(self):
        p = self.change('# Plain\n\n- AC-1: The value is 2.\n', 'plain')
        self.assertNotIn('org', json.loads((p / 'state.json').read_text()))
        self.assertNotIn('org', self.cli('validate', 'plain'))
        project = self.root.parent / 'legacy'
        shutil.copytree(FIXTURE, project)
        for args in (('init', '-q'), ('config', 'user.email', 'test@example.invalid'), ('config', 'user.name', 'T'),
                     ('add', '.'), ('commit', '-qm', 'fixture')):
            subprocess.run(['git', '-C', str(project), *args], check=True, capture_output=True)
        for name, version in (('legacy-v1', 1), ('legacy-v2', 2)):
            with self.subTest(change=name):
                run = lambda *a: json.loads(subprocess.run([sys.executable, str(SCRIPT), '--root', str(project), *a],
                                                           capture_output=True, text=True, check=True).stdout)
                status = run('status', name)
                self.assertEqual((status['schema_version'], status['approval_current']), (version, True))
                self.assertEqual(run('start', name)['phase'], 'applying')

    def test_lane_line_is_required(self):
        self.org()
        cases = [('Lane: bug — regressed.\n', None),
                 ('', 'exactly one line "Lane: <lane> — <reason>"; found 0'),
                 ('Lane: bug — a.\nLane: full — b.\n', 'found 2'),
                 ('Lane: hotfix — urgent.\n', 'Unknown lane hotfix'),
                 ('Lane: bug\n', 'The lane needs a reason'),
                 ('Lane: bug — \n', 'The lane needs a reason')]
        p = self.change(GOOD_SPEC)
        for lane, error in cases:
            with self.subTest(lane=lane):
                (p / 'spec.md').write_text(GOOD_SPEC.replace('Lane: bug — the value regressed.\n', lane))
                if error is None:
                    self.assertEqual(self.cli('validate', 'sample')['org']['lane'], {'lane': 'bug', 'reason': 'regressed.'})
                    continue
                for command in (('validate', 'sample'), ('approve', 'sample', '--by', 'user', '--ack-user-approval')):
                    self.assertIn(error, self.cli(*command, ok=False))

    def test_validate_gates_are_required(self):
        self.org()
        line = '- schema-signoff: not-applicable — no stored data changes.\n'
        cases = [(line.replace('not-applicable — no stored data changes.', 'applies — rollback by restoring the backup.'), None),
                 ('', 'missing: schema-signoff'),
                 (line + line, 'decided twice'),
                 (line + '- other-gate: applies — yes.\n', 'Unknown gate other-gate'),
                 (line.replace('not-applicable', 'maybe'), 'the decision is applies or not-applicable'),
                 ('- schema-signoff: applies — \n', 'Malformed gate line'),
                 ('```\n- other-gate: applies — an example.\n```\n' + line, None)]
        p = self.change(GOOD_SPEC)
        for gates, error in cases:
            with self.subTest(gates=gates):
                (p / 'spec.md').write_text(GOOD_SPEC.replace(line, gates))
                if error is None:
                    self.assertEqual(len(self.cli('validate', 'sample')['org']['gates']), 1)
                    continue
                for command in (('validate', 'sample'), ('approve', 'sample', '--by', 'user', '--ack-user-approval')):
                    self.assertIn(error, self.cli(*command, ok=False))
        (p / 'spec.md').write_text(GOOD_SPEC.replace('## Gates\n\n' + line, ''))
        self.assertIn('needs a "## Gates" section', self.cli('validate', 'sample', ok=False))

    def test_check_gates(self):
        p = self.approved()
        self.cli('start', 'sample')
        (self.root / 'app.py').write_text('value = 2\n')
        person = {'id': 'security-review', 'status': 'passed', 'evidence': 'Ana reviewed the threat model.', 'by': 'person'}
        smoke = {'id': 'smoke-run', 'status': 'not-applicable', 'evidence': 'No smoke script yet.'}
        refusals = [([person], 'missing: smoke-run'),
                    ([person, smoke, smoke], 'reported twice'),
                    ([person, smoke, {'id': 'nope', 'status': 'passed', 'evidence': 'x'}], 'Unknown check gate: nope'),
                    ([person, {**smoke, 'status': 'skipped'}], 'status is passed, failed or not-applicable'),
                    ([person, {**smoke, 'evidence': ' '}], 'needs evidence'),
                    ([{**person, 'by': 'agent'}, smoke], 'belongs to a person'),
                    ([{k: v for k, v in person.items() if k != 'by'}, smoke], 'belongs to a person')]
        for gates, error in refusals:
            with self.subTest(error=error):
                self.assertIn(error, self.cli('check', 'sample', '--results', self.report(gates), ok=False))
        p_failed = subprocess.run([sys.executable, str(SCRIPT), '--root', str(self.root), 'check', 'sample', '--results',
                                   self.report([{**person, 'status': 'failed'}, smoke])], capture_output=True, text=True)
        self.assertEqual(p_failed.returncode, 2)
        self.assertEqual(json.loads(p_failed.stdout)['phase'], 'applying')
        result = self.cli('check', 'sample', '--results', self.report([person, smoke]))
        self.assertEqual((result['phase'], result['all_passed']), ('checked', True))
        self.assertEqual(result['gates'], [{'id': 'security-review', 'status': 'passed'}, {'id': 'smoke-run', 'status': 'not-applicable'}])
        evidence = (p / 'evidence.md').read_text()
        self.assertIn('## Gates', evidence)
        self.assertIn('- security-review: passed (person) — Ana reviewed the threat model.', evidence)
        status = self.cli('status', 'sample')['org']
        self.assertEqual(status['lane'], {'lane': 'bug', 'reason': 'the value regressed.'})
        self.assertEqual(status['gates'], [{'id': 'schema-signoff', 'decision': 'not-applicable', 'text': 'no stored data changes.'}])
        self.assertEqual([g['id'] for g in status['check_gates']], ['security-review', 'smoke-run'])

    def test_plan_roles_follow_the_org(self):
        self.org(roles={'implementer': ROLE, 'writer': ROLE.replace('[apply]', '[docs]')})
        self.change(GOOD_SPEC)
        plan = self.root.parent / 'plan.json'
        def task(role, phase):
            plan.write_text(json.dumps({'version': 1, 'tasks': [{'id': 'one', 'role': role, 'phase': phase, 'criteria': ['AC-1'],
                                                                 'depends_on': [], 'write_paths': ['app.py'], 'objective': 'Set it.'}]}))
            return str(plan)
        self.assertIn('role tester is not a role of the org', self.cli('plan', 'sample', '--file', task('tester', 'apply'), ok=False))
        self.assertIn('role writer does not list the apply phase', self.cli('plan', 'sample', '--file', task('writer', 'apply'), ok=False))
        self.assertEqual(self.cli('plan', 'sample', '--file', task('implementer', 'apply'))['schema_version'], 2)


class DefaultOrgTests(Project):
    """AC-12: org init writes the default org; the engine's bootstrap writes none."""

    def test_default_org(self):
        self.assertFalse((self.root / '.workflow/org').exists())
        created = self.cli('org', 'init')
        org = created['org']
        self.assertEqual([x['lane'] for x in org['lanes']], ['bug', 'fast', 'full'])
        self.assertEqual((org['gates'], org['tiers']), ({}, {}))
        self.assertEqual(sorted(org['roles']), ['implementer', 'researcher', 'reviewer', 'writer'])
        self.assertEqual(org['stages'], {'apply': 'implementer', 'check': 'reviewer', 'docs': 'writer'})
        self.assertEqual(org['name'], 'project')
        self.assertEqual(self.cli('org', 'check')['status'], 'valid')
        self.assertIn('already exists', self.cli('org', 'init', ok=False))
        self.cli('bootstrap')
        self.assertEqual(self.cli('org', 'check')['org'], org)

    def test_a_change_under_the_default_org(self):
        self.cli('org', 'init')
        explored = self.cli('explore', 'tweak')
        self.assertEqual([x['lane'] for x in explored['org']['lanes']], ['bug', 'fast', 'full'])
        p = self.root / '.workflow/changes/tweak'
        (p / 'proposal.md').write_text('# Tweak\n\n## Problem\n\nThe value is wrong.\n')
        (p / 'spec.md').write_text('# Tweak\n\nLane: fast — one constant in app.py.\n\n- AC-1: The value is 2.\n')
        self.assertEqual(self.cli('validate', 'tweak')['org'], {'lane': {'lane': 'fast', 'reason': 'one constant in app.py.'}, 'gates': []})
        self.cli('approve', 'tweak', '--by', 'user', '--ack-user-approval')
        self.cli('start', 'tweak')
        (self.root / 'app.py').write_text('value = 2\n')
        result = self.cli('check', 'tweak', '--results', self.report())
        self.assertEqual((result['phase'], result['all_passed']), ('checked', True))
        self.assertNotIn('gates', result)
        self.assertNotIn('## Gates', (p / 'evidence.md').read_text())
        self.assertIn('The org declares no check gates', self.cli('check', 'tweak', '--results', self.report(
            [{'id': 'smoke', 'status': 'passed', 'evidence': 'x'}]), ok=False))

    def test_workers_cannot_change_the_org(self):
        env = {**os.environ, 'STIP_WORKER': '1'}
        self.assertIn('STIP_WORKER is set', self.cli('org', 'init', ok=False, env=env))


if __name__ == '__main__':
    unittest.main()
