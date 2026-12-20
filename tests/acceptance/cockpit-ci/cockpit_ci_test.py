"""Acceptance tests for cockpit-ci: the cockpit's home shows each PR's CI and the red ones that need the human.

The cockpit is built once, then run with `--once` against a fake engine that prints a fixed `status --json`.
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
FAKE_ENGINE = """import sys
from pathlib import Path
if sys.argv[1:] == ["status", "--json"]:
    print(Path(__file__).with_name("status.json").read_text())
else:
    sys.exit(f"fake engine: unsupported {sys.argv[1:]}")
"""


def check(name: str, bucket: str, required: bool = True) -> dict:
    return {"name": name, "bucket": bucket, "required": required,
            "link": f"https://github.com/o/lab/actions/runs/1/job/{abs(hash(name)) % 1000}"}


def spec(sid: str, ci: dict, title: str) -> dict:
    return {"id": sid, "title": title, "status": "pr", "glyph": "◆", "label": "PR", "colour": "cyan", "stage": 3,
            "attempts": 2, "max_attempts": 6, "passing": 3, "total": 3, "cost": 1.25, "elapsed": 600.0,
            "diff_lines": 120, "pr": f"https://github.com/o/lab/pull/{len(sid)}", "pr_label": f"#{len(sid)}",
            "detail": f"#{len(sid)} proven", "proven": True, "question": None, "error": None, "findings": "no finding",
            "live": {}, "warning": "", "decisions": [], "review": {"verdict": "ok", "findings": []}, "inputs": [],
            "criteria": [{"id": f"AC-{i}", "text": f"criterion {i}", "ok": True} for i in (1, 2, 3)],
            "try": {"command": "", "scenarios": []}, "history": [], "ci": ci}


def model(specs: list[dict], needs: list[dict]) -> dict:
    return {"schema_version": 1, "engine": "3.0.0-preview", "at": "2026-12-20T01:00:00", "project": "lab",
            "root": "/tmp/lab", "base": "dev", "run": {"state": "ended", "label": "last run ended", "running": []},
            "specs": specs, "drafts": [], "needs_you": needs, "progress": 1.0, "merged_progress": 0.0,
            "passing": 3 * len(specs), "total": 3 * len(specs), "merged": 0, "count": len(specs),
            "cost": 1.25 * len(specs), "groups": [], "events": []}


RED = {"state": "fail", "reruns": 1, "fixes": 1, "checked_at": "2026-12-20T00:59:00",
       "checks": [check("commitlint", "fail"), check("test", "pass"), check("GitGuardian Security Checks", "pass", False)]}
GREEN = {"state": "pass", "reruns": 0, "fixes": 0, "checked_at": "2026-12-20T00:59:00",
         "checks": [check("commitlint", "pass"), check("test", "pass"),
                    check("GitGuardian Security Checks", "fail", False)]}
PENDING = {"state": "pending", "reruns": 0, "fixes": 0, "checked_at": "2026-12-20T00:59:00",
           "checks": [check("commitlint", "pass"), check("test", "pending")]}
NONE = {"state": "none", "reruns": 0, "fixes": 0, "checks": []}


@unittest.skipUnless(shutil.which("go"), "Go is needed to build the cockpit")
class CockpitCiTest(unittest.TestCase):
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

    def home(self, data: dict) -> str:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / ".stip").mkdir()
            (root / ".stip" / "config.json").write_text(json.dumps({"base": "dev"}))
            engine = root / "fake_engine.py"
            engine.write_text(FAKE_ENGINE)
            (root / "status.json").write_text(json.dumps(data))
            p = subprocess.run([str(self.bin), "--root", str(root), "--engine", str(engine), "--python", sys.executable,
                                "--once", "--width", "200", "--height", "60"], capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr)
            return ANSI.sub("", p.stdout)

    @staticmethod
    def ci_line(screen: str) -> str:
        """The detail panel's CI row: the label CI followed by its value."""
        lines = [x for x in screen.splitlines() if re.search(r"(^|[\s│])CI\s{2,}\S", x)]
        return lines[0] if lines else ""

    def test_ac1_a_red_ci_shows_in_the_detail_with_its_failed_checks(self) -> None:
        screen = self.home(model([spec("alpha", RED, "answer alpha")],
                                 [{"kind": "ci", "id": "alpha", "text": "commitlint red after 1 fix", "commands": []}]))
        row = self.ci_line(screen)
        self.assertTrue(row, screen)
        self.assertIn("✗", row)
        self.assertIn("commitlint", row)
        self.assertIn("fix 1", row)
        value = re.split(r"(?:^|[\s│])CI\s{2,}", row, maxsplit=1)[1]
        self.assertNotIn("test", value, "a green check is listed as failed")

    def test_ac2_a_green_ci_shows_in_the_detail(self) -> None:
        screen = self.home(model([spec("beta", GREEN, "answer beta")],
                                 [{"kind": "review", "id": "beta", "text": "#4 · 3/3 AC · review ok",
                                   "commands": ["accept beta"]}]))
        row = self.ci_line(screen)
        self.assertIn("✓", row, screen)
        self.assertIn("2/2", row, "the count of required checks passing is missing")

    def test_ac3_a_failing_optional_check_is_named_as_optional(self) -> None:
        screen = self.home(model([spec("beta", GREEN, "answer beta")],
                                 [{"kind": "review", "id": "beta", "text": "#4 · 3/3 AC · review ok",
                                   "commands": ["accept beta"]}]))
        row = self.ci_line(screen)
        self.assertIn("GitGuardian", row, screen)
        self.assertIn("optional", row)

    def test_ac4_a_pending_ci_shows_as_pending(self) -> None:
        screen = self.home(model([spec("gamma", PENDING, "answer gamma")],
                                 [{"kind": "review", "id": "gamma", "text": "#5 · 3/3 AC · review ok",
                                   "commands": ["accept gamma"]}]))
        row = self.ci_line(screen)
        self.assertIn("pending", row, screen)
        self.assertIn("1/2", row)

    def test_ac5_no_ci_row_without_a_ci(self) -> None:
        screen = self.home(model([spec("delta", NONE, "answer delta")],
                                 [{"kind": "review", "id": "delta", "text": "#5 · 3/3 AC · review ok",
                                   "commands": ["accept delta"]}]))
        self.assertEqual(self.ci_line(screen), "", screen)
        self.assertIsNone(re.search(r"\bCI\b", screen), screen)

    def test_ac6_red_cis_are_counted_in_needs_you_and_marked_in_the_spec_column(self) -> None:
        screen = self.home(model([spec("alpha", RED, "answer alpha"), spec("omega", RED, "answer omega")],
                                 [{"kind": "ci", "id": "alpha", "text": "commitlint red after 1 fix", "commands": []},
                                  {"kind": "ci", "id": "omega", "text": "commitlint red after 1 fix", "commands": []}]))
        needs = next((x for x in screen.splitlines() if "needs you" in x), "")
        self.assertIn("2 red CIs", needs, screen)
        rows = [x for x in screen.splitlines() if re.search(r"\b(alpha|omega)\b", x) and "CI red" in x]
        self.assertGreaterEqual(len(rows), 2, screen)
        one = self.home(model([spec("alpha", RED, "answer alpha")],
                              [{"kind": "ci", "id": "alpha", "text": "commitlint red", "commands": []}]))
        self.assertIn("1 red CI", next((x for x in one.splitlines() if "needs you" in x), ""))

    def test_ac7_the_docs_describe_the_ci_row(self) -> None:
        doc = (ROOT / "docs" / "stip3.md").read_text()
        section = doc.split("## The cockpit", 1)[1].split("\n## ", 1)[0]
        self.assertIn("CI", section)
        self.assertIn("red CI", section)


if __name__ == "__main__":
    unittest.main()
