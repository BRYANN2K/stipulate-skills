"""`stip.py status --json` and `stip.py log`: the interface the cockpit and the bots read.

The JSON is versioned by `schema_version`. These tests pin the fields the
cockpit (packages/cockpit) relies on.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import Lab  # noqa: E402


class StatusJsonTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.lab = Lab(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def model(self) -> dict:
        return json.loads(self.lab.stip("status", "--json").stdout)

    def test_the_model_is_versioned_and_lists_specs_drafts_and_the_run(self):
        self.lab.spec("alpha")
        self.lab.spec("beta", approve=False)
        m = self.model()
        self.assertEqual(m["schema_version"], 1)
        for key in ("project", "root", "base", "run", "specs", "drafts", "needs_you", "progress", "events"):
            self.assertIn(key, m)
        self.assertEqual(m["base"], "dev")
        self.assertEqual([v["id"] for v in m["specs"]], ["alpha"])
        self.assertEqual([d["id"] for d in m["drafts"]], ["beta"])
        alpha = m["specs"][0]
        for key in ("status", "criteria", "contract_path", "tests_path", "inputs", "try", "review", "history"):
            self.assertIn(key, alpha)
        self.assertTrue(Path(alpha["contract_path"]).is_file())

    def test_needs_you_puts_questions_first_then_reviews_then_drafts(self):
        lab = self.lab
        lab.spec("alpha")
        lab.spec("beta", files=["src/beta.py"])
        lab.plan(alpha=["park"], beta=["right"])
        lab.stip("run")
        lab.spec("gamma", approve=False)
        items = self.model()["needs_you"]
        self.assertEqual([(i["kind"], i["id"]) for i in items],
                         [("question", "alpha"), ("review", "beta"), ("approve", "gamma")])
        self.assertIn("Return 42 or 43?", items[0]["text"])
        self.assertIn("accept beta", items[1]["commands"])
        self.assertEqual(items[2]["commands"], ["approve gamma"])

    def test_a_draft_with_open_questions_offers_no_approval(self):
        self.lab.spec("alpha", approve=False)
        p = self.lab.root / ".stip/drafts/alpha/spec.json"
        data = json.loads(p.read_text())
        data["questions"] = ["CSV or JSON?"]
        p.write_text(json.dumps(data))
        item = self.model()["needs_you"][0]
        self.assertEqual((item["kind"], item["commands"]), ("approve", []))
        self.assertIn("open question", item["text"])

    def test_an_approved_draft_edited_afterwards_shows_as_changed_at_once(self):
        lab = self.lab
        lab.spec("alpha")
        lab.spec("beta")
        test = lab.root / ".stip/drafts/alpha/tests/alpha_test.py"
        test.write_text(test.read_text() + "# fixed after approval\n")
        specs = {v["id"]: v for v in self.model()["specs"]}
        self.assertEqual(specs["alpha"]["status"], "changed")
        self.assertIn("approve it again", specs["alpha"]["detail"])
        self.assertEqual(specs["beta"]["status"], "approved")
        item = next(i for i in self.model()["needs_you"] if i["id"] == "alpha")
        self.assertEqual((item["kind"], item["commands"]), ("changed", ["approve alpha"]))
        self.assertEqual(lab.state("alpha")["status"], "approved", "status only shows it; the state is not rewritten")
        lab.stip("approve", "alpha")
        self.assertEqual({v["id"]: v["status"] for v in self.model()["specs"]}["alpha"], "approved")

    def test_log_prints_the_latest_step_or_a_given_one(self):
        self.lab.spec("alpha")
        self.lab.plan(alpha=["wrong", "right"])
        self.lab.stip("run")
        self.assertIn("alpha · 03-review", self.lab.stip("log", "alpha").stdout)
        self.assertIn("alpha · 01-build-1", self.lab.stip("log", "alpha", "--step", "1").stdout)
        self.assertNotEqual(self.lab.stip("log", "nope", check=False).returncode, 0)

    def test_a_try_and_a_merge_without_a_try_are_kept_in_the_history(self):
        lab = self.lab
        lab.spec("alpha", approve=False)
        p = lab.root / ".stip/drafts/alpha/spec.json"
        data = json.loads(p.read_text())
        data["try"] = {"command": "python3 -c pass", "scenarios": ["it runs"]}
        p.write_text(json.dumps(data))
        lab.stip("approve", "alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        lab.stip("try", "alpha", "--run")
        events = [h["event"] for h in lab.state("alpha")["history"]]
        self.assertIn("tried by the human", events)
        lab.stip("accept", "alpha", "--untried", "a one-line change")
        events = [h["event"] for h in lab.state("alpha")["history"]]
        self.assertEqual(events[-2:], ["merged without a try: a one-line change", "merged by the human"])

    def test_every_spec_shows_its_ci_and_a_red_one_reaches_needs_you(self):
        lab = self.lab
        lab.spec("alpha")
        lab.spec("beta", files=["src/beta.py"])
        lab.stip("run")
        views = {v["id"]: v for v in self.model()["specs"]}
        self.assertEqual(views["alpha"]["ci"], {"state": "none", "checks": [], "reruns": 0, "fixes": 0, "at": None,
                                                "counted": "required", "failed": [], "budget_left": True, "error": ""})
        st = lab.state("alpha")  # as a run leaves it when a required check is red and the budget is spent
        st.update(pr="https://github.com/o/lab/pull/7", attempts=st["max_attempts"])
        st["ci"] = {"state": "fail", "reruns": 1, "fixes": 0, "at": "2026-12-20T03:00:00", "counted": "required",
                    "checks": [{"name": "commitlint", "bucket": "fail", "required": True, "link": "https://x.invalid/1"},
                               {"name": "scan", "bucket": "fail", "required": False, "link": ""}]}
        (lab.root / ".stip/state/alpha.json").write_text(json.dumps(st))
        m = self.model()
        alpha = next(v for v in m["specs"] if v["id"] == "alpha")
        self.assertEqual((alpha["ci"]["state"], alpha["ci"]["failed"], alpha["ci"]["budget_left"]),
                         ("fail", ["commitlint"], False))
        self.assertEqual([(i["kind"], i["id"]) for i in m["needs_you"]],
                         [("ci", "alpha"), ("review", "alpha"), ("review", "beta")])
        text = m["needs_you"][0]["text"]
        self.assertIn("commitlint", text)
        self.assertNotIn("scan", text, "a check that does not count was reported as the red CI")
        self.assertIn("CI fail: commitlint", lab.stip("status").stdout)
        self.assertIn("CI !", lab.stip("tui", "--once").stdout)


if __name__ == "__main__":
    unittest.main()
