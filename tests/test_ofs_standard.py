"""Tests for OFS-aligned Stip capabilities: read-only roles, bounded inputs, scorers, retro, OFS export, export-bench, and JSON Schemas."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/workflow.py'


class OfsCapabilitiesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / 'repo'
        self.root.mkdir()
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'OFS Test')
        (self.root / 'app.py').write_text('x = 1\n')
        (self.root / 'docs.md').write_text('# Docs\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'initial')
        self.cli('bootstrap')
        self.git('add', '.')
        self.git('commit', '-qm', 'bootstrap')

    def git(self, *args):
        p = subprocess.run(['git', '-C', str(self.root), *args], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout.strip()

    def cli(self, *args, ok=True):
        p = subprocess.run([sys.executable, str(SCRIPT), '--root', str(self.root), *args], capture_output=True, text=True)
        if ok:
            self.assertEqual(p.returncode, 0, p.stderr or p.stdout)
            return json.loads(p.stdout)
        self.assertNotEqual(p.returncode, 0, p.stdout)
        try:
            return json.loads(p.stderr)['error']
        except (ValueError, KeyError):
            return p.stdout or p.stderr

    def test_readonly_role_projection_and_plan_enforcement(self):
        self.cli('org', 'init')
        # Add a role-scoped skill for reviewer
        skill_path = self.root / '.workflow/org/roles/reviewer/skills/security-audit/SKILL.md'
        skill_path.parent.mkdir(parents=True, exist_ok=True)
        skill_path.write_text('---\nname: security-audit\ndescription: Audit auth.\n---\nCheck auth.\n')

        for host in ('claude-code', 'opencode', 'codex'):
            self.cli('org', 'sync', '--host', host)
        claude_rev = (self.root / '.claude/agents/stip-role-reviewer.md').read_text()
        self.assertIn('"Edit"', claude_rev)
        self.assertIn('"Write"', claude_rev)
        self.assertIn('security-audit/SKILL.md', claude_rev)

        opencode_rev = (self.root / '.opencode/agents/stip-role-reviewer.md').read_text()
        self.assertIn('"resource": "*"', opencode_rev)

        codex_rev = (self.root / '.codex/agents/stip-role-reviewer.toml').read_text()
        self.assertIn('sandbox_mode = "read-only"', codex_rev)

        # Read-only role cannot own write_paths in a v2 execution plan
        self.cli('explore', 'ro-check')
        p = self.root / '.workflow/changes/ro-check'
        (p / 'spec.md').write_text('# RO\n\nLane: bug — fix.\n\n- AC-1: x is 2.\n')
        bad_plan = {
            'version': 1,
            'tasks': [{
                'id': 'check-x', 'role': 'reviewer', 'phase': 'check',
                'objective': 'Check x', 'criteria': ['AC-1'], 'depends_on': [],
                'write_paths': ['app.py'],
            }],
        }
        plan_file = self.root.parent / 'bad-plan.json'
        plan_file.write_text(json.dumps(bad_plan))
        err = self.cli('plan', 'ro-check', '--file', str(plan_file), ok=False)
        self.assertIn('read-only', err)

        # Valid bounded inputs + read-only empty write_paths pass
        good_plan = {
            'version': 1,
            'tasks': [
                {'id': 'impl-x', 'role': 'implementer', 'phase': 'apply', 'objective': 'Set x=2',
                 'criteria': ['AC-1'], 'depends_on': [], 'write_paths': ['app.py'],
                 'inputs': ['app.py', {'path': 'docs.md', 'note': 'check conventions'}],
                 'expected_output': 'Changed paths and test output.'},
                {'id': 'check-x', 'role': 'reviewer', 'phase': 'check', 'objective': 'Verify x=2',
                 'criteria': ['AC-1'], 'depends_on': ['impl-x'], 'write_paths': [],
                 'inputs': ['app.py']},
            ],
        }
        plan_file.write_text(json.dumps(good_plan))
        res = self.cli('plan', 'ro-check', '--file', str(plan_file))
        self.assertEqual(res['schema_version'], 2)

    def test_scorers_on_fail_retro_ofs_export_and_export_bench(self):
        base = self.root / '.workflow/org'
        (base / 'roles').mkdir(parents=True)
        (base / 'scorers').mkdir(parents=True)
        (base / 'org.yaml').write_text('''schema: stip-org/1
name: demo-factory
lanes:
  - lane: full
    when: Default.
gates:
  api-break:
    stage: check
    when: Public API changes.
    prompt: Confirm compatibility.
    by: agent
    on_fail: validate
stages:
  apply: implementer
  check: reviewer
''')
        (base / 'roles/implementer.md').write_text('---\ndescription: Builds slices.\nphases: [apply]\n---\nBuild cleanly.\n')
        (base / 'roles/reviewer.md').write_text('---\ndescription: Reviews evidence.\nphases: [check]\naccess: read-only\n---\nVerify strictly.\n')
        (base / 'scorers/diff-quality.md').write_text('''---
name: Diff Quality
stage: check
passing_score: 0.8
sampling_rate: 50
labels:
  - value: approve
    score: 1.0
  - value: insufficient_evidence
    score: 0.5
  - value: block
    score: 0.0
---

Judge whether the diff is minimal, tested, and matches the spec.
''')
        checked = self.cli('org', 'check')
        self.assertIn('diff-quality', checked['org']['scorers'])
        self.assertEqual(checked['org']['gates']['api-break']['on_fail'], 'validate')

        # Test OFS v0.1 export (in-memory JSON and to directory)
        ofs = self.cli('org', 'export', '--format', 'ofs')
        self.assertEqual(ofs['schemaVersion'], '0.1')
        self.assertIn('factory.yaml', ofs['files'])
        self.assertIn('workers/foreman/worker.md', ofs['files'])
        self.assertIn('workers/reviewer/worker.md', ofs['files'])
        self.assertIn('scorers/diff-quality/scorer.md', ofs['files'])
        ofs_dir = self.root.parent / 'ofs-out'
        written = self.cli('org', 'export', '--format', 'ofs', '--out', str(ofs_dir))
        self.assertTrue((ofs_dir / 'factory.yaml').is_file())
        self.assertEqual(len(written['written']), 5)

        # Run a change through check (failing gate -> next_phase=validate), then pass with low scorer -> archive -> retro -> export-bench
        self.git('add', '.workflow/org')
        self.git('commit', '-qm', 'add org')
        self.cli('explore', 'feat-one', '--title', 'Feature One')
        ch = self.root / '.workflow/changes/feat-one'
        (ch / 'proposal.md').write_text('# Feature One\n\nUpdate x from 1 to 2.\n')
        (ch / 'spec.md').write_text('# Feature One\n\nLane: full — standard change.\n\n- AC-1: app.py sets x to 2.\n')
        self.cli('validate', 'feat-one')
        self.cli('approve', 'feat-one', '--by', 'user', '--ack-user-approval')
        self.cli('start', 'feat-one')
        (self.root / 'app.py').write_text('x = 2\n')

        subj = self.cli('snapshot')['subject_digest']
        rep_path = self.root.parent / 'rep.json'
        # 1. Fail gate with on_fail=validate
        rep_path.write_text(json.dumps({
            'subject_digest': subj,
            'criteria': [{'id': 'AC-1', 'status': 'passed', 'evidence': 'app.py has x=2'}],
            'gates': [{'id': 'api-break', 'status': 'failed', 'evidence': 'Breaks v1 signature', 'by': 'agent'}],
        }))
        proc = subprocess.run([sys.executable, str(SCRIPT), '--root', str(self.root), 'check', 'feat-one', '--results', str(rep_path)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)
        fail_out = json.loads(proc.stdout)
        self.assertEqual(fail_out['next_phase'], 'validate')

        # 2. Pass gate + record scorer label below passing_score (triggers retro candidate)
        rep_path.write_text(json.dumps({
            'subject_digest': subj,
            'criteria': [{'id': 'AC-1', 'status': 'passed', 'evidence': 'app.py has x=2'}],
            'gates': [{'id': 'api-break', 'status': 'passed', 'evidence': 'Compatible', 'by': 'agent'}],
            'scores': [{'scorer': 'diff-quality', 'label': 'insufficient_evidence', 'comment': 'Missing edge case test'}],
        }))
        ok_out = self.cli('check', 'feat-one', '--results', str(rep_path))
        self.assertEqual(ok_out['phase'], 'checked')
        self.assertIn('## Scores', (ch / 'evidence.md').read_text())

        self.cli('docs', 'feat-one', '--summary', 'No doc change needed.')
        self.cli('archive', 'feat-one', '--message', 'Set x to 2', '--paths', 'app.py')

        retro = self.cli('org', 'retro')
        self.assertEqual(retro['archived_changes'], 1)
        self.assertEqual(retro['failing_scores'], {'diff-quality:insufficient_evidence': 1})
        self.assertTrue(retro['guardrail_candidates'])

        # Export archived change to Stip JSON and OFS YAML benchmark tasks
        stip_task = self.cli('export-bench', 'feat-one', '--format', 'stip')
        self.assertEqual(len(stip_task['task']['starting_commit']), 40)
        self.assertEqual(stip_task['task']['checklist'], ['AC-1: app.py sets x to 2.'])
        ofs_task = self.cli('export-bench', 'feat-one', '--format', 'ofs')
        self.assertIn('startingRepoRefs:', ofs_task['yaml'])
        self.assertIn('AC-1: app.py sets x to 2.', ofs_task['yaml'])

    def test_brief_doctor_and_scan_check_docs(self):
        # Create docs/INDEX.md + one valid doc + one orphan doc without frontmatter
        (self.root / 'docs').mkdir()
        (self.root / 'docs/INDEX.md').write_text(
            '---\ndoc_type: index\nid: DOCS-INDEX\nstatus: accepted\nowner: team\nupdated: 2026-12-12\n---\n\n'
            '| Scope | Document | Type | Status |\n|---|---|---|---|\n'
            '| `app.py` | [adr.md](adr.md) | adr | accepted |\n'
        )
        (self.root / 'docs/adr.md').write_text(
            '---\ndoc_type: adr\nid: ADR-0001\nstatus: accepted\nowner: team\nupdated: 2026-12-12\n---\n\n# ADR\n'
        )
        # Doctor passes cleanly on bootstrapped repo
        doc_res = self.cli('doctor')
        self.assertTrue(doc_res['ok'])
        self.assertTrue(doc_res['summary']['docs_index'])

        # Brief compiles minimal task slice + auto-routes docs/INDEX.md
        self.cli('org', 'init')
        self.cli('explore', 'brief-demo')
        ch = self.root / '.workflow/changes/brief-demo'
        (ch / 'spec.md').write_text('# Demo\n\nLane: bug — fix.\n\n- AC-1: app.py fixed.\n- AC-2: other fixed.\n')
        plan_file = self.root.parent / 'brief-plan.json'
        plan_file.write_text(json.dumps({
            'version': 1,
            'tasks': [
                {'id': 't-app', 'role': 'implementer', 'phase': 'apply', 'objective': 'Fix app.py',
                 'criteria': ['AC-1'], 'depends_on': [], 'write_paths': ['app.py']},
                {'id': 't-other', 'role': 'implementer', 'phase': 'apply', 'objective': 'Fix other',
                 'criteria': ['AC-2'], 'depends_on': ['t-app'], 'write_paths': ['docs.md']},
            ],
        }))
        self.cli('plan', 'brief-demo', '--file', str(plan_file))
        br = self.cli('brief', 'brief-demo', '--task', 't-app')
        self.assertEqual(br['criteria'], ['- AC-1: app.py fixed.'])
        self.assertEqual(len(br['routed_docs']), 1)
        self.assertIn('adr.md', br['brief'])
        self.assertGreater(br['estimated_tokens'], 0)

        # scan_project.py --check-docs passes on clean docs, fails --strict on orphan/missing frontmatter
        scan_script = ROOT / 'scripts/scan_project.py'
        p_ok = subprocess.run([sys.executable, str(scan_script), '--root', str(self.root), '--check-docs', '--strict'], capture_output=True, text=True)
        self.assertEqual(p_ok.returncode, 0, p_ok.stdout + p_ok.stderr)
        (self.root / 'docs/orphan.md').write_text('# No frontmatter and unindexed\n')
        p_fail = subprocess.run([sys.executable, str(scan_script), '--root', str(self.root), '--check-docs', '--strict'], capture_output=True, text=True)
        self.assertEqual(p_fail.returncode, 1)
        issues = {i['issue'] for i in json.loads(p_fail.stdout)['issues']}
        self.assertIn('missing-frontmatter', issues)
        self.assertIn('orphan-doc', issues)

    def test_published_json_schemas_are_valid_2020_12(self):
        schemas = sorted((ROOT / 'schemas').glob('*.schema.json'))
        self.assertGreaterEqual(len(schemas), 7)
        for path in schemas:
            data = json.loads(path.read_text())
            self.assertEqual(data.get('$schema'), 'https://json-schema.org/draft/2020-12/schema', str(path))
            self.assertIn('title', data, str(path))


if __name__ == '__main__':
    unittest.main()
