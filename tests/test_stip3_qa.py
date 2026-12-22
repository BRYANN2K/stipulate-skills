"""Unit tests for the QA run: the edges the acceptance tests leave out."""
import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import ENGINE, Lab  # noqa: E402

_spec = importlib.util.spec_from_file_location("stip_engine_for_qa", ENGINE)
stip = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(stip)

# A fake `burner run`, driven by FAKE_QA_MODE:
#   ok (default)  a report whose JSON is FAKE_QA_REPORT, then a done event
#   nodone        events, but no done event, and a line on stderr
#   garbage       a report.json that is not JSON
#   hang          never ends
#   second-none   a failed report on the first call, no done event on the second
#   second-void   a failed report on the first call, a report that played no scenario on the second
FAKE_BURNER = r"""#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
args = sys.argv[1:]
log = Path(os.environ["FAKE_BURNER_LOG"])
calls = len(log.read_text().splitlines()) if log.exists() else 0
with log.open("a") as f:
    f.write(json.dumps(args) + "\n")
mode = os.environ.get("FAKE_QA_MODE", "ok")
print("not json at all", flush=True)
print(json.dumps({"type": "step", "name": "create"}), flush=True)
if mode == "hang":
    time.sleep(600)
if mode == "nodone" or (mode == "second-none" and calls):
    print("sbx: the sandbox died", file=sys.stderr)
    sys.exit(5)
run_dir = Path(args[args.index("--runs-dir") + 1]) / f"run-{calls + 1}"
run_dir.mkdir(parents=True)
report = os.environ.get("FAKE_QA_REPORT", '{"metrics": {"scenarios_passed": 1, "scenarios_failed": 0}}')
if mode == "second-none":
    report = '{"metrics": {"scenarios_passed": 1, "scenarios_failed": 2}}'
if mode == "second-void":
    report = '{"metrics": {"scenarios_passed": %d, "scenarios_failed": %d}}' % ((0, 0) if calls else (1, 2))
(run_dir / "report.json").write_text("{nope" if mode == "garbage" else report)
(run_dir / "report.md").write_text("# report\n")
print(json.dumps({"type": "done", "report": "ignored: an earlier done event"}), flush=True)
print(json.dumps({"type": "done", "report": str(run_dir / "report.md")}), flush=True)
"""

TRY = {"command": "python3 -m http.server 8000", "port": 8000, "scenarios": ["Open / and read hi."]}


class QaPureTest(unittest.TestCase):
    def test_counts_prefer_the_metrics_and_fall_back_on_the_findings(self):
        self.assertEqual(stip.qa_counts({"metrics": {"scenarios_failed": 0, "scenarios_passed": 4, "scenarios_blocked": 2},
                                         "counts": {"findings": 9}}), {"failed": 0, "passed": 4, "blocked": 2})
        self.assertEqual(stip.qa_counts({"counts": {"findings": 3}}), {"failed": 3, "passed": 0, "blocked": 0})
        self.assertEqual(stip.qa_counts({"metrics": {"scenarios_passed": "many"}, "counts": {"findings": 0}}),
                         {"failed": 0, "passed": 0, "blocked": 0})

    def test_a_report_without_a_failed_count_is_unreadable(self):
        for report in ({}, [], {"metrics": {"scenarios_failed": "one"}}, {"metrics": {"scenarios_failed": True}},
                       {"counts": {"findings": -1}}, {"metrics": [], "counts": None}):
            with self.assertRaises(ValueError, msg=report):
                stip.qa_counts(report)

    def test_a_report_that_played_no_scenario_gives_no_verdict(self):
        def why(metrics: dict, findings: int = 0) -> str:
            report = {"metrics": metrics, "counts": {"findings": findings}}
            return stip.qa_reason(*stip.qa_unchecked(report, stip.qa_counts(report)))
        zeros = {"scenarios_passed": 0, "scenarios_failed": 0, "scenarios_blocked": 0}
        self.assertEqual(why(zeros), "no scenario was played")
        self.assertEqual(why({**zeros, "scenarios_blocked": 3}), "no scenario was played (3 blocked)")
        self.assertEqual(why({"scenarios_blocked": 1}), "no scenario was played (1 blocked)")  # one of the three is enough
        self.assertEqual(why({"scenarios_passed": "many", "scenarios_failed": 0}), "no scenario was played")
        self.assertEqual(why({**zeros, "a11y_pages": 4}), "no scenario was played")  # it counts scenarios: they decide
        for played in ({**zeros, "scenarios_passed": 2, "scenarios_blocked": 1}, {**zeros, "scenarios_failed": 1},
                       {"scenarios_passed": 1}):
            self.assertEqual(why(played), "", played)
        self.assertEqual(why({"scenarios_passed": 0}, findings=2), "")  # the findings are its failed count

    def test_a_report_whose_numbers_are_all_zero_gives_no_verdict(self):
        def why(metrics: object, findings: int = 0) -> str:
            report = {"metrics": metrics, "counts": {"findings": findings}}
            return stip.qa_reason(*stip.qa_unchecked(report, stip.qa_counts(report)))
        self.assertIn("burner reports nothing checked", why({"a11y_serious": 0, "a11y_pages": 0, "cost_usd": 0.17}))
        self.assertIn("a11y_pages", why({"a11y_serious": 0, "a11y_pages": 0}))  # the reason names what is 0
        self.assertIn("burner reports nothing checked", why({"scenarios_total": 0}))
        self.assertIn("burner reports nothing checked", why({"pages": 0.0, "note": "none", "strict": True}))
        self.assertIn("burner reports nothing checked", why({"a11y_pages": -1}))  # below 0 is not a page checked
        for checked in ({"a11y_serious": 0, "a11y_pages": 1}, {"a11y_pages": 0.5}, {"scenarios_total": 2}):
            self.assertEqual(why(checked), "", checked)
        for no_number in ({}, {"cost_usd": 0}, {"cost_usd": 0.17, "note": "none", "strict": False, "by_page": {}}, None, []):
            self.assertEqual(why(no_number), "", no_number)  # nothing to tell from: the failed count decides alone
        self.assertEqual(why({"a11y_serious": 0, "a11y_pages": 0}, findings=1), "")  # a finding is a failure, not a void

    def test_pages(self):
        self.assertEqual(stip.qa_pages(["/", "/stats", "/"]), ["/", "/stats"])
        for none in (None, [], "/", ["stats"], ["/", 1], [["/"]], {"/": 1}, 3, True):
            self.assertEqual(stip.qa_pages(none), [], none)
        for sound in (None, [], ["/"], ["/a", "/a/b?c=1"]):
            self.assertTrue(stip.qa_pages_sound(sound), sound)
        for bad in ("/", ["stats"], ["/", 1], [""], [None], {"/": 1}, 0, False):
            self.assertFalse(stip.qa_pages_sound(bad), bad)

    def test_qa_problems(self):
        ok = {"command": "x", "port": 1}
        self.assertEqual(stip.qa_problems({}), [])
        self.assertEqual(stip.qa_problems({"qa": []}), [])  # empty means no QA, whatever the try
        self.assertEqual(stip.qa_problems({"qa": ["qa/scenarios", "a11y-2/wcag"], "try": ok}), [])
        for bad in ("qa/scenarios", {"qa": 1}, ["qa"], ["qa/"], ["QA/scenarios"], ["qa/a/b"], [3], ["qa/sce narios"],
                    ["qa/scenarios\n"]):
            self.assertEqual(len(stip.qa_problems({"qa": bad, "try": ok})), 1, bad)
        self.assertIn("try.command", stip.qa_problems({"qa": ["qa/scenarios"], "try": {"port": 1}})[0])
        self.assertIn("try.port", stip.qa_problems({"qa": ["qa/scenarios"], "try": {"command": "x"}})[0])
        self.assertIn("try.port", stip.qa_problems({"qa": ["qa/scenarios"], "try": "nope"})[0])
        self.assertEqual(stip.qa_problems({"qa": ["qa/a11y"], "try": {**ok, "pages": ["/", "/stats"]}}), [])
        self.assertEqual(stip.qa_problems({"qa": ["qa/a11y"], "try": {**ok, "pages": []}}), [])
        for bad in ("/", ["stats"], ["/", 1], 0):
            problems = stip.qa_problems({"qa": ["qa/a11y"], "try": {**ok, "pages": bad}})
            self.assertEqual(len(problems), 1, bad)
            self.assertIn("try.pages", problems[0])
            self.assertIn(json.dumps(bad), problems[0])
        both = stip.qa_problems({"qa": ["qa/a11y"], "try": {"command": "x", "pages": "/"}})
        self.assertEqual(len(both), 2, both)  # the missing port and the pages, in one refusal
        self.assertEqual(stip.qa_problems({"try": {**ok, "pages": "/"}}), [])  # without qa, nothing reads the pages
        self.assertEqual(stip.qa_problems({"qa": [], "try": {**ok, "pages": "/"}}), [])


class QaEdgesTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.lab = lab = Lab(tmp)
        bin_dir = tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "burner").write_text(FAKE_BURNER)
        (bin_dir / "burner").chmod(0o755)
        self.log = tmp / "burner.jsonl"
        base = os.pathsep.join(d for d in lab.env.get("PATH", "").split(os.pathsep)
                               if d and not (Path(d) / "burner").exists())
        lab.env = {**lab.env, "PATH": f"{bin_dir}{os.pathsep}{base}", "FAKE_BURNER_LOG": str(self.log)}

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def build(self, sid: str = "alpha", qa=("qa/scenarios",), plan=("right",), max_attempts=4, **env) -> dict:
        lab = self.lab
        lab.spec(sid, approve=False, max_attempts=max_attempts)
        p = lab.root / ".stip/drafts" / sid / "spec.json"
        data = json.loads(p.read_text())
        data.update({"try": TRY, "qa": list(qa)})
        p.write_text(json.dumps(data))
        lab.stip("approve", sid)
        time.sleep(1.1)
        lab.plan(**{sid: list(plan)})
        lab.stip("run", env={**lab.env, **env})
        return lab.state(sid)

    def calls(self) -> list[list[str]]:
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def test_recipes_run_in_order_with_the_health_path(self):
        self.lab.spec("alpha", approve=False)
        p = self.lab.root / ".stip/drafts/alpha/spec.json"
        data = json.loads(p.read_text())
        data.update({"try": {**TRY, "health": "/healthz"}, "qa": ["qa/scenarios", "qa/smoke-2"]})
        p.write_text(json.dumps(data))
        self.lab.stip("approve", "alpha")
        time.sleep(1.1)
        self.lab.plan(alpha=["right"])
        self.lab.stip("run")
        st = self.lab.state("alpha")
        self.assertEqual([c[1] for c in self.calls()], ["qa/scenarios", "qa/smoke-2"])
        argv = self.calls()[0]
        self.assertEqual(argv[argv.index("--app-health") + 1], "/healthz")
        self.assertEqual([(q["recipe"], q["state"], q["passed"]) for q in st["qa"]],
                         [("qa/scenarios", "passed", 1), ("qa/smoke-2", "passed", 1)])
        events = [h["event"] for h in st["history"]]
        self.assertLess(events.index("qa qa/scenarios: passed"), events.index("qa qa/smoke-2: passed"))
        notes = (self.lab.root / ".stip/state/alpha/notes.md").read_text().split("## QA", 1)[1].split("## ", 1)[0]
        self.assertIn("qa/smoke-2", notes)
        self.assertIn("1 run,", notes)
        self.assertIn("report.md", notes)
        prompt = json.loads((self.lab.root / ".stip/state/alpha/qa/try.json").read_text())
        self.assertEqual(prompt, {"command": TRY["command"], "scenarios": TRY["scenarios"], "pages": ["/"]})

    def test_no_app_health_without_a_health_path(self):
        self.build()
        self.assertNotIn("--app-health", self.calls()[0])

    def test_a_spec_that_is_not_proven_runs_no_qa(self):
        st = self.build(plan=("wrong", "wrong"), max_attempts=2)
        self.assertEqual((st["status"], st["proven"]), ("pr", False))
        self.assertEqual(self.calls(), [])
        self.assertNotIn("qa", st)
        self.assertNotIn("## QA", (self.lab.root / ".stip/state/alpha/notes.md").read_text())
        self.assertEqual(json.loads(self.lab.stip("status", "--json").stdout)["specs"][0]["qa"], [])

    def test_the_failed_count_falls_back_on_the_findings(self):
        st = self.build(FAKE_QA_REPORT='{"counts": {"findings": 2}}')
        q = st["qa"][0]
        self.assertEqual((q["state"], q["failed"], q["passed"], q["blocked"], q["runs"]), ("failed", 2, 0, 0, 2))
        self.assertIn("QA failed: qa/scenarios", self.lab.stip("status").stdout)

    def test_no_done_event_is_an_error_with_burners_last_words(self):
        st = self.build(FAKE_QA_MODE="nodone")
        q = st["qa"][0]
        self.assertEqual((st["status"], q["state"], q["runs"], q["report"]), ("pr", "error", 1, None))
        self.assertIn("no done event", q["reason"])
        self.assertIn("sbx: the sandbox died", q["reason"])
        self.assertEqual(len(self.calls()), 1)  # an error is not a failure: no second run

    def test_an_unreadable_report_is_an_error(self):
        q = self.build(FAKE_QA_MODE="garbage")["qa"][0]
        self.assertEqual(q["state"], "error")
        self.assertIn("report.json", q["reason"])
        self.assertTrue(q["report"].endswith("report.md"))

    def test_a_run_over_the_timeout_is_an_error_and_the_pr_opens(self):
        cfg = self.lab.root / ".stip/config.json"
        cfg.write_text(json.dumps({**json.loads(cfg.read_text()), "qa_timeout_minutes": 0.02}))
        self.lab.git("commit", "-qam", "chore: a short QA timeout")
        st = self.build(FAKE_QA_MODE="hang")
        self.assertEqual((st["status"], st["qa"][0]["state"]), ("pr", "error"))
        self.assertIn("longer than 0.02 minutes", st["qa"][0]["reason"])

    def test_a_second_run_without_a_verdict_is_an_error_that_keeps_the_first_counts(self):
        q = self.build(FAKE_QA_MODE="second-none")["qa"][0]
        self.assertEqual((q["state"], q["failed"], q["runs"]), ("error", 2, 2))
        self.assertIn("the first run failed", q["reason"])
        self.assertTrue(q["report"].endswith("run-1/report.md"))

    def test_a_run_that_played_nothing_is_an_error_that_keeps_its_counts_and_does_not_block(self):
        st = self.build(FAKE_QA_REPORT='{"metrics": {"scenarios_passed": 0, "scenarios_failed": 0, "scenarios_blocked": 2}}')
        q = st["qa"][0]
        self.assertEqual((st["status"], q["state"], q["passed"], q["failed"], q["blocked"], q["runs"]),
                         ("pr", "error", 0, 0, 2, 1))
        self.assertEqual(q["reason"], "no scenario was played (2 blocked)")
        self.assertTrue(q["report"].endswith("run-1/report.md"))
        self.assertEqual(len(self.calls()), 1)  # no verdict is not a failure: no second run
        notes = (self.lab.root / ".stip/state/alpha/notes.md").read_text().split("## QA", 1)[1].split("## ", 1)[0]
        self.assertIn("**error**, 0 passed, 0 failed, 2 blocked", notes)
        self.assertIn("no scenario was played (2 blocked)", notes)
        self.assertNotIn("QA failed", self.lab.stip("status").stdout)
        p = self.lab.stip("accept", "alpha", "--reason", "not tried: a unit test")
        self.assertIn("gave no verdict on alpha (error: no scenario was played (2 blocked))", p.stderr)
        events = [h["event"] for h in self.lab.state("alpha")["history"]]
        self.assertFalse([e for e in events if e.startswith("merged with a failed QA")], events)

    def test_a_second_run_that_played_nothing_keeps_the_first_failure(self):
        q = self.build(FAKE_QA_MODE="second-void")["qa"][0]
        self.assertEqual((q["state"], q["failed"], q["passed"], q["runs"]), ("error", 2, 1, 2))
        self.assertEqual(q["reason"], "the first run failed, the second gave no verdict: no scenario was played")
        self.assertEqual(len(self.calls()), 2)

    def test_qa_again_prints_why_there_is_no_verdict_and_exits_1(self):
        self.build()
        void = {**self.lab.env, "FAKE_QA_REPORT": '{"metrics": {"a11y_pages": 0, "cost_usd": 0.2}, "counts": {"findings": 0}}'}
        p = self.lab.stip("qa", "alpha", check=False, env=void)
        self.assertEqual(p.returncode, 1)
        self.assertIn("qa/scenarios: error, 0 passed, 0 failed, 0 blocked (burner reports nothing checked", p.stdout)
        self.assertEqual(self.lab.state("alpha")["qa"][0]["state"], "error")

    def test_the_pages_of_the_try_reach_the_recipe_each_once(self):
        self.lab.spec("alpha", approve=False)
        p = self.lab.root / ".stip/drafts/alpha/spec.json"
        data = json.loads(p.read_text())
        data.update({"try": {**TRY, "pages": ["/stats", "/", "/stats"]}, "qa": ["qa/a11y"]})
        p.write_text(json.dumps(data))
        self.lab.stip("approve", "alpha")
        self.lab.plan(alpha=["right"])
        self.lab.stip("run")
        argv = self.calls()[0]
        prompt = json.loads(Path(argv[argv.index("--prompt-file") + 1]).read_text())
        self.assertEqual(prompt["pages"], ["/stats", "/"])

    def test_approve_names_the_bad_pages(self):
        self.lab.spec("alpha", approve=False)
        p = self.lab.root / ".stip/drafts/alpha/spec.json"
        data = json.loads(p.read_text())
        data.update({"try": {**TRY, "pages": ["/", "stats"]}, "qa": ["qa/a11y"]})
        p.write_text(json.dumps(data))
        r = self.lab.stip("approve", "alpha", check=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn('try.pages is ["/", "stats"]', r.stdout + r.stderr)
        self.assertFalse((self.lab.root / ".stip/state/alpha.json").exists(), "a refused approval records nothing")

    def test_qa_again_is_refused_to_an_agent_and_without_a_worktree(self):
        self.build()
        p = self.lab.stip("qa", "alpha", check=False, env={**self.lab.env, "STIP_AGENT": "1"})
        self.assertEqual(p.returncode, 1)
        self.assertIn("agent", p.stderr)
        self.assertEqual(len(self.calls()), 1)
        self.lab.stip("accept", "alpha", "--reason", "not tried: a unit test")
        p = self.lab.stip("qa", "alpha", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("no worktree", p.stderr)
        p = self.lab.stip("qa", "nope", check=False)
        self.assertEqual(p.returncode, 1)

    def test_qa_again_updates_the_notes_and_keeps_the_try_marks(self):
        self.build(FAKE_QA_REPORT='{"counts": {"findings": 1}}')
        self.lab.stip("try", "alpha", "--ok", "1")
        p = self.lab.stip("qa", "alpha")
        self.assertIn("qa/scenarios: passed, 1 passed, 0 failed, 0 blocked", p.stdout)
        st = self.lab.state("alpha")
        self.assertEqual(st["try_checks"]["1"]["state"], "ok")
        notes = (self.lab.root / ".stip/state/alpha/notes.md").read_text().split("## QA", 1)[1]
        self.assertIn("**passed**", notes)
        self.lab.stip("accept", "alpha")
        self.assertEqual(self.lab.state("alpha")["status"], "merged")

    def test_accept_names_a_failed_qa_with_the_untried_scenarios_and_keeps_the_reason(self):
        self.build(FAKE_QA_REPORT='{"counts": {"findings": 1}}')
        p = self.lab.stip("accept", "alpha", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("try scenarios are not ok", p.stderr)
        self.assertIn("QA qa/scenarios: failed, 0 passed, 1 failed, 0 blocked", p.stderr)
        self.assertIn("report.md", p.stderr)
        self.lab.stip("accept", "alpha", "--reason", "the recipe misreads the page")
        events = [h["event"] for h in self.lab.state("alpha")["history"]]
        self.assertIn("merged with a failed QA (qa/scenarios): the recipe misreads the page", events)
        self.assertIn("merged with 1 try checks not ok: the recipe misreads the page", events)

    def test_a_new_approval_forgets_the_old_qa(self):
        self.build(FAKE_QA_REPORT='{"counts": {"findings": 1}}')
        self.lab.stip("reject", "alpha", "the page is wrong")
        self.assertNotIn("qa", self.lab.state("alpha"))


if __name__ == "__main__":
    unittest.main()
