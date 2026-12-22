import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class InstallTests(unittest.TestCase):
    """scripts/install.py: the installer for a machine without Node.js."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.dest = self.base / 'installed'

    def install(self, *args, ok=True):
        p = subprocess.run([sys.executable, str(ROOT / 'scripts/install.py'), '--destination', str(self.dest), *args],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode == 0, ok, p.stderr)
        return json.loads(p.stdout) if ok else p.stderr

    def test_install_set_a_project_up_update_uninstall(self):
        self.assertEqual(self.install()['skills'], ['stip-build', 'stip-define'])
        project = self.base / 'project'
        subprocess.run(['git', 'init', '-q', str(project)], check=True)
        engine = self.dest / 'stip-define/scripts/stip.py'
        p = subprocess.run([sys.executable, str(engine), 'init'], cwd=project, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        for name in ('config.json', 'stip.py', 'stip_tui.py'):
            self.assertTrue((project / '.stip' / name).is_file(), name)
        self.install()
        self.install('--uninstall')
        self.assertEqual(list(self.dest.glob('stip-*')), [])

    def test_a_foreign_directory_is_preserved(self):
        p = self.dest / 'stip-build'
        p.mkdir(parents=True)
        (p / 'custom').write_text('keep')
        self.install(ok=False)
        self.assertEqual((p / 'custom').read_text(), 'keep')
        self.assertFalse((self.dest / 'stip-define').exists())

    def test_a_modified_installation_is_preserved(self):
        self.install()
        p = self.dest / 'stip-build/SKILL.md'
        p.write_text('user changes')
        self.install('--uninstall', ok=False)
        self.assertEqual(p.read_text(), 'user changes')

    def test_a_dry_run_changes_nothing_and_the_old_preview_option_is_accepted(self):
        self.assertEqual(self.install('--dry-run'), self.install('--dry-run', '--preview'))
        self.assertFalse(self.dest.exists())


if __name__ == '__main__':
    unittest.main()
