"""Acceptance tests for the spec define-reads-inputs (docs/stip3-specs/define-reads-inputs.md)."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/stip-define"
TEMPLATES = ("PRODUCT.md", "DESIGN.md", "ARCHITECTURE.md")
# What validate_skills.py and build_skills.py read, copied so a test can break it safely.
VALIDATED = ["scripts", "skills", "extensions", "packages/opencode/assets", "packages/claude-code/assets",
             "docs/orchestration.md", "skill-registry.json"]


def headings(text: str, level: int) -> list[str]:
    return re.findall(rf"^{'#' * level} (.+)$", text, re.M)


def validate(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(root / "scripts/validate_skills.py")], cwd=root,
                          capture_output=True, text=True, timeout=120)


class DefineInputsTest(unittest.TestCase):
    # AC-1 ---------------------------------------------------------------------
    def test_ac1_the_skill_ships_the_three_templates(self):
        for name in TEMPLATES:
            self.assertTrue((SKILL / "assets" / name).is_file(), name)

    def test_ac1_validate_skills_fails_when_a_template_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in VALIDATED:
                src, dst = ROOT / rel, root / rel
                if src.is_dir():
                    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "node_modules"))
                else:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
            ok = validate(root)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)  # the copy is valid to begin with
            (root / "skills/stip-define/assets/DESIGN.md").unlink()
            broken = validate(root)
            self.assertNotEqual(broken.returncode, 0)
            self.assertIn("DESIGN.md", broken.stdout + broken.stderr)

    # AC-2 ---------------------------------------------------------------------
    def test_ac2_the_design_template_follows_the_design_md_format_then_adds_stip_sections(self):
        text = (SKILL / "assets/DESIGN.md").read_text()
        self.assertTrue(text.startswith("---\n"), "DESIGN.md opens with a YAML frontmatter")
        front = text.split("---\n", 2)[1]
        for key in ("colors", "typography", "spacing", "rounded", "components"):
            self.assertRegex(front, rf"(?m)^{key}:", key)
        self.assertEqual(headings(text, 2), [
            "Overview", "Colors", "Typography", "Layout", "Elevation & Depth", "Shapes", "Components",
            "Do's and Don'ts", "Screens", "Voice and tone", "Accessibility"])

    # AC-3 ---------------------------------------------------------------------
    def test_ac3_each_template_says_when_it_is_ready_and_gives_citable_items_a_heading(self):
        items = {"PRODUCT.md": ("MVP", "<Journey name>"), "DESIGN.md": ("Screens", "<Screen name>"),
                 "ARCHITECTURE.md": ("Decisions", "<Decision>")}
        for name, (parent, item) in items.items():
            with self.subTest(template=name):
                text = (SKILL / "assets" / name).read_text()
                self.assertIn("Ready when", text)
                section = text.split(f"\n## {parent}\n", 1)[1].split("\n## ", 1)[0]
                self.assertIn(item, headings(section, 3))

    # AC-4 ---------------------------------------------------------------------
    def test_ac4_the_skill_reads_the_inputs_offers_templates_and_cites_sections(self):
        text = (SKILL / "SKILL.md").read_text()
        for name in (*TEMPLATES, "AGENTS.md"):
            self.assertIn(name, text)
        self.assertIn("assets/", text)
        self.assertIn("`inputs`", text)
        self.assertIn("project input", text.lower())


if __name__ == "__main__":
    unittest.main()
