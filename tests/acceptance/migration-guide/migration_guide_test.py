"""Acceptance tests for migration-guide: docs/migration-stip3.md and its README link."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

def repo_root() -> Path:
    """The repository holding this test: drafts live in .stip/drafts/<id>/tests/, builds copy the tests to tests/acceptance/<id>/."""
    for parent in Path(__file__).resolve().parents:
        if (parent / ".stip" / "config.json").is_file():
            return parent
    raise AssertionError(f"no repository with .stip/config.json above {__file__}")


ROOT = repo_root()
GUIDE = ROOT / "docs" / "migration-stip3.md"
SECTIONS = ["## Who should migrate", "## What maps to what", "## Step by step", "## Converting an active change",
            "## Running both", "## Rollback"]
SKILLS = ["stip-bootstrap", "stip-explore", "stip-validate", "stip-apply", "stip-check", "stip-docs", "stip-archive"]


def text() -> str:
    if not GUIDE.is_file():
        raise AssertionError(f"missing {GUIDE.relative_to(ROOT)}")
    return GUIDE.read_text()


def section(name: str) -> str:
    return text().split(name, 1)[1].split("\n## ", 1)[0]


class MigrationGuideTest(unittest.TestCase):
    def test_ac1_six_sections_in_order_and_short(self):
        t = text()
        headings = [x.strip() for x in t.splitlines() if x.startswith("## ")]
        self.assertEqual(headings, SECTIONS)
        self.assertLess(len(t.splitlines()), 220)

    def test_ac2_one_row_per_skill(self):
        rows = [x for x in section("## What maps to what").splitlines() if x.strip().startswith("|")]
        for skill in SKILLS:
            mine = [r for r in rows if f"`{skill}`" in r or f"{skill} " in r or f"[{skill}]" in r]
            self.assertEqual(len(mine), 1, f"{skill}: {mine}")
            cells = [c.strip() for c in mine[0].strip().strip("|").split("|")]
            self.assertGreaterEqual(len(cells), 2)
            self.assertTrue(cells[1], f"{skill} has no Stip 3 counterpart")

    def test_ac3_every_named_command_exists(self):
        commands = sorted(set(re.findall(r"stip\.py ([a-z][a-z-]*)", text())))
        self.assertGreaterEqual(len(commands), 5, commands)
        for c in commands:
            p = subprocess.run([sys.executable, str(ROOT / "scripts" / "stip.py"), c, "--help"], cwd=ROOT,
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, f"stip.py {c} is not a command")

    def test_ac4_every_relative_link_resolves(self):
        links = re.findall(r"\]\(([^)\s]+)\)", text())
        local = [x.split("#", 1)[0] for x in links if not re.match(r"[a-z]+:", x) and not x.startswith("#")]
        for link in local:
            if link:
                self.assertTrue((GUIDE.parent / link).exists(), link)

    def test_ac5_converting_a_change(self):
        s = section("## Converting an active change")
        for needle in (".workflow/changes/", "stip.py new", "stip.py draft-test", "approve", ".workflow/specs/"):
            self.assertIn(needle, s, needle)
        self.assertIn("fail", s.lower())

    def test_ac6_running_both_and_rollback(self):
        both = section("## Running both")
        self.assertIn(".workflow/", both)
        back = section("## Rollback")
        for needle in (".stip/", ".gitignore", ".claude/settings.json", ".workflow/"):
            self.assertIn(needle, back, needle)


class ReadmeTest(unittest.TestCase):
    def test_ac7_the_readme_links_the_guide_and_stops_promising_it(self):
        readme = (ROOT / "README.md").read_text()
        self.assertIn("docs/migration-stip3.md", readme)
        todo = readme.split("Still to build:", 1)[1].split("\n\n", 1)[0] if "Still to build:" in readme else ""
        self.assertNotIn("migration guide", todo.lower())


if __name__ == "__main__":
    unittest.main()
