"""Acceptance tests for cockpit-home-v2: tokens, criteria titles, the try row, the help overlay and --keys.

The cockpit is built once, then run with `--once` (and `--keys`) against a fake engine that prints a fixed
`status --json` and logs every other command it is asked to run.
"""
import copy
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


def checks(states: list[str]) -> list[dict]:
    return [{"n": i, "scenario": s, "state": st, "note": "the next event was lost" if st == "failed" else "",
             "at": "2026-12-20T10:00:00" if st != "untried" else None}
            for i, (s, st) in enumerate(zip(SCENARIOS, states), 1)]


def spec(sid: str, **over) -> dict:
    s = {"id": sid, "title": f"answer {sid}", "status": "pr", "glyph": "◆", "label": "PR", "colour": "cyan",
         "stage": 3, "attempts": 1, "max_attempts": 6, "passing": 3, "total": 3, "cost": 2.56, "elapsed": 1680.0,
         "diff_lines": 517, "pr": f"https://github.com/o/lab/pull/8", "pr_label": "#8", "detail": "#8 proven",
         "proven": True, "question": None, "error": None, "findings": "no finding", "live": {}, "warning": "",
         "decisions": [], "review": {"verdict": "ok", "findings": []}, "inputs": [], "history": [],
         "tokens": {"in": 612000, "out": 41000, "cache": 498000},
         "criteria": [{"id": "AC-1", "text": "When a state changes, the system shall append one line.", "ok": True,
                       "known": True, "title": "Every state change appends one line", "steps": [], "expect": [], "tests": []},
                      {"id": "AC-2", "text": "When a run starts, the system shall write a start line.", "ok": True,
                       "known": True, "title": "A run writes a start and an end line", "steps": [], "expect": [], "tests": []},
                      {"id": "AC-3", "text": "When no events file exists, the system shall print nothing.", "ok": True,
                       "known": True, "title": "", "steps": [], "expect": [], "tests": []}],
         "try": {"command": "python3 .stip/stip.py events --follow", "scenarios": SCENARIOS,
                 "checks": checks(["untried"] * 5), "last_try": None},
         "ci": {"state": "none", "checks": []}}
    s.update(over)
    return s


def model(specs: list[dict], **over) -> dict:
    needs = [{"kind": "review", "id": s["id"], "text": "#8 · 3/3 AC · review ok", "commands": [f"accept {s['id']}"]}
             for s in specs if s["status"] == "pr"]
    m = {"schema_version": 1, "engine": "3.0.0-preview", "at": "2026-12-20T10:00:00", "project": "lab",
         "root": "/tmp/lab", "base": "dev", "run": {"state": "running", "label": "run active · 01:12", "running": []},
         "specs": specs, "drafts": [], "needs_you": needs, "progress": 0.41, "merged_progress": 0.0,
         "passing": 3 * len(specs), "total": 3 * len(specs), "merged": 0, "count": len(specs), "cost": 8.94,
         "tokens": {"in": 2410000, "out": 186000, "cache": 1920000}, "groups": [], "events": []}
    m.update(over)
    return m


@unittest.skipUnless(shutil.which("go"), "Go is needed to build the cockpit")
class CockpitHomeV2Test(unittest.TestCase):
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

    def frame(self, data: dict, keys: str = "") -> tuple[str, list[list[str]]]:
        """One frame of the cockpit after the keys, and the engine commands it ran."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / ".stip").mkdir()
            (root / ".stip" / "config.json").write_text(json.dumps({"base": "dev"}))
            engine = root / "fake_engine.py"
            engine.write_text(FAKE_ENGINE)
            (root / "status.json").write_text(json.dumps(data))
            args = [str(self.bin), "--root", str(root), "--engine", str(engine), "--python", sys.executable,
                    "--once", "--width", "150", "--height", "44"]
            if keys:
                args += ["--keys", keys]
            p = subprocess.run(args, capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr)
            log = root / "calls.jsonl"
            calls = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
            return ANSI.sub("", p.stdout), calls

    @staticmethod
    def row(screen: str, label: str) -> str:
        return next((x for x in screen.splitlines() if re.search(rf"(^|[\s│]){label}\s{{2,}}\S", x)), "")

    def test_ac1_the_header_shows_the_runs_tokens(self):
        screen, _ = self.frame(model([spec("alpha")]))
        run = next((x for x in screen.splitlines() if "$8.94" in x), "")
        self.assertTrue(run, screen)
        self.assertRegex(run, r"\$8\.94.*tokens[\s·]+2\.41M in[\s·]+186k out[\s·]+1\.92M cache")
        old = model([spec("alpha")])
        del old["tokens"]
        for s in old["specs"]:
            del s["tokens"]
        screen, _ = self.frame(old)
        self.assertNotRegex(screen, r"\d(k|M)? in\b.*\bout\b", "token figures without tokens in the status")
        self.assertIn("$8.94", screen)

    def test_ac2_the_detail_shows_the_specs_cost_and_tokens(self):
        screen, _ = self.frame(model([spec("alpha")]))
        cost = self.row(screen, "COST")
        self.assertIn("$2.56", cost, screen)
        self.assertIn("try 1/6", cost)
        self.assertRegex(self.row(screen, "TOKENS"), r"612k in[\s·]+41k out[\s·]+498k cache")

    def test_ac3_criteria_show_their_titles(self):
        screen, _ = self.frame(model([spec("alpha")]))
        self.assertIn("ACCEPTANCE CRITERIA", screen)
        after = screen.split("ACCEPTANCE CRITERIA", 1)[1]
        self.assertRegex(after, r"AC-1\s+Every state change appends one line")
        self.assertRegex(after, r"AC-2\s+A run writes a start and an end line")
        self.assertRegex(after, r"AC-3\s+When no events file exists")

    def test_ac4_the_try_row_follows_the_checklist(self):
        screen, _ = self.frame(model([spec("alpha")]))
        self.assertRegex(screen, r"not tried\s+0/5 checks\s+·\s+p opens the checklist")
        failed = spec("alpha")
        failed["try"]["checks"] = checks(["ok", "ok", "failed", "untried", "untried"])
        screen, _ = self.frame(model([failed]))
        line = next((x for x in screen.splitlines() if "1 failed" in x), "")
        self.assertIn("✗", line, screen)
        ok = spec("alpha")
        ok["try"]["checks"] = checks(["ok"] * 5)
        screen, _ = self.frame(model([ok]))
        line = next((x for x in screen.splitlines() if "5/5 ok" in x), "")
        self.assertIn("✓", line, screen)
        none = spec("alpha")
        none["try"] = {"command": "", "scenarios": [], "checks": [], "last_try": None}
        screen, _ = self.frame(model([none]))
        self.assertNotIn("not tried", screen)
        self.assertNotRegex(screen, r"\d/\d+ (ok|checks)")

    def test_ac5_h_opens_and_closes_the_help(self):
        screen, _ = self.frame(model([spec("alpha")]), "h")
        for word in ("The signs", "The header", "Keys"):
            self.assertIn(word, screen)
        self.assertRegex(screen, r"(?i)read again from the cache")
        for keys in ("h,h", "h,esc"):
            screen, _ = self.frame(model([spec("alpha")]), keys)
            self.assertNotIn("The signs", screen, keys)
            self.assertIn("ACCEPTANCE CRITERIA", screen, keys)

    def test_ac6_keys_are_replayed_and_their_commands_run(self):
        beta = spec("beta", title="answer beta")
        screen, _ = self.frame(model([spec("alpha"), beta]), "right,down")
        self.assertIn("answer beta", screen)
        _, calls = self.frame(model([spec("alpha")]), "r,not ready,enter")
        self.assertIn(["reject", "alpha", "not ready"], calls)

    def test_ac7_the_readme_documents_it(self):
        readme = (COCKPIT / "README.md").read_text()
        for word in ("TOKENS", "--keys", "help"):
            self.assertIn(word, readme)
        self.assertRegex(readme, r"(?i)try row|checklist")


if __name__ == "__main__":
    unittest.main()
