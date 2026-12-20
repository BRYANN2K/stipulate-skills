"""Acceptance tests for test-plan: the `How it is tested` section of a contract, shown by status --json."""
import json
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
sys.path.insert(0, str(ROOT / "tests"))
from test_stip3_engine import Lab  # noqa: E402

HEAD = """# {sid}: answer

## Why
Callers need the answer to everything, computed in one place.

## Acceptance criteria (EARS)
- AC-1: When a caller asks for the answer, the system shall return 42.
- AC-2: If the caller passes nothing, then the system shall still return 42.

## Builders' latitude
- Decide alone: internal structure.
"""

PLAN = """
## How it is tested
- AC-1: The answer is 42
  1. Import the module.
  2. Call answer() with no argument
     and keep what it returns.
  → It returns 42.
- AC-2: Nothing in, the same answer
  1. Call answer() twice.
  → Both calls return 42.
  → Nothing is printed.
"""


class TestPlanTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.lab = Lab(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def draft(self, sid: str, contract: str) -> Path:
        self.lab.spec(sid, approve=False)
        d = self.lab.root / ".stip/drafts" / sid
        (d / "contract.md").write_text(contract.format(sid=sid))
        return d

    def model(self) -> dict:
        return json.loads(self.lab.stip("status", "--json").stdout)

    def draft_criteria(self, sid: str) -> dict:
        d = next(x for x in self.model()["drafts"] if x["id"] == sid)
        return {c["id"]: c for c in d["criteria"]}

    def spec_criteria(self, sid: str) -> dict:
        s = next(x for x in self.model()["specs"] if x["id"] == sid)
        return {c["id"]: c for c in s["criteria"]}

    def test_ac1_status_json_shows_each_criterions_title_steps_and_results(self):
        self.draft("alpha", HEAD + PLAN)
        for crit in (self.draft_criteria("alpha"),):
            self.assertEqual(crit["AC-1"].get("title"), "The answer is 42", crit)
            self.assertEqual(crit["AC-1"].get("steps"), ["Import the module.",
                                                         "Call answer() with no argument and keep what it returns."])
            self.assertEqual(crit["AC-1"].get("expect"), ["It returns 42."])
            self.assertEqual(crit["AC-2"].get("title"), "Nothing in, the same answer")
            self.assertEqual(crit["AC-2"].get("steps"), ["Call answer() twice."])
            self.assertEqual(crit["AC-2"].get("expect"), ["Both calls return 42.", "Nothing is printed."])
        self.lab.stip("approve", "alpha")
        crit = self.spec_criteria("alpha")
        self.assertEqual(crit["AC-1"].get("title"), "The answer is 42", crit)
        self.assertEqual(crit["AC-2"].get("expect"), ["Both calls return 42.", "Nothing is printed."])
        self.assertTrue(crit["AC-1"]["text"].startswith("When a caller asks"), "the EARS text changed")

    def test_ac2_a_wrapped_line_is_joined_with_one_space(self):
        self.draft("alpha", HEAD + PLAN)
        steps = self.draft_criteria("alpha")["AC-1"].get("steps") or []
        self.assertIn("Call answer() with no argument and keep what it returns.", steps)

    def test_ac3_a_missing_entry_is_empty_and_never_invented(self):
        partial = HEAD + "\n## How it is tested\n- AC-1: The answer is 42\n  1. Call it.\n  → 42.\n" \
                         "- AC-9: Not a criterion\n  1. Nothing.\n"
        self.draft("alpha", partial)
        crit = self.draft_criteria("alpha")
        self.assertEqual(sorted(crit), ["AC-1", "AC-2"], "an entry of the section added a criterion")
        self.assertEqual((crit["AC-2"].get("title"), crit["AC-2"].get("steps"), crit["AC-2"].get("expect")),
                         ("", [], []))
        self.draft("beta", HEAD)
        crit = self.draft_criteria("beta")
        self.assertEqual((crit["AC-1"].get("title"), crit["AC-1"].get("steps"), crit["AC-1"].get("expect")),
                         ("", [], []))
        self.assertTrue(crit["AC-1"]["text"].startswith("When a caller asks"))

    def test_ac4_the_tests_named_after_a_criterion_are_listed(self):
        d = self.draft("alpha", HEAD + PLAN)
        (d / "tests" / "named_test.py").write_text(
            "def helper():\n    return 1\n\n\n"
            "def test_ac1_returns_42():\n    assert False\n\n\n"
            "def test_ac2_rejects_nothing():\n    assert False\n")
        crit = self.draft_criteria("alpha")
        self.assertEqual(crit["AC-1"].get("tests"), ["test_ac1_returns_42"], crit["AC-1"])
        self.assertEqual(crit["AC-2"].get("tests"), ["test_ac2_rejects_nothing"])

    def test_ac5_the_template_has_the_section_and_draft_test_names_the_gaps(self):
        self.lab.stip("new", "gamma", "--title", "a new one")
        template = (self.lab.root / ".stip/drafts/gamma/contract.md").read_text()
        self.assertIn("## How it is tested", template)
        self.assertRegex(template.split("## How it is tested", 1)[1], r"- AC-1: ")
        partial = HEAD + "\n## How it is tested\n- AC-1: The answer is 42\n  1. Call it.\n  → 42.\n"
        self.draft("alpha", partial)
        p = self.lab.stip("draft-test", "alpha", check=False)
        out = p.stdout + p.stderr
        self.assertIn("AC-2 has no entry in How it is tested", out)
        self.assertNotIn("AC-1 has no entry", out)

    def test_ac6_the_skill_and_the_docs_explain_it(self):
        skill = (ROOT / "skills" / "stip-define" / "SKILL.md").read_text()
        self.assertIn("How it is tested", skill)
        doc = (ROOT / "docs" / "stip3.md").read_text()
        section = doc.split("## For tools and bots", 1)[1].split("\n## ", 1)[0]
        self.assertIn("How it is tested", section)
        for field in ("`title`", "`steps`", "`expect`", "`tests`"):
            self.assertIn(field, section)


if __name__ == "__main__":
    unittest.main()
