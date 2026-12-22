import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT/'scripts/scan_project.py'
sys.path.insert(0, str(ROOT/'scripts'))
import scan_project

SECRET = 'fixture-secret-value-never-printed'


class ScanProjectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.root = self.base/'project with spaces'
        self.root.mkdir()
        # Keep Git from discovering a repository above the fixture.
        env = patch.dict(os.environ, {'GIT_CEILING_DIRECTORIES': str(self.base)})
        env.start()
        self.addCleanup(env.stop)

    def write(self, files):
        for rel, text in files.items():
            path = self.root/rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

    def git(self, *args):
        result = subprocess.run(['git', '-C', str(self.root), *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def commit_all(self):
        self.git('-c', 'init.defaultBranch=main', 'init', '-q')
        self.git('config', 'user.email', 'fixture@example.invalid')
        self.git('config', 'user.name', 'Scan Fixture')
        self.git('config', 'commit.gpgsign', 'false')
        # its background run takes a lock file in .git, which test_scan_is_read_only would read as the scan's
        self.git('config', 'maintenance.auto', 'false')
        self.git('add', '-A')
        self.git('commit', '-qm', 'initial')

    def cli(self, *args, root=None, ok=True):
        result = subprocess.run([sys.executable, str(SCRIPT), '--root', str(root or self.root), *args],
                                capture_output=True, text=True, cwd=self.base)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result.stdout if ok else result.stderr

    def scan(self, *args, root=None):
        return json.loads(self.cli(*args, root=root))

    def node_project(self):
        self.write({
            'package.json': json.dumps({
                'name': 'web', 'packageManager': 'pnpm@9.0.0',
                'scripts': {'test': 'vitest', 'pretest': 'echo', 'build': 'next build', 'lint': 'eslint .',
                            'dev': 'next dev', 'start': 'next start', 'deploy': 'fly deploy'},
                'dependencies': {'next': '15.0.0', 'react': '19.0.0'},
                'devDependencies': {'eslint': '9.0.0'}}),
            'pnpm-lock.yaml': 'lockfileVersion: 9\n',
            '.github/workflows/ci.yml': 'on: push\n',
            'Dockerfile': 'FROM node:22\n',
            'fly.toml': 'app = "web"\n',
            'eslint.config.js': 'export default []\n',
            'Makefile': '.PHONY: test\ntest:\n\tpnpm test\nmain.o: main.c\n\tcc -c main.c\nCC := gcc\n',
            'README.md': '# Web\n\nRun the app.\n',
            'src/app.ts': 'export const app = 1\n',
            'src/app.test.ts': 'test("app", () => {})\n',
        })
        self.commit_all()

    def test_node_project_with_ci_and_deploy(self):
        self.node_project()
        result = self.scan()
        manifests = {m['path']: m for m in result['manifests']}
        self.assertEqual(manifests['package.json'], {
            'path': 'package.json', 'kind': 'node', 'dependencies': 3,
            'scripts': ['build', 'deploy', 'dev', 'lint', 'pretest', 'start', 'test']})
        self.assertEqual(manifests['Makefile']['scripts'], ['test'])
        self.assertEqual(result['frameworks'], [{'name': 'next', 'source': 'package.json'},
                                                {'name': 'react', 'source': 'package.json'}])
        commands = {(c['kind'], c['command'], c['basis']) for c in result['commands']}
        self.assertTrue({('test', 'pnpm run test', 'script'), ('build', 'pnpm run build', 'script'),
                         ('lint', 'pnpm run lint', 'script'), ('dev', 'pnpm run dev', 'script'),
                         ('start', 'pnpm run start', 'script'), ('test', 'make test', 'target')} <= commands)
        self.assertFalse({c for c in commands if 'pretest' in c[1] or 'deploy' in c[1]})
        self.assertEqual(result['ci'], [{'path': '.github/workflows/ci.yml', 'provider': 'github-actions'}])
        self.assertEqual(result['deploy'], [{'path': 'Dockerfile', 'kind': 'docker'},
                                            {'path': 'fly.toml', 'kind': 'fly'}])
        self.assertEqual(result['tests'], {'dirs': [], 'files': 1})
        self.assertIn({'tool': 'eslint', 'source': 'eslint.config.js'},
                      result['conventions']['linters_and_formatters'])
        git = result['git']
        self.assertEqual((git['is_repo'], git['branch'], git['commits'], git['contributors_count'],
                          git['dirty_files']), (True, 'main', 1, 1, 0))
        self.assertRegex(git['first_commit_date'], r'^\d{4}-\d{2}-\d{2}$')
        self.assertRegex(result['docs'][0]['last_commit_date'], r'^\d{4}-\d{2}-\d{2}$')
        self.assertIn({'language': 'TypeScript', 'files': 2}, result['languages'])

    def test_python_project_and_toml_fallback(self):
        self.write({
            'pyproject.toml': (
                '[project]\nname = "api"\ndependencies = [\n  "FastAPI>=0.110",\n  "uvicorn[standard]",\n]\n\n'
                '[project.optional-dependencies]\ndev = ["pytest>=8"]\n\n'
                '[project.scripts]\napi = "api.main:run"\n\n'
                '[tool.poe.tasks]\nlint = "ruff check ."\n\n[tool.ruff]\nline-length = 100\n'),
            'requirements-dev.txt': '# tools\nflask==3.0 ; python_version > "3.8"\n-r base.txt\n',
            'api/main.py': 'def run():\n    pass\n',
            'tests/test_main.py': 'def test_run():\n    pass\n',
            'tests/conftest.py': '',
        })
        result = self.scan()
        manifests = {m['path']: m for m in result['manifests']}
        self.assertEqual(manifests['pyproject.toml'], {'path': 'pyproject.toml', 'kind': 'python',
                                                       'scripts': ['api', 'lint'], 'dependencies': 3})
        self.assertEqual(manifests['requirements-dev.txt']['dependencies'], 1)
        self.assertEqual(result['frameworks'], [{'name': 'fastapi', 'source': 'pyproject.toml'},
                                                {'name': 'flask', 'source': 'requirements-dev.txt'}])
        commands = {(c['kind'], c['command'], c['basis']) for c in result['commands']}
        self.assertEqual(commands, {('test', 'pytest', 'convention'), ('lint', 'poe lint', 'script')})
        self.assertEqual(result['tests'], {'dirs': ['tests'], 'files': 1})
        self.assertEqual(result['conventions']['linters_and_formatters'],
                         [{'tool': 'ruff', 'source': 'pyproject.toml'}])
        # Python 3.10 has no tomllib: the light parser must find the same facts.
        with patch.object(scan_project, 'tomllib', None):
            fallback = scan_project.scan(self.root)
        for key in ('manifests', 'frameworks', 'commands', 'conventions'):
            self.assertEqual(fallback[key], result[key], key)
        self.assertTrue(any('fallback' in limit for limit in fallback['limits']))

    def test_doc_kinds_and_word_counts(self):
        self.write({
            'README.md': 'one two three\n', 'CONTRIBUTING.md': 'Contribute.\n', 'CHANGELOG.md': '## 1.0\n',
            'LICENSE': 'Apache License\n', 'SECURITY.md': 'Report.\n', 'CODE_OF_CONDUCT.md': 'Be kind.\n',
            'AGENTS.md': 'Agent rules.\n', 'CLAUDE.md': '@AGENTS.md\n', 'docs/architecture.md': 'Layers.\n',
            'docs/adr/0001-record-decisions.md': 'Context.\n', 'docs/guide.md': 'Guide text here.\n',
            '.github/copilot-instructions.md': 'Rules.\n', 'src/README.md': 'Out of scope.\n',
            'notes.txt': 'Not a doc.\n',
        })
        result = self.scan()
        kinds = {d['path']: d['kind'] for d in result['docs']}
        self.assertEqual(kinds, {
            '.github/copilot-instructions.md': 'agents', 'AGENTS.md': 'agents', 'CHANGELOG.md': 'changelog',
            'CLAUDE.md': 'agents', 'CODE_OF_CONDUCT.md': 'code-of-conduct', 'CONTRIBUTING.md': 'contributing',
            'LICENSE': 'license', 'README.md': 'readme', 'SECURITY.md': 'security',
            'docs/adr/0001-record-decisions.md': 'adr', 'docs/architecture.md': 'architecture',
            'docs/guide.md': 'other'})
        words = {d['path']: d['words'] for d in result['docs']}
        self.assertEqual((words['README.md'], words['docs/guide.md'], words['CLAUDE.md']), (3, 3, 1))
        self.assertNotIn('last_commit_date', result['docs'][0])
        self.assertEqual((result['conventions']['docs_dir'], result['conventions']['adr_dir']),
                         ('docs', 'docs/adr'))

    def test_doc_drift_flags_broken_links_and_missing_paths_only(self):
        guide = [
            '# Guide',
            'See [the readme](../README.md) and [setup](setup.md#install).',
            'A [broken link](missing/page.md) and an [anchor](#guide).',
            'Visit [the site](https://example.com/missing.md) or <https://example.com/x.md>.',
            'Read `src/present.py`, then `src/absent.py:12` and `./scripts/nothere.sh`.',
            'Ignore `npm install`, `node_modules/pkg/index.js`, `github.com/org/repo/main.go`, `Views/Home.swift`.',
            '[ref]: ../missing-ref.md',
            '```',
            '[fenced](fenced-missing.md) `src/fenced.py`',
            '```',
        ]
        self.write({'README.md': 'Readme.\n', 'docs/setup.md': 'Setup.\n', 'src/present.py': '',
                    'app/Views/Home.swift': '',
                    'docs/guide.md': '\n'.join(guide) + '\n'})
        drift = self.scan()['doc_drift']
        found = {(e['doc'], e['line'], e['issue'], e['target']) for e in drift['entries']}
        self.assertEqual(found, {
            ('docs/guide.md', 3, 'broken-link', 'missing/page.md'),
            ('docs/guide.md', 5, 'missing-path', 'src/absent.py'),
            ('docs/guide.md', 5, 'missing-path', './scripts/nothere.sh'),
            ('docs/guide.md', 7, 'broken-link', '../missing-ref.md')})
        self.assertEqual((drift['total'], drift['truncated']), (4, False))

    def test_drift_entries_are_bounded(self):
        self.write({'docs/many.md': ''.join(f'[x](missing-{n}.md)\n' for n in range(250))})
        drift = self.scan()['doc_drift']
        self.assertEqual((len(drift['entries']), drift['total'], drift['truncated']), (200, 250, True))

    def test_tracked_env_is_a_risk_and_secrets_never_appear(self):
        self.write({'.env': f'API_KEY={SECRET}\n', '.env.example': 'API_KEY=\n',
                    '.env.local': f'TOKEN={SECRET}\n', '.gitignore': '.env.local\n', 'README.md': 'App.\n'})
        self.commit_all()
        self.write({'config/.env.staging': f'TOKEN={SECRET}\n'})
        result = self.scan()
        self.assertEqual(result['env'], {'examples': ['.env.example'], 'tracked_env_files': ['.env'],
                                         'untracked_env_files': ['.env.local', 'config/.env.staging']})
        markdown = self.cli('--format', 'markdown')
        self.assertIn('**Risk:** Git tracks env files: `.env`', markdown)
        for output in (self.cli(), markdown):
            self.assertNotIn(SECRET, output)
        with patch('builtins.open', wraps=open) as opened:
            scan_project.scan(self.root)
        self.assertFalse([c for c in opened.call_args_list if Path(c.args[0]).name.startswith('.env')])

    def test_non_git_directory_skips_git_and_dependency_folders(self):
        self.write({'package.json': '{"scripts": {"test": "node --test"}}', 'README.md': 'Readme.\n',
                    'node_modules/dep/package.json': '{"dependencies": {"react": "19"}}',
                    'node_modules/dep/index.js': '', 'dist/bundle.js': '', '.venv/lib/site.py': ''})
        result = self.scan()
        self.assertEqual(result['git'], {'is_repo': False})
        self.assertEqual(result['size']['files'], 2)
        self.assertEqual([m['path'] for m in result['manifests']], ['package.json'])
        self.assertEqual(result['frameworks'], [])
        self.assertEqual(result['commands'][0]['command'], 'npm run test')
        self.assertNotIn('last_commit_date', result['docs'][0])
        self.assertTrue(any('No Git work tree' in limit for limit in result['limits']))

    def test_subdirectory_of_a_repository_uses_relative_paths(self):
        self.write({'app/README.md': 'App readme.\n', 'app/package.json': '{}', 'other/notes.md': 'x\n'})
        self.commit_all()
        result = self.scan(root=self.root/'app')
        self.assertEqual(result['size']['files'], 2)
        self.assertEqual(result['docs'][0]['path'], 'README.md')
        self.assertRegex(result['docs'][0]['last_commit_date'], r'^\d{4}-\d{2}-\d{2}$')

    def test_output_is_deterministic(self):
        self.node_project()
        self.write({'docs/guide.md': 'See [missing](nowhere.md).\n', '.env': f'KEY={SECRET}\n'})
        for fmt in ('json', 'markdown'):
            self.assertEqual(self.cli('--format', fmt), self.cli('--format', fmt), fmt)

    def test_file_bound_sets_truncated(self):
        self.write({f'file{n}.txt': 'x\n' for n in range(5)})
        for with_git in (False, True):
            if with_git:
                self.commit_all()
            result = self.scan('--max-files', '3')
            self.assertEqual((result['size']['files'], result['size']['truncated']), (3, True), with_git)
            self.assertTrue(any('first 3 files' in limit for limit in result['limits']))
        self.assertFalse(self.scan()['size']['truncated'])

    def test_reported_lists_are_capped(self):
        self.write({f'.github/workflows/job{n}.yml': 'on: push\n' for n in range(3)})
        with patch.object(scan_project, 'MAX_ITEMS', 2):
            result = scan_project.scan(self.root)
        self.assertEqual([c['path'] for c in result['ci']],
                         ['.github/workflows/job0.yml', '.github/workflows/job1.yml'])
        self.assertEqual(result['size']['capped_lists'], ['ci'])

    def test_markdown_rendering(self):
        self.node_project()
        markdown = self.cli('--format', 'markdown')
        lines = markdown.splitlines()
        self.assertEqual(lines[0], '# Project scan')
        for heading in ('## Repository', '## Stack', '## Commands (detected, not run)', '## Delivery',
                        '## Environment (names only, contents never read)', '## Docs', '## Workflow',
                        '## Limits'):
            self.assertIn(heading, lines)
        self.assertIn('- test: `pnpm run test` (script, `package.json`).', lines)
        self.assertIn('- Deploy: `Dockerfile` (docker), `fly.toml` (fly).', lines)
        self.assertLessEqual(len(lines), 60)

    def test_no_absolute_path_or_identity_in_output(self):
        self.node_project()
        self.write({'docs/guide.md': f'See [missing]({self.root}/x.md) and `{self.root}/y.py`.\n'})
        data = self.scan()

        def strings(value):
            if isinstance(value, dict):
                for key, item in value.items():
                    yield key
                    yield from strings(item)
            elif isinstance(value, list):
                for item in value:
                    yield from strings(item)
            elif isinstance(value, str):
                yield value
        self.assertFalse([s for s in strings(data) if s.startswith('/') or str(self.base) in s])
        for output in (self.cli(), self.cli('--format', 'markdown')):
            for private in (str(self.base), self.temp.name, 'fixture@example.invalid', 'Scan Fixture'):
                self.assertNotIn(private, output)
            self.assertFalse(re.search(r'(?<![\w.])/(?:Users|home|private|var|tmp)/', output))

    def test_scan_is_read_only(self):
        self.node_project()
        self.write({'untracked.md': 'New.\n'})

        def snapshot():
            return {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        before = snapshot()
        self.cli()
        self.cli('--format', 'markdown')
        self.assertEqual(snapshot(), before)

    def test_missing_root_fails_without_output(self):
        error = self.cli(root=self.base/'absent', ok=False)
        self.assertEqual(json.loads(error), {'error': 'Use an existing project directory.'})


if __name__ == '__main__':
    unittest.main()
