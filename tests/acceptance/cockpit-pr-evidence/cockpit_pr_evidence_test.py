"""Acceptance tests for cockpit-pr-evidence: the engine's evidence, the reviewer's note and the decisions on the PR screen.

The cockpit is built once, then run with `--once --keys` against a fake engine that prints a fixed `status --json`.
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
HEAD = "1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b"
ACCEPTANCE = "python3 -m unittest discover -s tests/acceptance/alpha"
EVIDENCE = {"head": HEAD, "acceptance": {"cmd": ACCEPTANCE, "code": 0}, "check": {"cmd": "make check", "code": 2},
            "docs": [{"path": "docs/stip3.md", "ok": True}, {"path": "README.md", "ok": False}]}


def spec(**more) -> dict:
    s = {"id": "alpha", "title": "The engine's event stream", "status": "pr", "glyph": "◆", "label": "PR",
         "colour": "cyan", "stage": 3, "attempts": 1, "max_attempts": 6, "passing": 2, "total": 2, "cost": 2.56,
         "elapsed": 1680.0, "diff_lines": 517, "pr": "https://github.com/o/lab/pull/8", "pr_label": "#8",
         "detail": "#8 proven", "proven": True, "question": None, "error": None, "findings": "no finding",
         "live": {}, "warning": "", "decisions": [], "review": {"verdict": "ok", "findings": []}, "inputs": [],
         "history": [], "branch": "bot/alpha", "tokens": {"in": 612000, "out": 41000, "cache": 498000},
         "criteria": [{"id": "AC-1", "text": "When a state changes, the system shall append one line.", "ok": True,
                       "known": True, "title": "Every state change appends one line", "steps": [], "expect": [],
                       "tests": []}],
         "try": {"command": "", "scenarios": [], "checks": [], "last_try": None},
         "ci": {"state": "none", "checks": []}, "contract_path": "", "tests_path": ""}
    s.update(more)
    return s


@unittest.skipUnless(shutil.which("go"), "Go is needed to build the cockpit")
class CockpitPrEvidenceTest(unittest.TestCase):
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

    def frame(self, keys: str, s: dict) -> str:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / ".stip").mkdir()
            (root / ".stip" / "config.json").write_text(json.dumps({"base": "dev"}))
            engine = root / "fake_engine.py"
            engine.write_text(FAKE_ENGINE)
            model = {"schema_version": 1, "engine": "3.0.0-preview", "at": "2026-12-20T10:00:00", "project": "lab",
                     "root": str(root), "base": "dev", "run": {"state": "idle", "label": "no run yet"},
                     "specs": [s], "drafts": [],
                     "needs_you": [{"kind": "review", "id": "alpha", "text": "#8 · 1/1 AC · review ok",
                                    "commands": ["accept alpha"]}],
                     "progress": 1.0, "merged_progress": 0.0, "passing": 1, "total": 1, "merged": 0, "count": 1,
                     "cost": 2.56, "tokens": {"in": 612000, "out": 41000, "cache": 498000}, "groups": [], "events": []}
            (root / "status.json").write_text(json.dumps(model))
            p = subprocess.run([str(self.bin), "--root", str(root), "--engine", str(engine), "--python",
                                sys.executable, "--once", "--width", "150", "--height", "50", "--keys", keys],
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr)
            return ANSI.sub("", p.stdout)

    def test_ac1_the_evidence_block(self):
        screen = self.frame("p", spec(evidence=EVIDENCE))
        self.assertIn("EVIDENCE", screen)
        proven, evidence, review = (screen.find("PROVEN BY THE ENGINE"), screen.find("EVIDENCE"),
                                    screen.find("a fresh reviewer"))
        self.assertTrue(0 <= proven < evidence < review, screen)
        block = screen[evidence:review]
        self.assertIn("on " + HEAD[:10], block)
        self.assertNotIn(HEAD[:11], screen)
        self.assertRegex(block, r"✓ python3 -m unittest discover")
        self.assertRegex(block, r"→ exit 0")
        self.assertRegex(block, r"✗ make check\s+→ exit 2")
        self.assertRegex(block, r"✓ docs/stip3\.md")
        self.assertRegex(block, r"✗ README\.md missing")

    def test_ac1_a_spec_with_no_check(self):
        screen = self.frame("p", spec(evidence={**EVIDENCE, "check": None}))
        block = screen[screen.find("EVIDENCE"):screen.find("a fresh reviewer")]
        self.assertIn("· no check", block)

    def test_ac2_the_reviewers_note(self):
        screen = self.frame("p", spec(evidence=EVIDENCE, review={"verdict": "ok", "findings": [],
                                                                 "note": "two nits left as they are"}))
        self.assertIn("two nits left as they are", screen[screen.find("a fresh reviewer"):])

    def test_ac3_an_older_engine_shows_no_evidence(self):
        screen = self.frame("p", spec())
        self.assertNotIn("EVIDENCE", screen)
        self.assertIn("PROVEN BY THE ENGINE", screen)
        self.assertIn("a fresh reviewer", screen)

    def test_ac4_decisions_keep_their_why(self):
        screen = self.frame("p", spec(evidence=EVIDENCE, decisions=[
            {"decision": "The cursor starts on the first scenario", "why": "the tech lead reads top down"}]))
        decided = screen[screen.find("WHAT THE BUILDER DECIDED"):]
        self.assertIn("The cursor starts on the first scenario", decided)
        self.assertIn("the tech lead reads top down", decided)

    def test_ac5_the_help_and_the_readme(self):
        screen = self.frame("p,h", spec())  # no evidence: EVIDENCE can only come from the help
        self.assertIn("EVIDENCE", screen)
        readme = (COCKPIT / "README.md").read_text()
        self.assertIn("EVIDENCE", readme)
        self.assertIn("notes.md", readme)


if __name__ == "__main__":
    unittest.main()
