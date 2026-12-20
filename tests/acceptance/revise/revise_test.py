"""Acceptance tests for revise: comments on a draft's contract, a revision by the define agent, its diff, and undo."""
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
from test_stip3_engine import FAKE, Lab  # noqa: E402

OLD = "- AC-1: When a caller asks for the answer, the system shall return 42."
NEW = "- AC-1: When a caller asks for the answer, the system shall return 42, as an int."

# A define agent: logs its prompt, rewrites the AC-1 line, adds a test, applies the first comment it is
# given and says nothing about the others. DEFINE_MODE=fail exits 3; DEFINE_MODE=outside also writes src/oops.py.
FAKE_DEFINE = r'''import json, os, re, sys
from pathlib import Path
prompt = sys.stdin.read()
Path(os.environ["DEFINE_LOG"]).write_text(prompt)
mode = os.environ.get("DEFINE_MODE", "apply")
if mode == "fail":
    sys.stderr.write("the model is overloaded\n")
    sys.exit(3)
d = Path(".stip/drafts") / os.environ["STIP_SPEC"]
c = d / "contract.md"
c.write_text(c.read_text().replace(OLD, NEW))
(d / "tests" / "int_test.py").write_text("raise SystemExit('not built yet')\n")
if mode == "outside":
    Path("src").mkdir(exist_ok=True)
    Path("src/oops.py").write_text("x = 1\n")
ids = sorted(set(re.findall(r"\bc(\d+)\b", prompt)), key=int)
answer = {"comments": [{"id": f"c{ids[0]}", "applied": True, "outcome": "returns an int now"}]} if ids else {}
usage = {"input_tokens": 30000, "cache_creation_input_tokens": 8000, "output_tokens": 6000, "cache_read_input_tokens": 31000}
print(json.dumps({"result": "Revised.\n\n" + json.dumps(answer), "total_cost_usd": 0.42,
                  "session_id": "fake-define", "usage": usage}))
'''.replace("OLD", repr(OLD)).replace("NEW", repr(NEW))


class ReviseTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        agent = self.tmp / "fake_define.py"
        agent.write_text(FAKE_DEFINE)
        self.log = self.tmp / "define_prompt.txt"
        self.lab = Lab(self.tmp, agents={"builder": [sys.executable, str(FAKE), "builder"],
                                         "reviewer": [sys.executable, str(FAKE), "reviewer"],
                                         "define": [sys.executable, str(agent)]})
        self.lab.env["DEFINE_LOG"] = str(self.log)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def draft(self, sid: str = "alpha", approve: bool = False) -> Path:
        self.lab.spec(sid, approve=approve)
        return self.lab.root / ".stip/drafts" / sid

    @staticmethod
    def line_of(path: Path, text: str) -> int:
        return next(i for i, x in enumerate(path.read_text().splitlines(), 1) if text in x)

    def view(self, sid: str = "alpha") -> dict:
        model = json.loads(self.lab.stip("status", "--json").stdout)
        return next(x for x in model["drafts"] + model["specs"] if x["id"] == sid)

    def comment_both(self, d: Path) -> None:
        self.lab.stip("comment", "alpha", "--line", str(self.line_of(d / "contract.md", OLD)), "say it is an int")
        self.lab.stip("comment", "alpha", "--line", str(self.line_of(d / "contract.md", "Callers need")), "who calls it?")

    def test_ac1_a_comment_is_stored_with_its_place_in_the_contract(self):
        d = self.draft()
        self.comment_both(d)
        comments = self.view().get("comments")
        self.assertIsInstance(comments, list, "no comments in status --json")
        c1, c2 = comments
        self.assertEqual((c1["id"], c1["state"], c1["text"]), ("c1", "open", "say it is an int"))
        self.assertEqual(c1["line"], self.line_of(d / "contract.md", OLD))
        self.assertEqual(c1["quote"], OLD)
        self.assertIn("Acceptance criteria", c1["section"])
        self.assertEqual((c2["id"], c2["section"]), ("c2", "Why"))
        self.assertTrue(c1["at"])
        p = self.lab.stip("comment", "alpha", "--line", "999", "nowhere", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertEqual(len(self.view()["comments"]), 2)

    def test_ac2_agents_and_locked_contracts_are_refused(self):
        d = self.draft()
        agent = {**self.lab.env, "STIP_AGENT": "builder"}
        line = str(self.line_of(d / "contract.md", OLD))
        self.assertEqual(self.lab.stip("comment", "alpha", "--line", line, "x", check=False, env=agent).returncode, 1)
        self.lab.stip("comment", "alpha", "--line", line, "x")
        self.assertEqual(self.lab.stip("revise", "alpha", check=False, env=agent).returncode, 1)
        self.assertFalse(self.log.exists(), "the define agent ran for an agent")
        self.lab.spec("beta")
        self.lab.plan(beta=["right"])
        self.lab.stip("run")
        p = self.lab.stip("comment", "beta", "--line", "1", "too late", check=False)
        self.assertEqual(p.returncode, 1, p.stdout)

    def test_ac3_revise_runs_the_define_agent_and_records_each_comments_fate(self):
        d = self.draft()
        self.comment_both(d)
        self.lab.stip("revise", "alpha")
        prompt = self.log.read_text()
        for needle in ("Callers need the answer", "say it is an int", "who calls it?", OLD, "c1", "c2", "alpha.answer() == 42"):
            self.assertIn(needle, prompt)
        self.assertIn(NEW, (d / "contract.md").read_text())
        self.assertTrue((d / "tests" / "int_test.py").exists())
        c1, c2 = self.view()["comments"]
        self.assertEqual((c1["state"], c1["outcome"]), ("applied", "returns an int now"))
        self.assertEqual(c2["state"], "not_applied")

    def test_ac4_the_revision_and_its_diff_show_in_status_json(self):
        d = self.draft()
        self.comment_both(d)
        self.lab.stip("revise", "alpha")
        rev = self.view().get("revision")
        self.assertIsInstance(rev, dict, "no revision in status --json")
        self.assertEqual(rev["n"], 1)
        self.assertAlmostEqual(rev["cost_usd"], 0.42)
        self.assertGreaterEqual(rev["seconds"], 0)
        self.assertTrue(rev["at"])
        self.assertEqual(rev["tokens"], {"in": 38000, "out": 6000, "cache": 31000})
        self.assertEqual(rev["changes"], 1)
        ops = [(x["op"], x["text"]) for x in rev["diff"]]
        self.assertIn(("-", OLD), ops)
        self.assertIn(("+", NEW), ops)
        self.assertLess(ops.index(("-", OLD)), ops.index(("+", NEW)))
        self.assertIn((" ", "## Why"), ops)
        self.assertEqual(sum(1 for op, _ in ops if op != " "), 2)

    def test_ac5_an_approved_spec_needs_a_new_approval(self):
        d = self.draft(approve=True)
        self.comment_both(d)
        self.lab.stip("revise", "alpha")
        v = self.view()
        self.assertEqual(v["status"], "changed")
        self.assertIsInstance(v.get("revision"), dict)
        self.lab.stip("run")
        self.assertNotIn(self.lab.state("alpha")["status"], {"building", "pr"})

    def test_ac6_undo_restores_the_draft(self):
        d = self.draft()
        before = {p.name: p.read_text() for p in [d / "contract.md", d / "spec.json"]}
        tests_before = sorted(p.name for p in (d / "tests").iterdir())
        self.comment_both(d)
        self.lab.stip("revise", "alpha")
        self.lab.stip("revise", "alpha", "--undo")
        self.assertEqual({p.name: p.read_text() for p in [d / "contract.md", d / "spec.json"]}, before)
        self.assertEqual(sorted(p.name for p in (d / "tests").iterdir()), tests_before)
        v = self.view()
        self.assertEqual([c["state"] for c in v["comments"]], ["open", "open"])
        self.assertIsNone(v.get("revision"))
        p = self.lab.stip("revise", "alpha", "--undo", check=False)
        self.assertEqual(p.returncode, 1)

    def test_ac7_a_failed_or_empty_revision_changes_nothing(self):
        d = self.draft()
        contract = (d / "contract.md").read_text()
        p = self.lab.stip("revise", "alpha", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertTrue((p.stdout + p.stderr).strip())
        self.assertFalse(self.log.exists(), "the define agent ran with no comment")
        self.comment_both(d)
        p = self.lab.stip("revise", "alpha", check=False, env={**self.lab.env, "DEFINE_MODE": "fail"})
        self.assertEqual(p.returncode, 1)
        self.assertIn("overloaded", p.stdout + p.stderr)
        self.assertEqual((d / "contract.md").read_text(), contract)
        self.assertEqual([c["state"] for c in self.view()["comments"]], ["open", "open"])
        self.assertIsNone(self.view().get("revision"))
        p = self.lab.stip("revise", "alpha", env={**self.lab.env, "DEFINE_MODE": "outside"})
        self.assertFalse((self.lab.root / "src" / "oops.py").exists(), "a file outside the draft was kept")
        self.assertIn("src/oops.py", p.stdout + p.stderr)
        self.assertIn(NEW, (d / "contract.md").read_text())

    def test_ac8_the_docs_and_the_skill_explain_it(self):
        doc = (ROOT / "docs" / "stip3.md").read_text()
        self.assertIn("## Revising a draft", doc)
        section = doc.split("## Revising a draft", 1)[1].split("\n## ", 1)[0]
        for word in ("comment", "revise", "--undo", "agents.define", "`comments`", "`revision`"):
            self.assertIn(word, section)
        self.assertIn("revise", (ROOT / "skills" / "stip-define" / "SKILL.md").read_text())


if __name__ == "__main__":
    unittest.main()
