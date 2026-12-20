"""Acceptance tests for cockpit-pr-v2: the try checklist on the PR screen, and merging with all ok or a reason.

The cockpit is built once, then run with `--once --keys` against a fake engine that prints a fixed
`status --json` and logs every other command it is asked to run.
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
COMMAND = "python3 .stip/stip.py events --follow"
SCENARIOS = ["A run writes start and end lines", "events --spec prints only its lines",
             "events --follow shows new lines", "Failure case: a torn last line is skipped",
             "docs explain the line format"]


def checks(states: list[str]) -> list[dict]:
    return [{"n": i, "scenario": s, "state": st, "note": "the next event was lost" if st == "failed" else "",
             "at": "2026-12-20T10:00:00" if st != "untried" else None}
            for i, (s, st) in enumerate(zip(SCENARIOS, states), 1)]


def spec(states: list[str]) -> dict:
    return {"id": "alpha", "title": "The engine's event stream", "status": "pr", "glyph": "◆", "label": "PR",
            "colour": "cyan", "stage": 3, "attempts": 1, "max_attempts": 6, "passing": 2, "total": 2, "cost": 2.56,
            "elapsed": 1680.0, "diff_lines": 517, "pr": "https://github.com/o/lab/pull/8", "pr_label": "#8",
            "detail": "#8 proven", "proven": True, "question": None, "error": None, "findings": "no finding",
            "live": {}, "warning": "", "decisions": [], "review": {"verdict": "ok", "findings": []}, "inputs": [],
            "history": [{"at": "2026-12-20T09:00:00", "event": "draft pr"}], "branch": "bot/alpha",
            "tokens": {"in": 612000, "out": 41000, "cache": 498000},
            "criteria": [{"id": "AC-1", "text": "When a state changes, the system shall append one line.", "ok": True,
                          "known": True, "title": "Every state change appends one line", "steps": [], "expect": [],
                          "tests": []},
                         {"id": "AC-2", "text": "When a run starts, the system shall write a start line.", "ok": True,
                          "known": True, "title": "A run writes a start and an end line", "steps": [], "expect": [],
                          "tests": []}],
            "try": {"command": COMMAND if states else "", "scenarios": SCENARIOS[:len(states)],
                    "checks": checks(states), "last_try": None},
            "ci": {"state": "none", "checks": []}, "contract_path": "", "tests_path": ""}


@unittest.skipUnless(shutil.which("go"), "Go is needed to build the cockpit")
class CockpitPrV2Test(unittest.TestCase):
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

    def frame(self, keys: str, states: list[str]) -> tuple[str, list[list[str]]]:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / ".stip").mkdir()
            (root / ".stip" / "config.json").write_text(json.dumps({"base": "dev"}))
            engine = root / "fake_engine.py"
            engine.write_text(FAKE_ENGINE)
            model = {"schema_version": 1, "engine": "3.0.0-preview", "at": "2026-12-20T10:00:00", "project": "lab",
                     "root": str(root), "base": "dev", "run": {"state": "idle", "label": "no run yet"},
                     "specs": [spec(states)], "drafts": [],
                     "needs_you": [{"kind": "review", "id": "alpha", "text": "#8 · 2/2 AC · review ok",
                                    "commands": ["accept alpha"]}],
                     "progress": 1.0, "merged_progress": 0.0, "passing": 2, "total": 2, "merged": 0, "count": 1,
                     "cost": 2.56, "tokens": {"in": 612000, "out": 41000, "cache": 498000}, "groups": [], "events": []}
            (root / "status.json").write_text(json.dumps(model))
            p = subprocess.run([str(self.bin), "--root", str(root), "--engine", str(engine), "--python",
                                sys.executable, "--once", "--width", "150", "--height", "44", "--keys", keys],
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr)
            log = root / "calls.jsonl"
            calls = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
            return ANSI.sub("", p.stdout), calls

    MIXED = ["ok", "failed", "untried", "untried", "untried"]

    def test_ac1_the_checklist(self):
        screen, _ = self.frame("p", self.MIXED)
        self.assertRegex(screen, r"TRY IT.*1/5 ok.*1 failed")
        right = screen.split("TRY IT", 1)[1]
        self.assertRegex(right, r"✓\s+A run writes start and end lines")
        self.assertRegex(right, r"✗\s+events --spec prints only its lines")
        self.assertRegex(right, r"you: the next event was lost")
        self.assertRegex(right, r"·\s+events --follow shows new lines")
        self.assertIn("$ " + COMMAND, right)
        screen, _ = self.frame("p", [])
        self.assertIn("No try scenario to check.", screen)

    def test_ac2_space_x_and_the_arrows(self):
        _, calls = self.frame("p,space", self.MIXED)
        self.assertIn(["try", "alpha", "--ok", "1"], calls)
        _, calls = self.frame("p,down,space", self.MIXED)
        self.assertIn(["try", "alpha", "--ok", "2"], calls)
        _, calls = self.frame("p,down,down,x,broken,enter", self.MIXED)
        self.assertIn(["try", "alpha", "--failed", "3", "--note", "broken"], calls)
        _, calls = self.frame("p,x,esc", self.MIXED)
        self.assertEqual(calls, [])

    def test_ac3_enter_runs_the_try(self):
        _, calls = self.frame("p,enter", self.MIXED)
        self.assertIn(["try", "alpha", "--run"], calls)

    def test_ac4_m_merges_with_all_ok_or_a_reason(self):
        _, calls = self.frame("p,m", ["ok"] * 5)
        self.assertIn(["accept", "alpha"], calls)
        _, calls = self.frame("p,m,checked on staging,enter", ["ok", "ok", "ok", "ok", "untried"])
        self.assertIn(["accept", "alpha", "--reason", "checked on staging"], calls)
        _, calls = self.frame("p,m", [])
        self.assertIn(["accept", "alpha"], calls)
        _, calls = self.frame("m,why,enter", ["ok", "ok", "ok", "ok", "untried"])
        self.assertIn(["accept", "alpha", "--reason", "why"], calls)

    def test_ac5_r_sends_it_back(self):
        _, calls = self.frame("p,r,not ready,enter", self.MIXED)
        self.assertIn(["reject", "alpha", "not ready"], calls)

    def test_ac6_crumb_and_criteria(self):
        screen, _ = self.frame("p", self.MIXED)
        crumb = screen.splitlines()[0]
        for part in ("PR #8", "517 lines", "try 1/6", "$2.56", "612k in", "41k out"):
            self.assertIn(part, crumb, screen)
        self.assertIn("PROVEN BY THE ENGINE", screen)
        self.assertRegex(screen.split("PROVEN BY THE ENGINE", 1)[1], r"AC-1\s+Every state change appends one line")

    def test_ac7_help_and_readme(self):
        screen, _ = self.frame("p", self.MIXED)
        self.assertNotRegex(screen, r"(^|[\s│])Keys([\s│]|$)")
        screen, _ = self.frame("p,h", self.MIXED)
        self.assertRegex(screen, r"(^|[\s│])Keys([\s│]|$)")
        readme = (COCKPIT / "README.md").read_text()
        for word in ("space", "--reason", "checklist"):
            self.assertIn(word, readme)


if __name__ == "__main__":
    unittest.main()
