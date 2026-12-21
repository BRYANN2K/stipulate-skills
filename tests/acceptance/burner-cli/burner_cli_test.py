"""Acceptance tests for burner-cli: the engine calls `burner run` with the public --yes --json flags."""
import json
import os
import re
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

# A burner that refuses the run at once, like the real CLI given a flag it does not know.
REFUSING_BURNER = r"""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
with Path(os.environ["FAKE_BURNER_LOG"]).open("a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\n")
print("recipe catalog updated: a \u2192 b", file=sys.stderr)
print("flag provided but not defined: -bogus", file=sys.stderr)
print("Usage of run:\n  -agent string\n    \t (default \"claude\")\n  -yes\n    \t", file=sys.stderr)
print("usage: burner run <recipe> [flags]", file=sys.stderr)
sys.exit(2)
"""


def path_without_burner() -> str:
    keep = [d for d in os.environ.get("PATH", "").split(os.pathsep) if d and not (Path(d) / "burner").exists()]
    return os.pathsep.join(keep)


class StrictFakeSuites(unittest.TestCase):
    """AC-1: the suites of qa-run, builder-sandbox and promote-qa, whose fake burner is now as strict as the real one."""

    def run_suite(self, spec_id: str) -> None:
        suite = unittest.defaultTestLoader.discover(str(ROOT / "tests" / "acceptance" / spec_id), pattern="*_test.py",
                                                    top_level_dir=str(ROOT / "tests" / "acceptance" / spec_id))
        self.assertGreater(suite.countTestCases(), 0, f"no tests found for {spec_id}")
        result = unittest.TextTestRunner(stream=open(os.devnull, "w"), verbosity=0).run(suite)
        problems = [f"{t.id()}: {tb.strip().splitlines()[-1]}" for t, tb in result.failures + result.errors]
        self.assertTrue(result.wasSuccessful(), f"{spec_id}:\n" + "\n".join(problems))

    def test_ac1_the_spec_qa_uses_the_public_flags(self):
        self.run_suite("qa-run")

    def test_ac1_the_sandboxed_builder_uses_the_public_flags(self):
        self.run_suite("builder-sandbox")

    def test_ac1_the_promotion_qa_uses_the_public_flags(self):
        self.run_suite("promote-qa")


class RefusedSandboxStep(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "burner").write_text(REFUSING_BURNER)
        (bin_dir / "burner").chmod(0o755)
        self.log = self.tmp / "burner.jsonl"
        self.lab = Lab(self.tmp, builder_sandbox="dev/agent-dev")
        self.lab.env["PATH"] = f"{bin_dir}{os.pathsep}{path_without_burner()}"
        self.lab.env["FAKE_BURNER_LOG"] = str(self.log)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_ac2_a_refused_step_parks_the_spec_after_one_call(self):
        self.lab.spec("alpha", max_attempts=4)
        self.lab.stip("run", check=False)
        st = self.lab.state("alpha")
        self.assertEqual(st["status"], "parked", st.get("history"))
        question = st.get("question", "")
        self.assertTrue(question.startswith("burner refused the run"), question)
        self.assertIn("flag provided but not defined: -bogus", question)
        calls = self.log.read_text().splitlines() if self.log.exists() else []
        self.assertEqual(len(calls), 1, calls)
        self.assertLessEqual(st.get("attempts", 0), 1)


class Docs(unittest.TestCase):
    def test_ac3_the_docs_show_the_public_flags(self):
        text = (ROOT / "docs" / "stip3.md").read_text()
        self.assertNotIn("--events", text)
        lines = [x for x in text.splitlines() if re.search(r"\bburner run\b", x) and "<recipe>" in x]
        self.assertGreaterEqual(len(lines), 3, "the three burner run command lines are missing")
        for line in lines:
            self.assertIn("--yes", line, line)
            self.assertIn("--json", line, line)


if __name__ == "__main__":
    unittest.main()
