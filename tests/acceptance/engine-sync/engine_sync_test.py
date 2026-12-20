"""Acceptance tests for engine-sync: build_skills.py keeps .stip/stip.py and .stip/stip_tui.py in step with scripts/."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def repo_root() -> Path:
    """The repository holding this test: drafts live in .stip/drafts/<id>/tests/, builds copy the tests to tests/acceptance/<id>/."""
    for parent in Path(__file__).resolve().parents:
        if (parent / ".stip" / "config.json").is_file():
            return parent
    raise AssertionError(f"no repository with .stip/config.json above {__file__}")


ROOT = repo_root()


class EngineSyncTest(unittest.TestCase):
    """build_skills.py works on the tree above its own folder, so it runs here on a throwaway copy of that tree."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tree = Path(self._tmp.name) / "repo"
        for part in ("scripts", "skills", "extensions", "docs", "packages/opencode/assets",
                     "packages/claude-code/assets"):
            src = ROOT / part
            if part in ("scripts", "skills", "extensions"):
                shutil.copytree(src, self.tree / part, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            elif part == "docs":
                (self.tree / "docs").mkdir(parents=True)
                shutil.copy2(src / "orchestration.md", self.tree / "docs" / "orchestration.md")
            else:
                (self.tree / part).mkdir(parents=True)
        (self.tree / ".stip").mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def build(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(self.tree / "scripts" / "build_skills.py"), *args],
                              capture_output=True, text=True, timeout=120)

    def test_ac1_a_drifted_engine_fails_the_check(self):
        self.assertEqual(self.build().returncode, 0)
        for name in ("stip.py", "stip_tui.py"):
            self.assertEqual(self.build().returncode, 0)
            installed = self.tree / ".stip" / name
            self.assertTrue(installed.is_file(), f".stip/{name} was not generated")
            installed.write_text(installed.read_text() + "\n# edited by hand\n")
            p = self.build("--check")
            self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
            self.assertIn(f".stip/{name}", p.stdout + p.stderr)

    def test_ac2_generating_refreshes_the_installed_engine(self):
        (self.tree / ".stip" / "stip.py").write_text("# an old engine\n")
        self.assertEqual(self.build().returncode, 0)
        for name in ("stip.py", "stip_tui.py"):
            self.assertEqual((self.tree / ".stip" / name).read_bytes(), (self.tree / "scripts" / name).read_bytes())
        p = self.build("--check")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_ac3_no_stip_folder_nothing_installed(self):
        shutil.rmtree(self.tree / ".stip")
        self.assertEqual(self.build().returncode, 0)
        self.assertFalse((self.tree / ".stip").exists(), "build_skills.py created .stip/")
        p = self.build("--check")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn(".stip/", p.stdout + p.stderr)

    def test_ac4_contributing_says_it(self):
        text = (ROOT / "CONTRIBUTING.md").read_text()
        self.assertRegex(text, r"build_skills\.py[\s\S]{0,400}\.stip/|\.stip/[\s\S]{0,400}build_skills\.py")


if __name__ == "__main__":
    unittest.main()
