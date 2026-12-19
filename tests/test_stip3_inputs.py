"""Acceptance tests for the spec project-inputs (docs/stip3-specs/project-inputs.md).

The engine is driven through its CLI with the scripted fake agent, in the same
throwaway lab as tests/test_stip3_engine.py. The lab works on its base branch, dev.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import Lab  # noqa: E402

DESIGN = """---
colors:
  primary: "#0A7F5A"
---

# Design: lab

## Screens

### Answer screen

Shows the answer in large type.

```markdown
### Not a heading, inside a fence
```

### Help screen

Explains the answer.

## Voice and tone

Plain words.
"""

PRODUCT = """# Product: lab

## MVP

### Ask for the answer

- Goal: get 42.
"""

ARCHITECTURE = """# Architecture: lab

## Decisions

### Cache

Keep it in memory.

## Production

### Cache

Redis.
"""

DEFAULT_INPUTS = ["PRODUCT.md", "DESIGN.md", "ARCHITECTURE.md", "AGENTS.md", "CLAUDE.md", "design/"]


class InputsTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # helpers ------------------------------------------------------------------
    def lab(self, **cfg) -> Lab:
        lab = Lab(self.tmp, **cfg)
        self.commit(lab, "DESIGN.md", DESIGN)
        self.commit(lab, "PRODUCT.md", PRODUCT)
        return lab

    @staticmethod
    def commit(lab: Lab, path: str, text: str) -> None:
        """Write a file and commit it on the base branch (dev)."""
        p = lab.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        lab.git("add", "-A")
        lab.git("commit", "-q", "-m", f"docs: {path}")

    @staticmethod
    def draft(lab: Lab, sid: str, inputs, **fields) -> None:
        """A draft spec citing `inputs`, not approved yet."""
        lab.spec(sid, approve=False)
        p = lab.root / ".stip/drafts" / sid / "spec.json"
        data = json.loads(p.read_text())
        data["inputs"] = list(inputs)
        data.update(fields)
        p.write_text(json.dumps(data, indent=2))

    def approved(self, lab: Lab, sid: str, inputs) -> None:
        self.draft(lab, sid, inputs)
        lab.stip("approve", sid)

    @staticmethod
    def status_line(lab: Lab, sid: str) -> str:
        lines = [ln for ln in lab.stip("status").stdout.splitlines() if ln.startswith(sid + " ")]
        return lines[0] if lines else ""

    @staticmethod
    def snapshot(lab: Lab) -> str:
        return lab.stip("tui", "--once", env={**lab.env, "COLUMNS": "200"}).stdout

    @staticmethod
    def prompts(lab: Lab, sid: str) -> dict[str, str]:
        steps = lab.root / ".stip/state" / sid / "steps"
        return {p.name: (p / "prompt.md").read_text() for p in sorted(steps.iterdir())}

    # AC-1 ---------------------------------------------------------------------
    def test_ac1_approval_records_and_prints_each_citation(self):
        lab = self.lab()
        self.draft(lab, "alpha", ["DESIGN.md#answer-screen", "PRODUCT.md"])
        out = lab.stip("approve", "alpha").stdout
        self.assertIn("DESIGN.md#answer-screen", out)
        self.assertIn("PRODUCT.md", out)
        self.assertEqual(set(lab.state("alpha")["inputs"]), {"DESIGN.md#answer-screen", "PRODUCT.md"})

    # AC-2 ---------------------------------------------------------------------
    def test_ac2_missing_and_ambiguous_citations_refuse_the_approval(self):
        lab = self.lab()
        self.commit(lab, "ARCHITECTURE.md", ARCHITECTURE)
        bad = ["DESIGN.md#nope", "MISSING.md", "ARCHITECTURE.md#cache", "DESIGN.md#not-a-heading-inside-a-fence"]
        self.draft(lab, "alpha", ["DESIGN.md#answer-screen", *bad])
        p = lab.stip("approve", "alpha", check=False)
        self.assertNotEqual(p.returncode, 0)
        for citation in bad:
            self.assertIn(citation, p.stdout + p.stderr)
        self.assertFalse((lab.root / ".stip/state/alpha.json").exists())

    # AC-3 ---------------------------------------------------------------------
    def test_ac3_a_cited_file_with_uncommitted_changes_refuses_the_approval(self):
        lab = self.lab()
        (lab.root / "DESIGN.md").write_text(DESIGN.replace("large type", "huge type"))
        self.draft(lab, "alpha", ["DESIGN.md#answer-screen"])
        p = lab.stip("approve", "alpha", check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("DESIGN.md", p.stdout + p.stderr)
        self.assertIn("commit", (p.stdout + p.stderr).lower())

    def test_ac3_a_cited_file_missing_from_the_base_branch_refuses_the_approval(self):
        lab = self.lab()
        (lab.root / "ARCHITECTURE.md").write_text(ARCHITECTURE)  # written, never committed
        self.draft(lab, "alpha", ["ARCHITECTURE.md#decisions"])
        p = lab.stip("approve", "alpha", check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("ARCHITECTURE.md", p.stdout + p.stderr)

    # AC-4 ---------------------------------------------------------------------
    def test_ac4_a_spec_that_owns_a_project_input_is_refused(self):
        lab = self.lab()
        self.draft(lab, "alpha", [], docs=["DESIGN.md"])
        p = lab.stip("approve", "alpha", check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("DESIGN.md", p.stdout + p.stderr)
        self.draft(lab, "beta", [], files=["src/beta.py", "design/logo.svg"])
        p = lab.stip("approve", "beta", check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("design/", p.stdout + p.stderr)

    # AC-5 ---------------------------------------------------------------------
    def test_ac5_builders_and_the_reviewer_receive_the_cited_texts(self):
        lab = self.lab()
        self.approved(lab, "alpha", ["DESIGN.md#answer-screen", "PRODUCT.md#ask-for-the-answer"])
        lab.plan(alpha=["right"], **{"review:alpha": "changes"})  # a finding, so the fix round runs too
        lab.stip("run")
        prompts = self.prompts(lab, "alpha")
        self.assertEqual(list(prompts), ["01-build-1", "02-review", "03-fix"])
        for step, prompt in prompts.items():
            with self.subTest(step=step):
                self.assertIn("DESIGN.md#answer-screen", prompt)
                self.assertIn("Shows the answer in large type.", prompt)
                self.assertIn("#0A7F5A", prompt)  # the frontmatter travels with a cited section
                self.assertIn("PRODUCT.md#ask-for-the-answer", prompt)
                self.assertIn("Goal: get 42.", prompt)
                self.assertNotIn("Explains the answer.", prompt)  # the next section is not cited
        for step in ("01-build-1", "03-fix"):
            for name in DEFAULT_INPUTS:
                self.assertIn(name, prompts[step], f"{step} does not name {name} as locked")

    # AC-6 ---------------------------------------------------------------------
    def test_ac6_a_builder_that_touches_project_inputs_is_undone_and_loses_the_attempt(self):
        lab = self.lab()
        self.commit(lab, "AGENTS.md", "# How we work\n")
        lab.spec("alpha")
        lab.plan(alpha=["inputs", "right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 2))
        self.assertIn("attempt 1: red", [h["event"] for h in st["history"]])
        wt = Path(st["worktree"])
        self.assertEqual((wt / "DESIGN.md").read_text(), DESIGN)
        self.assertEqual((wt / "AGENTS.md").read_text(), "# How we work\n")
        self.assertFalse((wt / "design/new.png").exists())
        second = self.prompts(lab, "alpha")["02-build-2"]
        self.assertIn("restored", second)

    def test_ac6_a_review_fix_that_touches_project_inputs_is_undone(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.plan(alpha=["right", "inputs"], **{"review:alpha": "changes"})
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True))
        self.assertFalse(st["review"]["fixed"])
        self.assertEqual((Path(st["worktree"]) / "DESIGN.md").read_text(), DESIGN)

    # AC-7 ---------------------------------------------------------------------
    def test_ac7_a_changed_citation_stops_the_spec_before_it_starts(self):
        lab = self.lab()
        self.approved(lab, "alpha", ["DESIGN.md#answer-screen"])
        self.commit(lab, "DESIGN.md", DESIGN.replace("large type", "small type"))
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["status"], "changed")
        self.assertEqual([c for c in lab.calls() if c["sid"] == "alpha"], [])
        line = self.status_line(lab, "alpha")
        self.assertIn("DESIGN.md#answer-screen", line)
        self.assertIn("approve", line)
        self.assertIn("DESIGN.md#answer-screen", self.snapshot(lab))

    def test_ac7_a_change_outside_the_cited_section_does_not_stop_the_spec(self):
        lab = self.lab()
        self.approved(lab, "alpha", ["DESIGN.md#answer-screen"])
        self.commit(lab, "DESIGN.md", DESIGN.replace("Explains the answer.", "Explains it twice."))
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["status"], "pr")

    def test_ac7_a_token_change_stops_every_spec_citing_that_file(self):
        lab = self.lab()
        self.approved(lab, "alpha", ["DESIGN.md#help-screen"])
        self.commit(lab, "DESIGN.md", DESIGN.replace("#0A7F5A", "#FF0000"))
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["status"], "changed")

    def test_ac7_a_whole_file_citation_stops_on_any_change(self):
        lab = self.lab()
        self.approved(lab, "alpha", ["PRODUCT.md"])
        self.commit(lab, "PRODUCT.md", PRODUCT + "\n## Out of scope\n\n- Other numbers.\n")
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["status"], "changed")

    # AC-8 ---------------------------------------------------------------------
    def test_ac8_approving_a_changed_spec_again_lets_the_next_run_build_it(self):
        lab = self.lab()
        self.approved(lab, "alpha", ["DESIGN.md#answer-screen"])
        before = lab.state("alpha")["inputs"]["DESIGN.md#answer-screen"]
        self.commit(lab, "DESIGN.md", DESIGN.replace("large type", "small type"))
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["status"], "changed")
        lab.stip("approve", "alpha")
        self.assertNotEqual(lab.state("alpha")["inputs"]["DESIGN.md#answer-screen"], before)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True))

    # AC-9 ---------------------------------------------------------------------
    def test_ac9_a_started_spec_warns_when_a_citation_changes_on_the_base(self):
        lab = self.lab()
        self.approved(lab, "alpha", ["DESIGN.md#answer-screen"])
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["status"], "pr")
        self.assertNotIn("DESIGN.md#answer-screen", self.status_line(lab, "alpha"))
        self.commit(lab, "DESIGN.md", DESIGN.replace("large type", "small type"))
        self.assertIn("DESIGN.md#answer-screen", self.status_line(lab, "alpha"))
        self.assertIn("DESIGN.md#answer-screen", self.snapshot(lab))

    # AC-10 --------------------------------------------------------------------
    def test_ac10_project_inputs_in_the_config_replace_the_default_list(self):
        lab = self.lab(project_inputs=["SPEC.md"])
        self.commit(lab, "SPEC.md", "# The spec\n")
        lab.spec("alpha")
        lab.plan(alpha=["inputs", "right"])
        lab.stip("run")
        wt = Path(lab.state("alpha")["worktree"])
        self.assertEqual((wt / "SPEC.md").read_text(), "# The spec\n")  # listed: restored
        self.assertIn("Edited by the builder.", (wt / "DESIGN.md").read_text())  # not listed: kept

    # docs -----------------------------------------------------------------------
    def test_the_docs_describe_project_inputs(self):
        docs = (Path(__file__).resolve().parents[1] / "docs/stip3.md").read_text()
        self.assertIn("## Project inputs", docs)
        for word in ("`inputs`", "`project_inputs`", "skills/stip-define/assets/"):
            self.assertIn(word, docs)


if __name__ == "__main__":
    unittest.main()
