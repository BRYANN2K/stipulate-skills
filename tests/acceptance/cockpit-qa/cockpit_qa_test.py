"""Acceptance tests for cockpit-qa: a spec's QA results on the PR screen, and the merge prompt after a failed QA.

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
EVIDENCE = {"head": HEAD, "acceptance": {"cmd": "python3 -m unittest", "code": 0}, "check": {"cmd": "make check", "code": 0},
            "docs": [{"path": "docs/stip3.md", "ok": True}]}


def qa(state: str, passed=3, failed=0, blocked=1, reason="", recipe="qa/scenarios") -> dict:
    return {"recipe": recipe, "state": state, "passed": passed, "failed": failed, "blocked": blocked, "runs": 1,
            "report": f".stip/state/alpha/qa/runs/run-1/report.md", "reason": reason}


def spec(checks=("ok", "ok"), **more) -> dict:
    scenarios = [f"scenario {i + 1}" for i in range(len(checks))]
    s = {"id": "alpha", "title": "The engine's event stream", "status": "pr", "glyph": "◆", "label": "PR",
         "colour": "cyan", "stage": 3, "attempts": 1, "max_attempts": 6, "passing": 1, "total": 1, "cost": 2.56,
         "elapsed": 1680.0, "diff_lines": 120, "pr": "https://github.com/o/lab/pull/8", "pr_label": "#8",
         "detail": "#8 proven", "proven": True, "question": None, "error": None, "findings": "no finding",
         "live": {}, "warning": "", "decisions": [], "review": {"verdict": "ok", "findings": []}, "inputs": [],
         "history": [], "branch": "bot/alpha", "tokens": {"in": 1000, "out": 100, "cache": 0},
         "criteria": [{"id": "AC-1", "text": "When X, the system shall Y.", "ok": True, "known": True,
                       "title": "X gives Y", "steps": [], "expect": [], "tests": []}],
         "try": {"command": "make try", "scenarios": scenarios,
                 "checks": [{"n": i + 1, "scenario": sc, "state": st, "note": "", "at": "2026-12-20T10:00:00"}
                            for i, (sc, st) in enumerate(zip(scenarios, checks))], "last_try": None},
         "ci": {"state": "pass", "checks": []}, "contract_path": "", "tests_path": ""}
    s.update(more)
    return s


@unittest.skipUnless(shutil.which("go"), "Go is needed to build the cockpit")
class CockpitQaTest(unittest.TestCase):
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

    def frame(self, keys: str, s: dict, width: int = 150) -> tuple[str, list[list[str]]]:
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
                     "cost": 2.56, "tokens": {"in": 1000, "out": 100, "cache": 0}, "groups": [], "events": []}
            (root / "status.json").write_text(json.dumps(model))
            p = subprocess.run([str(self.bin), "--root", str(root), "--engine", str(engine), "--python",
                                sys.executable, "--once", "--width", str(width), "--height", "60", "--keys", keys],
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr)
            log = root / "calls.jsonl"
            calls = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
            return ANSI.sub("", p.stdout), calls

    def evidence_block(self, screen: str) -> str:
        start = screen.find("EVIDENCE")
        self.assertGreaterEqual(start, 0, screen)
        end = screen.find("a fresh reviewer", start)
        return screen[start:end if end > 0 else None]

    def test_ac1_a_passed_recipe(self):
        screen, _ = self.frame("p", spec(evidence=EVIDENCE, qa=[qa("passed")]))
        block = self.evidence_block(screen)
        self.assertRegex(block, r"✓ QA qa/scenarios passed · 3 passed · 0 failed · 1 blocked")
        self.assertLess(block.find("docs/stip3.md"), block.find("QA qa/scenarios"))

    def test_ac2_failed_unavailable_and_error(self):
        screen, _ = self.frame("p", spec(evidence=EVIDENCE, qa=[
            qa("failed", passed=1, failed=1, blocked=1),
            qa("unavailable", passed=0, blocked=0, reason="burner not found", recipe="qa/a11y"),
            qa("error", passed=0, blocked=0, reason="sbx: not logged in", recipe="ux/persona-walkthrough")]))
        block = self.evidence_block(screen)
        self.assertRegex(block, r"✗ QA qa/scenarios failed · 1 passed · 1 failed · 1 blocked")
        self.assertRegex(block, r"· QA qa/a11y unavailable · burner not found")
        self.assertRegex(block, r"· QA ux/persona-walkthrough error · sbx: not logged in")

    def test_ac3_qa_without_evidence(self):
        screen, _ = self.frame("p", spec(qa=[qa("passed")]))
        block = self.evidence_block(screen)
        self.assertIn("QA qa/scenarios passed", block)

    def test_ac4_merge_asks_a_reason_after_a_failed_qa(self):
        screen, calls = self.frame("p,m", spec(evidence=EVIDENCE, qa=[qa("failed", passed=1, failed=1)]))
        self.assertFalse([c for c in calls if c[:1] == ["accept"]], "no accept without a reason")
        self.assertIn("QA failed: qa/scenarios", screen)
        _, calls = self.frame("p,m,checked by hand,enter", spec(evidence=EVIDENCE, qa=[qa("failed", passed=1, failed=1)]))
        self.assertIn(["accept", "alpha", "--reason", "checked by hand"], calls)
        _, calls = self.frame("p,m", spec(evidence=EVIDENCE, qa=[qa("passed")]))
        self.assertIn(["accept", "alpha"], calls)

    def test_ac5_no_qa_keeps_the_block(self):
        screen, _ = self.frame("p", spec(evidence=EVIDENCE))
        self.assertNotIn("QA ", self.evidence_block(screen))

    def test_ac6_design_md_describes_the_qa_lines(self):
        design = (ROOT / "DESIGN.md").read_text()
        self.assertIn("QA <recipe>", design)
        self.assertIn("QA failed:", design)


if __name__ == "__main__":
    unittest.main()
