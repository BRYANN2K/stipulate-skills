"""Acceptance tests for cockpit-pr-narrow: one column on the PR screen under 100 columns, and a review note without a verdict.

The cockpit is built once, then run with `--once --keys` against a fake engine that prints a fixed `status --json`
and logs every other command it is asked to run.
"""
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
    with open(here / "calls.jsonl", "a") as f:
        f.write(json.dumps(sys.argv[1:]) + "\\n")
    print("done")
"""
SCENARIOS = ["A run writes start and end lines", "events --spec prints only its lines",
             "events --follow shows new lines", "Failure case: a torn last line is skipped",
             "docs explain the line format"]
TITLE1 = "Every state change appends one line"


def spec(states: list[str], **over) -> dict:
    checks = [{"n": i, "scenario": s, "state": st, "note": "", "at": None if st == "untried" else "2026-12-20T10:00:00"}
              for i, (s, st) in enumerate(zip(SCENARIOS, states), 1)]
    s = {"id": "alpha", "title": "The engine's event stream", "status": "pr", "glyph": "◆", "label": "PR",
         "colour": "cyan", "stage": 3, "attempts": 1, "max_attempts": 6, "passing": 2, "total": 2, "cost": 2.56,
         "elapsed": 1680.0, "diff_lines": 517, "pr": "https://github.com/o/lab/pull/8", "pr_label": "#8",
         "detail": "#8 proven", "proven": True, "question": None, "error": None, "findings": "no finding",
         "live": {}, "warning": "", "decisions": [], "review": {"verdict": "ok", "findings": []}, "inputs": [],
         "history": [], "branch": "bot/alpha", "tokens": {"in": 612000, "out": 41000, "cache": 498000},
         "criteria": [{"id": "AC-1", "text": "When a state changes, the system shall append one line.", "ok": True,
                       "known": True, "title": TITLE1, "steps": [], "expect": [], "tests": []},
                      {"id": "AC-2", "text": "When a run starts, the system shall write a start line.", "ok": True,
                       "known": True, "title": "A run writes a start and an end line", "steps": [], "expect": [],
                       "tests": []}],
         "try": {"command": "python3 .stip/stip.py events --follow", "scenarios": SCENARIOS[:len(states)],
                 "checks": checks, "last_try": None},
         "ci": {"state": "none", "checks": []}, "contract_path": "", "tests_path": ""}
    s.update(over)
    return s


@unittest.skipUnless(shutil.which("go"), "Go is needed to build the cockpit")
class CockpitPrNarrowTest(unittest.TestCase):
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

    def frame(self, keys: str, s: dict, width: int) -> tuple[str, list[list[str]]]:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / ".stip").mkdir()
            (root / ".stip" / "config.json").write_text(json.dumps({"base": "dev"}))
            engine = root / "fake_engine.py"
            engine.write_text(FAKE_ENGINE)
            model = {"schema_version": 1, "engine": "3.0.0-preview", "at": "2026-12-20T10:00:00", "project": "lab",
                     "root": str(root), "base": "dev", "run": {"state": "idle", "label": "no run yet"},
                     "specs": [s], "drafts": [],
                     "needs_you": [{"kind": "review", "id": "alpha", "text": "#8 · 2/2 AC · review ok",
                                    "commands": ["accept alpha"]}],
                     "progress": 1.0, "merged_progress": 0.0, "passing": 2, "total": 2, "merged": 0, "count": 1,
                     "cost": 2.56, "tokens": {"in": 612000, "out": 41000, "cache": 498000}, "groups": [], "events": []}
            (root / "status.json").write_text(json.dumps(model))
            p = subprocess.run([str(self.bin), "--root", str(root), "--engine", str(engine), "--python",
                                sys.executable, "--once", "--width", str(width), "--height", "60", "--keys", keys],
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr)
            log = root / "calls.jsonl"
            calls = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
            return ANSI.sub("", p.stdout), calls

    @staticmethod
    def line_of(screen: str, text: str) -> int:
        return next((i for i, x in enumerate(screen.splitlines()) if text in x), -1)

    MIXED = ["ok", "untried", "untried", "untried", "untried"]

    def test_ac1_one_column_under_100_columns(self):
        screen, _ = self.frame("p", spec(self.MIXED), 80)
        try_it, proven = self.line_of(screen, "TRY IT"), self.line_of(screen, "PROVEN BY THE ENGINE")
        self.assertTrue(0 <= try_it < proven, f"TRY IT is not above PROVEN BY THE ENGINE:\n{screen}")
        ac1 = next((x for x in screen.splitlines() if "AC-1" in x), "")
        self.assertIn(TITLE1, ac1, f"AC-1's title is cut:\n{screen}")

    def test_ac2_the_keys_work_in_one_column(self):
        _, calls = self.frame("p,space", spec(self.MIXED), 80)
        self.assertIn(["try", "alpha", "--ok", "1"], calls)
        _, calls = self.frame("p,down,x,broken,enter", spec(self.MIXED), 80)
        self.assertIn(["try", "alpha", "--failed", "2", "--note", "broken"], calls)
        _, calls = self.frame("p,m", spec(["ok"] * 5), 80)
        self.assertIn(["accept", "alpha"], calls)

    def test_ac3_a_note_without_a_verdict(self):
        s = spec(self.MIXED, review={"verdict": "", "findings": [], "note": "the reviewer timed out"})
        screen, _ = self.frame("p", s, 150)
        self.assertIn("the reviewer timed out", screen)

    def test_ac4_two_columns_from_100_columns(self):
        screen, _ = self.frame("p", spec(self.MIXED), 150)
        line = next((x for x in screen.splitlines() if "PROVEN BY THE ENGINE" in x), "")
        self.assertIn("TRY IT", line, screen)


if __name__ == "__main__":
    unittest.main()
