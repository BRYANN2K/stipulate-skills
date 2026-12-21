"""Acceptance tests for cockpit-home-groups: the home's list in groups, as DESIGN.md shows it.

The cockpit is built once, then run with `--once` (and `--keys`) against a fake engine that prints a fixed `status --json`.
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
    print("done")
"""


def spec(sid: str, status: str, **over) -> dict:
    s = {"id": sid, "title": f"answer {sid}", "status": status, "glyph": "◆", "label": status, "colour": "cyan",
         "stage": 1, "attempts": 1, "max_attempts": 6, "passing": 1, "total": 1, "cost": 1.0, "elapsed": None,
         "diff_lines": 0, "pr": "", "pr_label": "", "detail": "", "proven": status in ("pr", "merged"),
         "question": None, "error": None, "findings": "no finding", "live": {}, "warning": "", "decisions": [],
         "review": {"verdict": "", "findings": []}, "inputs": [], "history": [],
         "tokens": {"in": 1000, "out": 100, "cache": 0},
         "criteria": [{"id": "AC-1", "text": "When asked, the system shall return 42.", "ok": True, "known": True,
                       "title": f"{sid} returns 42", "steps": [], "expect": [], "tests": []}],
         "try": {"command": "", "scenarios": [], "checks": [], "last_try": None},
         "ci": {"state": "none", "checks": []}}
    s.update(over)
    return s


def project(*, needs=True, building=True, waiting=True, merged=True, ci_running=False, draft=False) -> dict:
    specs, needs_you, drafts = [], [], []
    if needs:
        specs.append(spec("alpha", "pr", pr="https://github.com/o/lab/pull/8", pr_label="#8", detail="#8 proven"))
        needs_you.append({"kind": "review", "id": "alpha", "text": "#8 · 1/1 AC · review ok", "commands": ["accept alpha"]})
    if building:
        specs.append(spec("beta", "building", label="build", detail="Edit src/beta.py",
                          live={"activity": "Edit src/beta.py", "step": "01-build-1", "kind": "build"}))
    if waiting:
        specs.append(spec("gamma", "approved", label="approved", detail="waits for beta (building)"))
    if ci_running:
        specs.append(spec("epsilon", "pr", pr="https://github.com/o/lab/pull/9", pr_label="#9",
                          detail="#9 proven · CI 5/11",
                          ci={"state": "pending", "checks": [{"name": "test", "bucket": "pending", "required": True}]}))
    if merged:
        specs.append(spec("delta", "merged", pr="https://github.com/o/lab/pull/7", pr_label="#7", detail="#7"))
    if draft:
        drafts.append({"id": "zeta", "title": "answer zeta", "questions": [], "criteria": [], "inputs": [],
                       "contract_path": "", "tests_path": "", "rejected": "", "comments": [], "revision": None})
    return {"schema_version": 1, "engine": "3.0.0-preview", "at": "2026-12-20T10:00:00", "project": "lab",
            "root": "/tmp/lab", "base": "dev", "run": {"state": "idle", "label": "no run yet", "running": []},
            "specs": specs, "drafts": drafts, "needs_you": needs_you, "progress": 0.5, "merged_progress": 0.2,
            "passing": len(specs), "total": len(specs), "merged": 1 if merged else 0, "count": len(specs),
            "cost": 4.0, "tokens": {"in": 4000, "out": 400, "cache": 0}, "groups": [], "events": []}


@unittest.skipUnless(shutil.which("go"), "Go is needed to build the cockpit")
class CockpitHomeGroupsTest(unittest.TestCase):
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

    def frame(self, data: dict, keys: str = "") -> str:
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
            return ANSI.sub("", p.stdout)

    @staticmethod
    def list_column(screen: str) -> list[str]:
        """The text of the body's first column, one entry per screen line: the cell between the first two │."""
        out = []
        for x in screen.splitlines():
            cells = x.split("│")
            out.append(cells[1] if len(cells) >= 3 else "")
        return out

    def line_of(self, screen: str, pattern: str) -> int:
        """The first line of the list column that matches."""
        return next((i for i, x in enumerate(self.list_column(screen)) if re.search(pattern, x)), -1)

    def test_ac1_the_groups_in_order(self):
        screen = self.frame(project())
        at = [self.line_of(screen, rf"(^|[\s│]){t}(\s|$)") for t in ("NEEDS YOU", "BUILDING", "WAITING", "MERGED")]
        self.assertTrue(all(i >= 0 for i in at), f"missing a group title {at}:\n{screen}")
        self.assertEqual(at, sorted(at), screen)
        rows = {sid: self.line_of(screen, rf"(^|[\s│❯]){sid}\b") for sid in ("alpha", "beta", "gamma", "delta")}
        self.assertTrue(at[0] < rows["alpha"] < at[1] < rows["beta"] < at[2] < rows["gamma"] < at[3] < rows["delta"],
                        f"{at} {rows}:\n{screen}")
        self.assertNotRegex(screen, r"(^|[\s│])VIEW(\s|$)")

    def test_ac2_each_spec_in_its_group(self):
        screen = self.frame(project(ci_running=True, draft=True))
        building, waiting = self.line_of(screen, r"(^|[\s│])BUILDING(\s|$)"), self.line_of(screen, r"(^|[\s│])WAITING(\s|$)")
        epsilon = self.line_of(screen, r"(^|[\s│❯])epsilon\b")
        self.assertTrue(building < epsilon < waiting, f"the PR whose CI runs is not under BUILDING:\n{screen}")
        gamma_line = self.list_column(screen)[self.line_of(screen, r"(^|[\s│❯])gamma\b")]
        self.assertIn("waits for beta", gamma_line)
        drafts, zeta = self.line_of(screen, r"(^|[\s│])DRAFTS(\s|$)"), self.line_of(screen, r"(^|[\s│❯])zeta\b")
        self.assertTrue(0 <= drafts < zeta, f"the draft is not under DRAFTS:\n{screen}")

    def test_ac3_empty_groups(self):
        screen = self.frame(project(needs=False, building=False, waiting=False))
        self.assertIn("nothing waits for you", screen)
        building = self.line_of(screen, r"(^|[\s│])BUILDING(\s|$)")
        waiting = self.line_of(screen, r"(^|[\s│])WAITING(\s|$)")
        lines = self.list_column(screen)
        self.assertGreaterEqual(building, 0, screen)
        self.assertIn("none", lines[building + 1])
        self.assertIn("none", lines[waiting + 1])
        self.assertNotRegex(screen, r"(^|[\s│])DRAFTS(\s|$)")

    def test_ac4_moving_through_the_groups(self):
        self.assertIn("answer alpha", self.frame(project()))
        self.assertIn("answer beta", self.frame(project(), "down"))
        self.assertIn("answer gamma", self.frame(project(), "down,down"))
        self.assertIn("answer beta", self.frame(project(), "right,down"))

    def test_ac5_the_readme(self):
        readme = (COCKPIT / "README.md").read_text()
        for word in ("NEEDS YOU", "BUILDING", "WAITING", "DRAFTS", "MERGED"):
            self.assertIn(word, readme)


if __name__ == "__main__":
    unittest.main()
