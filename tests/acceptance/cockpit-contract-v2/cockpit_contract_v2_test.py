"""Acceptance tests for cockpit-contract-v2: How it is tested, comments, revise, and the revised view as a diff.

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
OLD = "- AC-1: When a caller asks for the answer, the system shall return 42."
NEW = "- AC-1: When a caller asks for the answer, the system shall return 42, as an int."
CONTRACT = f"""# alpha: answer

## Why
Callers need the answer to everything.

## Acceptance criteria (EARS)
{NEW}
- AC-2: If the caller passes nothing, then the system shall still return 42.
"""
BEFORE = CONTRACT.replace(NEW, OLD)
CRITERIA = [{"id": "AC-1", "text": NEW[8:], "title": "The answer is an int",
             "steps": ["Import the module.", "Call answer()."], "expect": ["It returns the int 42."],
             "tests": ["test_ac1_returns_42"]},
            {"id": "AC-2", "text": "If the caller passes nothing, then the system shall still return 42.",
             "title": "Nothing in, the same answer", "steps": [], "expect": [], "tests": []}]


def comment(cid: str, line: int, text: str, state: str = "open", outcome: str = "") -> dict:
    quote = CONTRACT.splitlines()[line - 1]
    section = "Why" if line < 6 else "Acceptance criteria (EARS)"
    return {"id": cid, "line": line, "section": section, "quote": quote, "text": text, "state": state,
            "outcome": outcome, "at": "2026-12-20T10:00:00"}


REVISION = {"n": 1, "at": "2026-12-20T10:05:00", "cost_usd": 0.42, "seconds": 120.0,
            "tokens": {"in": 38000, "out": 6000, "cache": 31000}, "changes": 1,
            "diff": [{"op": " ", "text": x} for x in BEFORE.splitlines()[:6]]
            + [{"op": "-", "text": OLD}, {"op": "+", "text": NEW}]
            + [{"op": " ", "text": BEFORE.splitlines()[7]}]}
REVISED_COMMENTS = [comment("c1", 7, "say it is an int", "applied", "returns an int now"),
                    comment("c2", 4, "who calls it?", "not_applied", "out of scope for this spec")]


@unittest.skipUnless(shutil.which("go"), "Go is needed to build the cockpit")
class CockpitContractV2Test(unittest.TestCase):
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

    def frame(self, keys: str, comments=(), revision=None, as_spec: str = "") -> tuple[str, list[list[str]]]:
        """The cockpit after the keys, on a project with draft alpha (or spec alpha with status as_spec)."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / ".stip").mkdir()
            (root / ".stip" / "config.json").write_text(json.dumps({"base": "dev"}))
            draft_dir = root / ".stip" / "drafts" / "alpha"
            (draft_dir / "tests").mkdir(parents=True)
            (draft_dir / "contract.md").write_text(CONTRACT)
            (draft_dir / "tests" / "alpha_test.py").write_text("def test_ac1_returns_42():\n    assert False\n")
            engine = root / "fake_engine.py"
            engine.write_text(FAKE_ENGINE)
            item = {"id": "alpha", "title": "answer alpha", "questions": [], "criteria": CRITERIA, "inputs": [],
                    "contract_path": str(draft_dir / "contract.md"), "tests_path": str(draft_dir / "tests"),
                    "rejected": "", "comments": list(comments), "revision": revision}
            specs, drafts = [], [item]
            needs = [{"kind": "approve", "id": "alpha", "text": "2 AC · read the contract", "commands": ["approve alpha"]}]
            if as_spec:
                drafts = []
                specs = [{**item, "status": as_spec, "glyph": "·", "label": as_spec, "colour": "amber", "stage": 0,
                          "attempts": 0, "max_attempts": 6, "passing": 0, "total": 2, "cost": 0.0, "elapsed": None,
                          "diff_lines": None, "pr": "", "pr_label": "", "detail": "", "proven": False,
                          "question": None, "error": None, "findings": "", "live": {}, "warning": "",
                          "decisions": [], "review": {}, "history": [], "ci": {"state": "none", "checks": []},
                          "try": {"command": "", "scenarios": [], "checks": [], "last_try": None},
                          "tokens": {"in": 0, "out": 0, "cache": 0}}]
                needs = [{"kind": "changed", "id": "alpha", "text": "revised", "commands": ["approve alpha"]}]
            model = {"schema_version": 1, "engine": "3.0.0-preview", "at": "2026-12-20T10:00:00", "project": "lab",
                     "root": str(root), "base": "dev", "run": {"state": "idle", "label": "no run yet"},
                     "specs": specs, "drafts": drafts, "needs_you": needs, "progress": 0.0,
                     "merged_progress": 0.0, "passing": 0, "total": 2, "merged": 0, "count": len(specs),
                     "cost": 0.0, "tokens": {"in": 0, "out": 0, "cache": 0}, "groups": [], "events": []}
            (root / "status.json").write_text(json.dumps(model))
            p = subprocess.run([str(self.bin), "--root", str(root), "--engine", str(engine), "--python",
                                sys.executable, "--once", "--width", "150", "--height", "44", "--keys", keys],
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr)
            log = root / "calls.jsonl"
            calls = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
            return ANSI.sub("", p.stdout), calls

    def test_ac1_the_tests_in_plain_words(self):
        screen, _ = self.frame("c")
        self.assertIn("HOW IT IS TESTED", screen)
        self.assertRegex(screen, r"HOW IT IS TESTED.*2 criteria")
        right = screen.split("HOW IT IS TESTED", 1)[1]
        self.assertRegex(right, r"AC-1\s+The answer is an int")
        self.assertRegex(right, r"1\s+Import the module\.")
        self.assertRegex(right, r"2\s+Call answer\(\)\.")
        self.assertRegex(right, r"→\s+It returns the int 42\.")
        self.assertRegex(right, r"AC-2\s+Nothing in, the same answer")
        self.assertIn("no steps written", right)

    def test_ac2_comments_show_under_their_line(self):
        screen, _ = self.frame("c", comments=[comment("c1", 7, "say it is an int")])
        lines = screen.splitlines()
        # the rows between the AC-1 line and the AC-2 line of the contract (long lines wrap)
        between = screen.split("AC-1: When a caller", 1)[1].split("- AC-2: If the caller", 1)[0]
        self.assertIn("◆ you", between, screen)
        self.assertIn("say it is an int", between)
        crumb = lines[0]
        self.assertRegex(crumb, r"1 comment")
        self.assertRegex(crumb, r"\bs\b.*LLM")

    def test_ac3_c_comments_the_selected_line(self):
        _, calls = self.frame("c,c,say more,enter")
        self.assertIn(["comment", "alpha", "--line", "1", "say more"], calls)
        _, calls = self.frame("c,down,c,x,enter")
        self.assertIn(["comment", "alpha", "--line", "3", "x"], calls)
        _, calls = self.frame("c,c,x,esc")
        self.assertEqual(calls, [])

    def test_ac4_s_sends_the_comments(self):
        _, calls = self.frame("c,s", comments=[comment("c1", 7, "say it is an int")])
        self.assertIn(["revise", "alpha"], calls)
        screen, calls = self.frame("c,s")
        self.assertEqual(calls, [])
        self.assertRegex(screen, r"(?i)no (open )?comment")

    def test_ac5_the_revised_view(self):
        screen, _ = self.frame("c", comments=REVISED_COMMENTS, revision=REVISION)
        self.assertRegex(screen, r"CONTRACT.*1 change.*n next change")
        self.assertRegex(screen, r"−\s+- AC-1: When a caller")
        self.assertRegex(screen, r"\+\s+- AC-1: When a caller")
        self.assertIn("ACCEPTANCE CRITERIA", screen)
        self.assertRegex(screen, r"THE LLM.*\$0\.42")
        self.assertRegex(screen, r"38k in[\s·]+6k out[\s·]+31k cache")
        self.assertIn("YOUR COMMENTS", screen)
        after = screen.split("YOUR COMMENTS", 1)[1]
        self.assertRegex(after, r"✓[^\n]*line 7")
        self.assertIn("returns an int now", after)
        self.assertRegex(after, r"✗[^\n]*line 4")
        self.assertIn("out of scope for this spec", after)
        self.assertNotIn("previous approval no longer holds", screen)
        screen, _ = self.frame("c", comments=REVISED_COMMENTS, revision=REVISION, as_spec="changed")
        self.assertIn("the previous approval no longer holds", screen)

    def test_ac6_keys_on_the_revised_view(self):
        _, calls = self.frame("c,u", comments=REVISED_COMMENTS, revision=REVISION)
        self.assertIn(["revise", "alpha", "--undo"], calls)
        _, calls = self.frame("c,G,a", comments=REVISED_COMMENTS, revision=REVISION)
        self.assertIn(["approve", "alpha"], calls)

    def test_ac7_help_and_readme(self):
        screen, _ = self.frame("c")
        self.assertNotRegex(screen, r"(^|[\s│])Keys([\s│]|$)")
        screen, _ = self.frame("c,h")
        self.assertRegex(screen, r"(^|[\s│])Keys([\s│]|$)")
        readme = (COCKPIT / "README.md").read_text()
        for word in ("comment", "revise", "revised"):
            self.assertIn(word, readme)


if __name__ == "__main__":
    unittest.main()
