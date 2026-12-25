"""`stip.py status --json` and `stip.py log`: the interface the cockpit and the bots read.

The JSON is versioned by `schema_version`. These tests pin the fields the
cockpit (packages/cockpit) relies on.
"""
import json
import time
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import ENGINE, FAKE, Lab  # noqa: E402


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
        # nothing was built yet: no notes, no evidence
        self.assertIsNone(alpha["notes_path"])
        self.assertIsNone(alpha["evidence"])

    def test_comments_and_revision_show_until_the_spec_starts(self):
        lab = self.lab
        lab.spec("alpha")
        lab.spec("beta", approve=False)
        lab.stip("comment", "alpha", "--line", "4", "why?")
        m = self.model()
        self.assertEqual([c["id"] for c in m["specs"][0]["comments"]], ["c1"])
        self.assertIsNone(m["specs"][0]["revision"])
        self.assertEqual((m["drafts"][0]["comments"], m["drafts"][0]["revision"]), ([], None))
        (lab.root / ".stip/drafts/beta/review.json").write_text("not json")
        self.assertEqual(self.model()["drafts"][0]["comments"], [])
        lab.stip("run")
        alpha = self.model()["specs"][0]
        self.assertEqual((alpha["status"], alpha["comments"], alpha["revision"]), ("pr", [], None))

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
        self.assertEqual(events[-2:], ["merged with 1 try checks not ok: a one-line change", "merged by the human"])

    def test_every_spec_shows_its_ci_and_a_red_one_reaches_needs_you(self):
        lab = self.lab
        lab.spec("alpha")
        lab.spec("beta", files=["src/beta.py"])
        lab.stip("run")
        views = {v["id"]: v for v in self.model()["specs"]}
        self.assertEqual(views["alpha"]["ci"], {"state": "none", "checks": [], "reruns": 0, "fixes": 0, "at": None,
                                                "counted": "required", "failed": [], "no_machine": [], "budget_left": True,
                                                "error": ""})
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

    def test_only_a_parked_spec_that_is_held_back_is_labelled_held(self):
        lab = self.lab
        lab.spec("alpha")
        path = lab.root / ".stip/state/alpha.json"
        st = lab.state("alpha")
        check = {"head": "", "reason": "AC-1 not held", "criteria": []}
        for status, held_back, label in (("parked", "criteria", "held"), ("parked", "tests", "held"), ("parked", "", "parked"),
                                         ("resume", "", "resume"), ("rejected", "criteria", "rejected")):
            with self.subTest(status=status, held_back=held_back):
                path.write_text(json.dumps({**st, "status": status, "question": "why?",
                                            "criteria_check": {**check, "held_back": held_back}}))
                view = self.model()["specs"][0]
                self.assertEqual((view["status"], view["label"]), (status, label))
                self.assertRegex(lab.stip("tui", "--simple", "--once").stdout, rf"(?m)alpha\s+{label}\b")


class TimeTest(unittest.TestCase):
    """`time` on a started spec: the agents' own seconds and the seconds until it was ready."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.lab = Lab(Path(self._tmp.name))
        self.lab.spec("alpha")
        self.lab.stip("run")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def time_of(self, **fields) -> dict:
        p = self.lab.root / ".stip/state/alpha.json"
        st = json.loads(p.read_text())
        st.update(fields)
        p.write_text(json.dumps(st))
        model = json.loads(self.lab.stip("status", "--json").stdout)
        return next(v for v in model["specs"] if v["id"] == "alpha")["time"]

    def test_a_revision_and_a_step_without_seconds_count_as_zero(self):
        steps = self.lab.root / ".stip/state/alpha/steps"
        before = self.time_of()["agents"]
        for name, meta in (("90-revise", '{"kind": "revise", "seconds": 500}'), ("91-fix", '{"kind": "fix"}'),
                           ("92-fix", "not json"), ("93-fix", '{"kind": "fix", "seconds": "long"}')):
            (steps / name).mkdir()
            (steps / name / "meta.json").write_text(meta)
        (steps / "94-fix").mkdir()  # a step that never wrote its meta
        self.assertEqual(self.time_of()["agents"], before)
        (steps / "95-ci-fix-1").mkdir()
        (steps / "95-ci-fix-1" / "meta.json").write_text('{"kind": "ci-fix-1", "seconds": 600}')
        self.assertAlmostEqual(self.time_of()["agents"], before + 600, delta=0.2)

    def test_the_total_runs_until_now_while_the_ci_is_red_and_stops_when_it_passes(self):
        ago = lambda s: time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - s))
        red = self.time_of(started_at=ago(7200), finished_at=ago(6000), ci={"state": "fail", "checks": [], "at": ago(5000)})
        self.assertAlmostEqual(red["total"], 7200, delta=120)
        green = self.time_of(ci={"state": "pass", "checks": [], "at": ago(3600)})
        self.assertAlmostEqual(green["total"], 3600, delta=5)
        merged = self.time_of(status="merged")
        self.assertAlmostEqual(merged["total"], 3600, delta=5)
        self.assertAlmostEqual(self.time_of(ci={"state": "pass", "checks": []})["total"], 1200, delta=5)  # no `at`: the PR's time
        self.assertEqual(self.time_of(started_at="yesterday"), None)


class TokensTest(unittest.TestCase):
    """The tokens of each agent step: in the step's meta, summed on the spec and in total."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def lab(self, usage, **cfg) -> Lab:
        lab = Lab(self.tmp, **cfg)
        lab.env["FAKE_USAGE"] = json.dumps(usage)
        return lab

    @staticmethod
    def engine():
        sys.path.insert(0, str(ENGINE.parent))
        try:
            import stip
        finally:
            sys.path.pop(0)
        return stip

    def test_a_streaming_agent_reports_its_tokens_on_the_result_line(self):
        lab = self.lab({"input_tokens": 10, "cache_creation_input_tokens": 5, "output_tokens": 3,
                        "cache_read_input_tokens": 7},
                       agents={"builder": [sys.executable, str(FAKE), "builder", "--stream"],
                               "reviewer": [sys.executable, str(FAKE), "reviewer", "--stream"]})
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        meta = json.loads((lab.root / ".stip/state/alpha/steps/01-build-1/meta.json").read_text())
        self.assertEqual(meta["tokens"], {"in": 15, "out": 3, "cache": 7})
        self.assertEqual(lab.state("alpha")["tokens"], {"in": 30, "out": 6, "cache": 14})  # the build and the review

    def test_a_usage_the_engine_cannot_read_counts_as_zero_and_the_run_goes_on(self):
        for n, usage in enumerate(("lots", {"input_tokens": "many", "output_tokens": None,
                                            "cache_read_input_tokens": [1], "cache_creation_input_tokens": -4})):
            with self.subTest(usage=usage):
                tmp = self.tmp / str(n)
                tmp.mkdir()
                lab = Lab(tmp)
                lab.env["FAKE_USAGE"] = json.dumps(usage)
                lab.spec("alpha")
                lab.plan(alpha=["right"])
                lab.stip("run")
                st = lab.state("alpha")
                self.assertEqual((st["status"], st["tokens"]), ("pr", {"in": 0, "out": 0, "cache": 0}))

    def test_a_state_from_before_the_tokens_counts_zero_then_adds_up(self):
        lab = self.lab({"input_tokens": 100, "output_tokens": 20})
        lab.spec("alpha")
        lab.spec("beta", files=["src/beta.py"])
        lab.plan(alpha=["right"], beta=["right"])
        lab.stip("run")
        path = lab.root / ".stip/state/beta.json"
        old = json.loads(path.read_text())
        del old["tokens"]  # as an engine before this change left it
        path.write_text(json.dumps(old))
        model = json.loads(lab.stip("status", "--json").stdout)
        views = {v["id"]: v["tokens"] for v in model["specs"]}
        self.assertEqual(views["beta"], {"in": 0, "out": 0, "cache": 0})
        self.assertEqual(model["tokens"], views["alpha"])
        self.assertEqual(model["tokens"], {"in": 200, "out": 40, "cache": 0})
        last = lab.stip("status").stdout.strip().splitlines()[-1]
        self.assertEqual(last, "Total cost: $0.04 · tokens 200 in · 40 out · 0 cache")

    def test_the_numbers_are_written_as_the_design_says(self):
        fmt = self.engine().format_tokens
        for n, want in ((0, "0"), (999, "999"), (1000, "1k"), (1499, "1k"), (186_000, "186k"), (186_500, "187k"),
                        (999_499, "999k"), (999_500, "1M"), (1_000_000, "1M"), (1_100_000, "1.1M"),
                        (2_410_000, "2.41M"), (2_414_999, "2.41M"), (12_000_000, "12M")):
            self.assertEqual(fmt(n), want, n)


class TestPlanTest(unittest.TestCase):
    """The `## How it is tested` section of a contract and the tests named after a criterion."""

    engine = staticmethod(TokensTest.engine)

    CONTRACT = ("# x: answer\n\n## Acceptance criteria (EARS)\n"
                "- AC-1: When asked, the system shall return 42.\n"
                "- AC-2: If nothing is passed, then the system shall return 42.\n")

    def test_the_section_gives_each_entry_its_title_steps_and_results(self):
        plan = self.engine().test_plan(
            self.CONTRACT + "\n## How it is tested\n- AC-1: The answer\n  1. Import it.\n  2) Call it\n"
            "     with nothing.\n  → It returns 42,\n    every time.\n  -> Nothing is printed.\n"
            "* **AC-2**: Twice\n\n## Risks\n- AC-3: not an entry\n  1. Not a step.\n")
        self.assertEqual(plan, {
            "AC-1": {"title": "The answer", "steps": ["Import it.", "Call it with nothing."],
                     "expect": ["It returns 42, every time.", "Nothing is printed."]},
            "AC-2": {"title": "Twice", "steps": [], "expect": []}})

    def test_a_badly_written_section_gives_what_it_can_and_never_fails(self):
        engine = self.engine()
        self.assertEqual(engine.test_plan(self.CONTRACT), {})
        self.assertEqual(engine.test_plan(""), {})
        plan = engine.test_plan("## how it is tested\n1. A step before any entry.\n→ lost\nsome words\n"
                                "- AC-1: First\n\n  words after a blank line\n1. Not indented.\n"
                                "- AC-1: Again\n  1. Ignored.\n")
        self.assertEqual(plan, {"AC-1": {"title": "First", "steps": ["Not indented."], "expect": []}})
        fenced = "```\n## How it is tested\n- AC-1: An example\n```\n"
        self.assertEqual(engine.test_plan(fenced), {}, "an example in a code block is not the section")

    def test_an_entry_of_the_section_is_never_read_as_a_criterion(self):
        engine = self.engine()
        before = "## How it is tested\n- AC-1: A title\n- AC-9: Not a criterion\n\n" + self.CONTRACT
        self.assertEqual(engine.contract_criteria(before), [
            {"id": "AC-1", "text": "When asked, the system shall return 42."},
            {"id": "AC-2", "text": "If nothing is passed, then the system shall return 42."}])

    def test_a_fenced_example_is_neither_a_criterion_nor_an_entry(self):
        engine = self.engine()
        scope = ("# x: answer\n\n## Scope\n- The section, in this form:\n\n  ```\n  ## How it is tested\n"
                 "  - AC-1: <a short title>\n    1. <a step>\n  ```\n\n")
        text = scope + self.CONTRACT + ("\n## How it is tested\n- AC-1: The answer\n  1. Call it.\n"
                                        "  ```\n  - AC-2: An example\n  ```\n  \u2192 42.\n")
        self.assertEqual(engine.contract_criteria(text), engine.contract_criteria(self.CONTRACT))
        self.assertEqual(engine.test_plan(text),
                         {"AC-1": {"title": "The answer", "steps": ["Call it."], "expect": ["42."]}})

    def test_a_fence_that_never_closes_hides_nothing(self):
        engine = self.engine()
        plan = "\n## How it is tested\n- AC-1: The answer\n  1. Call it.\n"
        want = {"AC-1": {"title": "The answer", "steps": ["Call it."], "expect": []}}
        for stray in ("```\n", "```python\nx = 1\n", "~~~\n", "```\nan example\n```\n\n```\n"):
            text = "# x: answer\n\n## Why\n" + stray + "\n" + self.CONTRACT + plan
            self.assertEqual(engine.contract_criteria(text), engine.contract_criteria(self.CONTRACT), stray)
            self.assertEqual(engine.test_plan(text), want, stray)
            after = self.CONTRACT + plan + "\n## Risks\n" + stray + "- AC-2: not an entry\n"
            self.assertEqual(engine.test_plan(after), want, stray)
        # a longer fence holds a shorter one, and an opening line with a language never closes a block
        nested = "````\n```python\n## How it is tested\n- AC-1: An example\n```\n````\n"
        self.assertEqual(engine.test_plan(nested), {})
        self.assertEqual(engine.test_plan(nested + self.CONTRACT + plan), want)

    def test_draft_test_names_the_entries_that_are_empty_or_still_the_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            lab = Lab(Path(tmp))
            lab.spec("alpha", approve=False)
            contract = lab.root / ".stip/drafts/alpha/contract.md"
            contract.write_text(
                "# alpha: answer\n\n## Acceptance criteria (EARS)\n" + "".join(
                    f"- AC-{n}: When asked, the system shall return 42.\n" for n in range(1, 7)) +
                "\n## How it is tested\n- AC-1: The answer\n  1. Call it.\n  \u2192 42.\n"
                "- AC-2: Only a title\n- AC-3: <a short title>\n  1. <a step>\n  \u2192 <an expected result>\n"
                "- AC-4: Only a result\n  \u2192 42.\n- AC-5: Half written\n  1. <a step>\n")
            out = lab.stip("draft-test", "alpha", check=False)
            lines = [x for x in (out.stdout + out.stderr).splitlines() if "How it is tested" in x]
            self.assertEqual(lines, ["AC-2 has no steps or results in How it is tested",
                                     "AC-3 has no entry in How it is tested",
                                     "AC-5 has no steps or results in How it is tested",
                                     "AC-6 has no entry in How it is tested"])

    def test_a_new_draft_has_no_written_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            lab = Lab(Path(tmp))
            lab.stip("new", "gamma", "--title", "a new one")
            out = lab.stip("draft-test", "gamma", check=False)
            text = out.stdout + out.stderr
            self.assertIn("AC-1 has no entry in How it is tested", text)
            self.assertIn("AC-2 has no entry in How it is tested", text)

    def test_only_definitions_name_a_test(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "a_test.py").write_text(
                "# test_ac1_in_a_comment explains test_ac2_too\nNAMES = ['test_ac3_in_a_string']\n"
                "def helper():\n    return test_ac4_called()\n\n"
                "async def test_ac5_is_async():\n    pass\n")
            (d / "b_test.go").write_text("func (s *Suite) TestAC6_Method(t *testing.T) {}\n")
            (d / "c_test.sh").write_text("test_ac7_in_shell() {\n  true\n}\ntest_ac8_called\n")
            self.assertEqual(self.engine().criterion_tests(d), {
                "AC-5": ["test_ac5_is_async"], "AC-6": ["TestAC6_Method"], "AC-7": ["test_ac7_in_shell"]})

    def test_vendored_trees_big_files_and_odd_encodings_are_not_a_problem(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for skipped in ("node_modules/pkg", ".venv/lib", "vendor", ".git"):
                (d / skipped).mkdir(parents=True)
                (d / skipped / "x_test.py").write_text("def test_ac1_vendored(): ...\n")
            (d / "big_test.py").write_text("def test_ac2_too_big(): ...\n" + "#" * self.engine().TEST_FILE_MAX)
            (d / "latin_test.py").write_bytes("# caf\xe9\ndef test_ac3_latin(): ...\n".encode("latin-1"))
            (d / "utf_test.py").write_bytes("# \u2192 caf\u00e9\ndef test_ac4_utf8(): ...\n".encode("utf-8"))
            (d / "sub").mkdir()
            (d / "sub" / "deep_test.py").write_text("def test_ac5_deep(): ...\n")
            self.assertEqual(self.engine().criterion_tests(d), {
                "AC-3": ["test_ac3_latin"], "AC-4": ["test_ac4_utf8"], "AC-5": ["test_ac5_deep"]})

    def test_tests_are_listed_under_the_criterion_they_are_named_after(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "a_test.py").write_text("class TestAC13Answers:\n    def test_ac1_returns_42(self): ...\n"
                                         "    def test_ac_2_rejects(self): ...\n    def helper(self): ...\n"
                                         "test_ac1_returns_42()\nprint('AC-1 ok')\n")
            (d / "b.test.js").write_text("test('AC-13 answers twice', () => {});\nit(\"AC-2: says no\", f);\n"
                                         "const id = 'AC-1 is not a test';\n")
            (d / "c_test.go").write_text("func TestAC1_Answers(t *testing.T) {\n\tt.Run(\"AC-2 again\", f)\n}\n")
            (d / "__pycache__").mkdir()
            (d / "__pycache__" / "x.pyc").write_bytes(b"\xff\xfe test_ac1_cached \x00")
            found = self.engine().criterion_tests(d)
            self.assertEqual(found, {
                "AC-13": ["TestAC13Answers", "AC-13 answers twice"],
                "AC-1": ["test_ac1_returns_42", "TestAC1_Answers"],
                "AC-2": ["test_ac_2_rejects", "AC-2: says no", "AC-2 again"]})
            self.assertEqual(self.engine().criterion_tests(d / "missing"), {})

    def test_a_built_spec_lists_the_tests_of_its_worktree_and_keeps_its_other_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            lab = Lab(Path(tmp))
            lab.spec("alpha", approve=False)
            d = lab.root / ".stip/drafts/alpha"
            with (d / "contract.md").open("a") as f:
                f.write("\n## How it is tested\n- AC-1: The answer\n  1. Call it.\n  → 42.\n")
            (d / "tests" / "alpha_test.py").write_text(
                (d / "tests" / "alpha_test.py").read_text() + "def test_ac1_answers():\n    pass\n")
            lab.stip("approve", "alpha")
            lab.stip("run")
            spec = json.loads(lab.stip("status", "--json").stdout)["specs"][0]
            first = spec["criteria"][0]
            self.assertEqual((first["id"], first["title"], first["steps"], first["expect"], first["tests"]),
                             ("AC-1", "The answer", ["Call it."], ["42."], ["test_ac1_answers"]))
            self.assertTrue(first["ok"] and first["known"] and first["text"], first)
            self.assertEqual(spec["total"], len(spec["criteria"]))


if __name__ == "__main__":
    unittest.main()
