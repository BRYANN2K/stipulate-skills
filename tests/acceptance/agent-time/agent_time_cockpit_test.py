"""Acceptance tests for agent-time, cockpit side: the home's COST row shows the agents' time and the total time."""
import json
import re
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
COCKPIT = ROOT / "packages" / "cockpit"
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
FAKE_ENGINE = """import json, sys
from pathlib import Path
here = Path(__file__).parent
if sys.argv[1:] == ["status", "--json"]:
    print((here / "status.json").read_text())
else:
    print("done")
"""


def spec(**over) -> dict:
    s = {"id": "alpha", "title": "answer alpha", "status": "pr", "glyph": "◆", "label": "PR", "colour": "cyan",
         "stage": 3, "attempts": 1, "max_attempts": 6, "passing": 1, "total": 1, "cost": 2.56, "elapsed": 1680.0,
         "diff_lines": 517, "pr": "https://github.com/o/lab/pull/8", "pr_label": "#8", "detail": "#8 proven",
         "proven": True, "question": None, "error": None, "findings": "no finding", "live": {}, "warning": "",
         "decisions": [], "review": {"verdict": "ok", "findings": []}, "inputs": [], "history": [],
         "tokens": {"in": 612000, "out": 41000, "cache": 498000},
         "criteria": [{"id": "AC-1", "text": "When asked, the system shall return 42.", "ok": True, "known": True,
                       "title": "It returns 42", "steps": [], "expect": [], "tests": []}],
         "try": {"command": "", "scenarios": [], "checks": [], "last_try": None},
         "ci": {"state": "none", "checks": []}}
    s.update(over)
    return s


def model(s: dict) -> dict:
    return {"schema_version": 1, "engine": "3.0.0-preview", "at": "2026-12-20T10:00:00", "project": "lab",
            "root": "/tmp/lab", "base": "dev", "run": {"state": "idle", "label": "no run yet", "running": []},
            "specs": [s], "drafts": [],
            "needs_you": [{"kind": "review", "id": "alpha", "text": "#8 · 1/1 AC · review ok", "commands": ["accept alpha"]}],
            "progress": 1.0, "merged_progress": 0.0, "passing": 1, "total": 1, "merged": 0, "count": 1, "cost": 2.56,
            "tokens": {"in": 612000, "out": 41000, "cache": 498000}, "groups": [], "events": []}


@unittest.skipUnless(shutil.which("go"), "Go is needed to build the cockpit")
class AgentTimeCockpitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.bin = Path(cls.tmp.name) / "stip-cockpit"
        p = subprocess.run(["go", "build", "-o", str(cls.bin), "./cmd/stip-cockpit"], cwd=COCKPIT,
                           capture_output=True, text=True, timeout=600)
        if p.returncode != 0:
            raise AssertionError(f"go build failed:\n{p.stderr}")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def cost_row(self, s: dict) -> str:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / ".stip").mkdir()
            (root / ".stip" / "config.json").write_text(json.dumps({"base": "dev"}))
            engine = root / "fake_engine.py"
            engine.write_text(FAKE_ENGINE)
            (root / "status.json").write_text(json.dumps(model(s)))
            p = subprocess.run([str(self.bin), "--root", str(root), "--engine", str(engine), "--python", sys.executable,
                                "--once", "--width", "150", "--height", "44"], capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr)
            screen = ANSI.sub("", p.stdout)
            row = next((x for x in screen.splitlines() if re.search(r"(^|[\s│])COST\s{2,}\S", x)), "")
            self.assertTrue(row, screen)
            return row

    def test_ac3_the_home_shows_both_times(self):
        row = self.cost_row(spec(time={"agents": 1260.0, "total": 2280.0}))
        self.assertRegex(row, r"\$2\.56 · try 1/6 · agents 21 min · total 38 min")
        row = self.cost_row(spec(time={"agents": 2460.0, "total": 3900.0}))
        self.assertIn("agents 41 min · total 1 h 05 min", row)

    def test_ac3_an_older_engine_keeps_the_row(self):
        row = self.cost_row(spec())
        self.assertIn("try 1/6 · 28 min", row)
        self.assertNotIn("agents", row)


if __name__ == "__main__":
    unittest.main()
