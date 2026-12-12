import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import eval_bench

# A stand-in for an agent CLI: it answers from the prompt's shape and logs each call.
FAKE_AGENT = textwrap.dedent('''
    import os, re, sys
    prompt = sys.stdin.read()
    with open(os.environ['FAKE_CALLS'], 'a') as log:
        log.write('call\\n')
    if os.environ.get('FAKE_FAIL'):
        sys.exit(1)
    if 'impartial reviewer' in prompt:
        if os.environ.get('FAKE_BAD_JUDGE'):
            print('I cannot grade this.')
        else:
            template = prompt.rsplit('Answer with JSON only, no other text:', 1)[1].strip()
            print(template.replace('": 0', '": 1').replace('approve | insufficient_evidence | block', 'approve'))
    elif '"selected"' in prompt:
        print('Here is my choice.\\n```json\\n{"selected": ["alpha"], "reason": "fits"}\\n```')
    elif '"status"' in prompt:
        print('{"status": "unverified", "reason": "nothing was observed"}')
    else:
        print('Before anything, how do bookings happen today?')
''')


def case(ext, case_id, expected):
    return {'id': case_id, 'prompt': f'{case_id} request for {ext}', 'expected': expected, 'reason': 'fixture'}


def cases(ext):
    return {'schema_version': 1, 'extension': ext, 'cases': [
        case(ext, 'relevant', 'select'), case(ext, 'irrelevant', 'do-not-select'),
        case(ext, 'existing', 'inspect-and-reuse'), case(ext, 'insufficient', 'failed-or-unverified')]}


class EvalBenchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.repo = self.base/'repo'
        self.evals = self.base/'evals'
        self.calls = self.base/'calls.log'
        self.calls.write_text('')
        env = patch.dict(os.environ, {'GIT_CEILING_DIRECTORIES': str(self.base), 'FAKE_CALLS': str(self.calls)})
        env.start()
        self.addCleanup(env.stop)
        self.make_repo()
        self.make_evals()

    def write(self, root, files):
        for rel, content in files.items():
            path = root/rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content if isinstance(content, str) else json.dumps(content))

    def git(self, *args):
        result = subprocess.run(['git', '-C', str(self.repo), *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def make_repo(self):
        self.write(self.repo, {
            'skills/stip-explore/SKILL.md': 'EXPLORE SKILL v1',
            'skills/stip-check/SKILL.md': 'CHECK SKILL v1',
            'extensions/catalog.json': {'schema_version': 1, 'extensions': [{'id': 'alpha', 'description': 'Alpha craft.', 'path': 'alpha'}]},
            'extensions/alpha/explore.md': 'ALPHA EXPLORE v1',
            'extensions/alpha/check.md': 'ALPHA CHECK v1',
            'extensions/alpha/evaluation.json': cases('alpha'),
        })
        self.git('init', '-q')
        self.git('-c', 'user.email=t@example.invalid', '-c', 'user.name=t', 'add', '-A')
        self.git('-c', 'user.email=t@example.invalid', '-c', 'user.name=t', 'commit', '-q', '-m', 'v1')
        self.v1 = self.git('rev-parse', 'HEAD')
        self.write(self.repo, {
            'skills/stip-explore/SKILL.md': 'EXPLORE SKILL v2',
            'extensions/catalog.json': {'schema_version': 1, 'extensions': [
                {'id': 'alpha', 'description': 'Alpha craft.', 'path': 'alpha'},
                {'id': 'beta', 'description': 'Beta craft.', 'path': 'beta'}]},
            'extensions/beta/explore.md': 'BETA EXPLORE v2',
            'extensions/beta/check.md': 'BETA CHECK v2',
            'extensions/beta/evaluation.json': cases('beta'),
        })
        self.git('-c', 'user.email=t@example.invalid', '-c', 'user.name=t', 'add', '-A')
        self.git('-c', 'user.email=t@example.invalid', '-c', 'user.name=t', 'commit', '-q', '-m', 'v2')

    def make_evals(self):
        shutil.copytree(ROOT/'evals/prompts', self.evals/'prompts')
        shutil.copytree(ROOT/'evals/scorers', self.evals/'scorers')
        agent = self.base/'fake_agent.py'
        agent.write_text(FAKE_AGENT)
        runner = {'argv': [sys.executable, str(agent)]}
        configs = ['old', 'new']
        self.write(self.evals, {
            'configurations.json': {'schema_version': 1, 'runners': {'fake': runner, 'fake-judge': runner},
                                    'configurations': {'old': {'skills_ref': self.v1, 'runner': 'fake'},
                                                       'new': {'skills_ref': 'HEAD', 'runner': 'fake'}},
                                    'judges': ['fake-judge', 'fake']},
            'suites/interview/suite.json': {'schema_version': 1, 'name': 'Interview', 'kind': 'interview', 'skill': 'stip-explore',
                                            'phase': 'explore', 'scorer': 'explore-tech-lead', 'trials': 2,
                                            'configurations': configs, 'tasks': ['booking']},
            'suites/interview/tasks/booking.json': {'title': 'Booking', 'project': 'Empty repository.', 'extensions': ['alpha'],
                                                    'user_message': 'Build me a booking app.', 'success_criteria': 'Problem first.',
                                                    'checklist': ['Asks about today.', 'Builds nothing yet.']},
            'suites/selection/suite.json': {'schema_version': 1, 'name': 'Selection', 'kind': 'selection', 'skill': 'stip-explore',
                                            'source': {'type': 'extension-cases', 'cases': ['relevant', 'irrelevant']},
                                            'trials': 1, 'configurations': configs},
            'suites/verdict/suite.json': {'schema_version': 1, 'name': 'Verdict', 'kind': 'verdict', 'skill': 'stip-check', 'phase': 'check',
                                          'source': {'type': 'extension-cases', 'cases': ['insufficient']},
                                          'trials': 1, 'configurations': configs},
        })

    def bench(self):
        return eval_bench.Bench(self.evals, self.repo)

    def main(self, *args):
        return eval_bench.main(['--evals', str(self.evals), '--repo', str(self.repo), *args])

    def call_count(self):
        return len(self.calls.read_text().splitlines())

    def test_repository_bench_is_valid(self):
        self.assertEqual(eval_bench.validate(eval_bench.Bench(ROOT/'evals', ROOT)), [])

    def test_fixture_bench_is_valid(self):
        self.assertEqual(eval_bench.validate(self.bench()), [])

    def test_render_fills_in_one_pass_and_rejects_missing_values(self):
        self.assertEqual(eval_bench.render('{{a}} and {{b}}', {'a': '{{b}}', 'b': 'x'}), '{{b}} and x')
        with self.assertRaises(eval_bench.BenchError):
            eval_bench.render('{{a}} {{missing}}', {'a': 1})

    def test_extract_json_finds_the_last_object_in_prose_and_fences(self):
        self.assertEqual(eval_bench.extract_json('Sure:\n```json\n{"a": {"b": 1}}\n```\nDone.'), {'a': {'b': 1}})
        self.assertEqual(eval_bench.extract_json('{"a": 1} then {"a": 2}'), {'a': 2})
        self.assertIsNone(eval_bench.extract_json('no object {here'))

    def test_source_reads_a_commit_and_the_worktree(self):
        (self.repo/'skills/stip-explore/SKILL.md').write_text('EXPLORE SKILL edited')
        self.assertEqual(eval_bench.Source(self.repo, self.v1).read('skills/stip-explore/SKILL.md'), 'EXPLORE SKILL v1')
        self.assertEqual(eval_bench.Source(self.repo, 'HEAD').read('skills/stip-explore/SKILL.md'), 'EXPLORE SKILL v2')
        self.assertEqual(eval_bench.Source(self.repo, eval_bench.WORKTREE).read('skills/stip-explore/SKILL.md'), 'EXPLORE SKILL edited')
        self.assertIsNone(eval_bench.Source(self.repo, self.v1).read('extensions/beta/check.md'))
        with self.assertRaises(eval_bench.BenchError):
            eval_bench.Source(self.repo, 'no-such-ref')

    def test_prompts_use_the_configured_version_and_skip_what_it_lacks(self):
        bench = self.bench()
        suite = bench.suite('selection')
        beta = next(t for t in bench.tasks('selection', suite) if t['id'] == 'beta.relevant')
        prompt, reason = eval_bench.worker_prompt(bench, suite, beta, eval_bench.Source(self.repo, 'HEAD'))
        self.assertIn('EXPLORE SKILL v2', prompt)
        self.assertIn('- beta: Beta craft.', prompt)
        prompt, reason = eval_bench.worker_prompt(bench, suite, beta, eval_bench.Source(self.repo, self.v1))
        self.assertIsNone(prompt)
        self.assertIn('beta', reason)
        interview = bench.suite('interview')
        task = bench.tasks('interview', interview)[0]
        prompt, _ = eval_bench.worker_prompt(bench, interview, task, eval_bench.Source(self.repo, self.v1))
        self.assertIn('ALPHA EXPLORE v1', prompt)
        self.assertIn('Build me a booking app.', prompt)

    def test_scores_follow_the_expected_outcome(self):
        relevant = {'extension': 'alpha', 'expected': 'select'}
        irrelevant = {'extension': 'alpha', 'expected': 'do-not-select'}
        picked = '{"selected": ["alpha (main domain)", "beta"]}'
        self.assertTrue(eval_bench.score_exact('selection', relevant, picked)['pass'])
        self.assertFalse(eval_bench.score_exact('selection', irrelevant, picked)['pass'])
        self.assertFalse(eval_bench.score_exact('selection', relevant, 'alpha')['valid'])
        self.assertFalse(eval_bench.score_exact('verdict', {}, '{"status": "passed"}')['pass'])
        self.assertTrue(eval_bench.score_exact('verdict', {}, '{"status": "Unverified"}')['pass'])
        self.assertFalse(eval_bench.score_exact('verdict', {}, '{"status": "done"}')['valid'])

    def test_judgments_must_cover_every_criterion_within_range(self):
        scorer = self.bench().scorer('explore-tech-lead')
        task = {'checklist': ['one', 'two']}
        criteria = {str(i): 2 for i in range(1, 11)}
        good = json.dumps({'criteria': criteria, 'checklist': [True, False], 'label': 'approve'})
        result = eval_bench.parse_judgment(scorer, task, good)
        self.assertTrue(result['valid'])
        self.assertEqual((result['total'], result['max'], result['label_score']), (20, 20, 1.0))
        for bad in ({**criteria, '1': 3}, {k: v for k, v in criteria.items() if k != '10'}):
            self.assertFalse(eval_bench.parse_judgment(scorer, task, json.dumps({'criteria': bad, 'checklist': [True, True], 'label': 'approve'}))['valid'])
        self.assertFalse(eval_bench.parse_judgment(scorer, task, json.dumps({'criteria': criteria, 'checklist': [True], 'label': 'approve'}))['valid'])
        self.assertFalse(eval_bench.parse_judgment(scorer, task, json.dumps({'criteria': criteria, 'checklist': [True, True], 'label': 'maybe'}))['valid'])

    def test_validate_flags_a_scorer_that_cannot_fail(self):
        path = self.evals/'scorers/explore-tech-lead/scorer.json'
        scorer = json.loads(path.read_text())
        scorer['labels'] = [{'value': 'approve', 'score': 1.0}, {'value': 'fine', 'score': 0.9}]
        path.write_text(json.dumps(scorer))
        self.assertTrue(any('below' in error for error in eval_bench.validate(self.bench())))

    def test_run_executes_judges_reports_and_resumes_without_new_calls(self):
        with patch('builtins.print'):
            self.assertEqual(self.main('run', '--run-id', 'r1', '--jobs', '3'), 0)
        # Interview: 2 configs x 2 trials, each judged twice. Selection: 4 cases on new, 2 on old. Verdict: 2 on new, 1 on old.
        self.assertEqual(self.call_count(), 4 + 4 * 2 + 6 + 3)
        run_dir = self.evals/'runs/r1'
        manifest = json.loads((run_dir/'manifest.json').read_text())
        self.assertEqual(manifest['configurations']['old']['sha'], self.v1)
        self.assertTrue(list(run_dir.glob('cells/selection/beta.relevant/old/t1/skipped.json')))
        report = (run_dir/'report.md').read_text()
        self.assertIn('| new | 10.0 |', report)
        self.assertIn('| In tok |', report)
        results = json.loads((run_dir/'results.json').read_text())
        self.assertGreater(results['interview']['new']['prompt_tokens'], 0)
        self.assertGreater(results['interview']['new']['output_tokens'], 0)
        self.assertIn('alpha.irrelevant · new: selected alpha', report)
        self.assertIn('same label in 100 %', report)
        with patch('builtins.print'):
            self.assertEqual(self.main('run', '--run-id', 'r1'), 0)
        self.assertEqual(self.call_count(), 21)

    def test_an_explicit_config_runs_even_when_the_suite_does_not_list_it(self):
        config = json.loads((self.evals/'configurations.json').read_text())
        config['configurations']['draft'] = {'skills_ref': 'WORKTREE', 'runner': 'fake'}
        (self.evals/'configurations.json').write_text(json.dumps(config))
        with patch('builtins.print') as printed:
            self.assertEqual(self.main('plan', '--suite', 'interview', '--config', 'draft'), 0)
        self.assertIn('interview              draft            2 agent call(s)', [c.args[0] for c in printed.call_args_list])
        with patch('sys.stderr'):
            self.assertEqual(self.main('plan', '--config', 'missing'), 2)

    def test_task_filter_keeps_only_the_named_tasks(self):
        with patch('builtins.print') as printed:
            self.assertEqual(self.main('plan', '--suite', 'selection', '--task', 'alpha.relevant', '--trials', '3'), 0)
        lines = [c.args[0] for c in printed.call_args_list]
        self.assertIn('selection              new              3 agent call(s)', lines)
        self.assertIn('selection              old              3 agent call(s)', lines)
        with patch('sys.stderr'):
            self.assertEqual(self.main('plan', '--suite', 'selection', '--task', 'nope.relevant'), 2)

    def test_failed_calls_and_invalid_judgments_are_retried_on_the_next_run(self):
        with patch.dict(os.environ, {'FAKE_FAIL': '1'}), patch('builtins.print'):
            self.main('run', '--run-id', 'r2', '--suite', 'verdict', '--config', 'new')
        folder = self.evals/'runs/r2/cells/verdict/alpha.insufficient/new/t1'
        self.assertFalse((folder/'output.txt').exists())
        self.assertEqual(self.call_count(), 4)  # Two cases, two attempts each.
        with patch('builtins.print'):
            self.main('run', '--run-id', 'r2')
        self.assertTrue((folder/'output.txt').exists())
        with patch.dict(os.environ, {'FAKE_BAD_JUDGE': '1'}), patch('builtins.print'):
            self.main('run', '--run-id', 'r3', '--suite', 'interview', '--config', 'new', '--trials', '1')
        judgment = self.evals/'runs/r3/cells/interview/booking/new/t1/judge-fake.json'
        self.assertFalse(json.loads(judgment.read_text())['valid'])
        with patch('builtins.print'):
            self.main('run', '--run-id', 'r3')
        self.assertTrue(json.loads(judgment.read_text())['valid'])

    def test_clean_codex_home_links_the_login_and_keeps_a_refreshed_one(self):
        home = self.base/'codex'
        home.mkdir()
        (home/'auth.json').write_text('old token')
        probe = textwrap.dedent('''
            import os, pathlib, sys
            auth = pathlib.Path(os.environ['CODEX_HOME'])/'auth.json'
            print(os.environ['CODEX_HOME'], auth.is_symlink(), auth.read_text())
            if len(sys.argv) > 1:
                auth.unlink()
                auth.write_text('new token')
        ''')
        with patch.dict(os.environ, {'CODEX_HOME': str(home)}):
            text, meta = eval_bench.run_agent({'argv': [sys.executable, '-c', probe], 'clean_codex_home': True}, '', 30)
            self.assertNotIn(str(home), text)
            self.assertTrue(text.endswith('True old token'))
            self.assertNotIn('login_refreshed', meta)
            text, meta = eval_bench.run_agent({'argv': [sys.executable, '-c', probe, 'refresh'], 'clean_codex_home': True}, '', 30)
        self.assertTrue(meta['login_refreshed'])
        self.assertEqual((home/'auth.json').read_text(), 'new token')

    def test_temp_home_hides_the_user_home(self):
        probe = 'import os; print(os.environ["HOME"])'
        text, _ = eval_bench.run_agent({'argv': [sys.executable, '-c', probe], 'temp_home': True}, '', 30)
        self.assertNotEqual(text, os.environ['HOME'])
        self.assertIn('stip-bench-', text)


    def test_home_links_bring_only_the_listed_login_into_the_temp_home(self):
        real_home = self.base/'real-home'
        (real_home/'.local/share/tool').mkdir(parents=True)
        (real_home/'.local/share/tool/credentials.toml').write_text('old token')
        (real_home/'.claude').mkdir()
        (real_home/'.claude/CLAUDE.md').write_text('private instructions')
        probe = textwrap.dedent('''
            import os, pathlib, sys
            home = pathlib.Path(os.environ['HOME'])
            login = home/'.local/share/tool/credentials.toml'
            print((home/'.claude/CLAUDE.md').exists(), login.is_symlink(), login.read_text())
            if len(sys.argv) > 1:
                login.unlink(); login.write_text('new token')
        ''')
        runner = {'argv': [sys.executable, '-c', probe], 'temp_home': True,
                  'home_links': ['.local/share/tool/credentials.toml']}
        with patch.object(Path, 'home', return_value=real_home):
            text, meta = eval_bench.run_agent(runner, '', 30)
            self.assertEqual(text, 'False True old token')
            self.assertNotIn('login_refreshed', meta)
            text, meta = eval_bench.run_agent({**runner, 'argv': runner['argv'] + ['refresh']}, '', 30)
        self.assertTrue(meta['login_refreshed'])
        self.assertEqual((real_home/'.local/share/tool/credentials.toml').read_text(), 'new token')


if __name__ == '__main__':
    unittest.main()
