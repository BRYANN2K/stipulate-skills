"""Unit tests for the daily budget: the edges the acceptance tests leave out."""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import CI_GH, ENGINE, GIT_ENV, RED, Lab  # noqa: E402  (its fake agent costs $0.01 a call)

_spec = importlib.util.spec_from_file_location("stip_engine_for_budget", ENGINE)
stip = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(stip)

PAUSED = "paused: the daily budget (${}) is spent"

# A fake `burner run` for the QA. Its report costs FAKE_QA_COST (0.5 by default) and fails
# FAKE_QA_FAILED scenarios (0 by default). It logs its argv.
FAKE_BURNER = r"""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
log = Path(os.environ["FAKE_BURNER_LOG"])
calls = len(log.read_text().splitlines()) if log.exists() else 0
with log.open("a") as f:
    f.write(json.dumps(args) + "\n")
run_dir = Path(args[args.index("--runs-dir") + 1]) / f"run-{calls + 1}"
run_dir.mkdir(parents=True)
report = {"metrics": {"scenarios_passed": 1, "scenarios_failed": int(os.environ.get("FAKE_QA_FAILED", "0"))}}
cost = os.environ.get("FAKE_QA_COST", "0.5")
if cost != "none":
    report["metrics"]["cost_usd"] = json.loads(cost)
(run_dir / "report.json").write_text(json.dumps(report))
(run_dir / "report.md").write_text("# report\n")
print(json.dumps({"type": "done", "report": str(run_dir / "report.md")}), flush=True)
"""

TRY = {"command": "python3 -m http.server 8000", "port": 8000, "scenarios": ["Open / and read hi."]}


def day(offset: int = 0) -> str:
    """A local time stamp as the engine writes them, `offset` days from now."""
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() + offset * 86400))


class BudgetPureTest(unittest.TestCase):
    def test_dollars_are_written_without_trailing_zeros_or_exponents(self):
        for amount, text in ((0.5, "0.5"), (0.015, "0.015"), (0.001, "0.001"), (10, "10"), (10.0, "10"), (0, "0"),
                             (0.02, "0.02"), (12.3456, "12.3456"), (2500000.0, "2500000"), (0.00001, "0.00001")):
            self.assertEqual(stip.usd(amount), text)

    def test_only_a_number_of_dollars_is_a_budget(self):
        class Cfg:
            def __init__(self, **cfg) -> None:
                self.cfg = cfg

        self.assertIsNone(stip.daily_budget(Cfg()))
        self.assertIsNone(stip.daily_budget(Cfg(daily_budget_usd=None)))
        self.assertEqual(stip.daily_budget(Cfg(daily_budget_usd=5)), 5.0)
        self.assertEqual(stip.daily_budget(Cfg(daily_budget_usd=0)), 0.0)
        for bad in ("5", True, -1, float("nan"), float("inf"), [5], {}):
            with self.assertRaises(stip.StipError, msg=repr(bad)) as ctx:
                stip.daily_budget(Cfg(daily_budget_usd=bad))
            self.assertIn("daily_budget_usd", str(ctx.exception))

    def test_a_report_without_a_positive_cost_costs_nothing(self):
        self.assertEqual(stip.report_cost({"metrics": {"cost_usd": 0.25}}), 0.25)
        self.assertEqual(stip.report_cost({"metrics": {"cost_usd": 2}}), 2.0)
        for report in ({}, [], None, {"metrics": []}, {"metrics": {}}, {"metrics": {"cost_usd": "0.5"}},
                       {"metrics": {"cost_usd": True}}, {"metrics": {"cost_usd": -1}},
                       {"metrics": {"cost_usd": float("inf")}}, {"metrics": {"cost_usd": float("nan")}}):
            self.assertEqual(stip.report_cost(report), 0.0, report)


    def test_a_ci_fix_is_held_only_while_the_branch_stays_as_the_engine_left_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            wt = Path(tmp)

            def git(*args: str) -> str:
                return subprocess.run(["git", *args], cwd=wt, env={**os.environ, **GIT_ENV}, check=True,
                                      capture_output=True, text=True).stdout.strip()

            def commit(name: str) -> str:
                (wt / f"{name}.txt").write_text(name)
                git("add", "-A")
                git("commit", "-q", "-m", name)
                return git("rev-parse", "HEAD")

            git("init", "-q", "-b", "bot/alpha")
            git("config", "commit.gpgsign", "false")
            base, fix = commit("base"), commit("fix")
            events: list[str] = []
            s = types.SimpleNamespace(save=lambda sid, st, event: events.append(event))

            def held():
                st = {"worktree": str(wt), "branch": "bot/alpha",
                      "ci": {"paused_fix": {"from": base, "head": fix, "attempt": 2}}}
                with contextlib.redirect_stdout(io.StringIO()):
                    return stip.held_fix(s, "alpha", st), st

            fix_held, st = held()
            self.assertEqual((fix_held["head"], events), (fix, []))
            self.assertTrue(stip.budget_left({**st, "attempts": 2, "max_attempts": 2}), "a paid fix was reported as abandoned")
            git("update-ref", "refs/remotes/origin/bot/alpha", fix)  # someone pushed the branch
            fix_held, st = held()
            self.assertEqual((fix_held, "paused_fix" in st["ci"]), (None, False))
            git("update-ref", "-d", "refs/remotes/origin/bot/alpha")
            commit("human")  # someone committed on top of the held fix
            fix_held, st = held()
            self.assertEqual((fix_held, "paused_fix" in st["ci"]), (None, False))
            self.assertEqual(events, ["ci fix no longer held: the branch moved since the pause"] * 2)
            self.assertTrue((wt / "human.txt").exists() and (wt / "fix.txt").exists(), "the worktree was reset")
            self.assertFalse(stip.budget_left({**st, "attempts": 2, "max_attempts": 2}))


class BudgetTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.log = self.tmp / "burner.jsonl"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def set_budget(self, lab: Lab, value) -> None:
        path = lab.root / ".stip/config.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "daily_budget_usd": value}, indent=2))

    def events(self, lab: Lab, sid: str) -> list[str]:
        return [str(h.get("event", "")) for h in lab.state(sid).get("history", [])]

    def roles(self, lab: Lab, sid: str = "alpha") -> list[str]:
        return [c["role"] for c in lab.calls() if c["sid"] == sid]

    def budget(self, lab: Lab):
        return json.loads(lab.stip("status", "--json").stdout)["budget"]

    def with_burner(self, lab: Lab, present: bool = True) -> None:
        """Put the fake burner first on PATH, or take every burner off it."""
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        if present:
            (bin_dir / "burner").write_text(FAKE_BURNER)
            (bin_dir / "burner").chmod(0o755)
        rest = os.pathsep.join(d for d in lab.env.get("PATH", "").split(os.pathsep)
                               if d and not (Path(d) / "burner").exists())
        lab.env.update(PATH=f"{bin_dir}{os.pathsep}{rest}", FAKE_BURNER_LOG=str(self.log))

    def qa_spec(self, lab: Lab, sid: str = "alpha", qa=("qa/scenarios",)) -> None:
        lab.spec(sid, approve=False)
        path = lab.root / ".stip/drafts" / sid / "spec.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "try": TRY, "qa": list(qa)}))
        lab.stip("approve", sid)
        lab.plan(**{sid: ["right"]})

    def burner_calls(self) -> list[list[str]]:
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    # ----- today's spend

    def test_the_spend_is_what_the_records_of_today_say(self):
        s = types.SimpleNamespace(state_dir=self.tmp / "state", cfg={"daily_budget_usd": 5})

        def step(sid: str, name: str, **meta) -> None:
            folder = s.state_dir / sid / "steps" / name
            folder.mkdir(parents=True)
            (folder / "meta.json").write_text(json.dumps(meta))

        self.assertEqual(stip.spent_today(s), 0)  # no state yet
        step("alpha", "01-build-1", role="builder", kind="build-1", started=day(), cost_usd=0.25)
        step("alpha", "02-review", role="reviewer", kind="review", started=day(), cost_usd=0.5)
        step("beta", "01-revise", role="define", kind="revise", started=day(), cost_usd=1)
        step("beta", "02-build-1", role="builder", kind="build-1", started=day(-1), cost_usd=100)  # yesterday's
        step("beta", "03-build-2", role="builder", kind="build-2", started=day(), cost_usd="a lot")
        step("beta", "04-build-3", role="builder", kind="build-3", cost_usd=100)  # no start: no day
        (s.state_dir / "beta" / "steps" / "05-build-4").mkdir()
        (s.state_dir / "beta" / "steps" / "05-build-4" / "meta.json").write_text("{torn")
        self.assertEqual(stip.spent_today(s), 1.75)
        (s.state_dir / stip.QA_COSTS).write_text(
            json.dumps({"at": day(), "recipe": "qa/scenarios", "cost_usd": 0.2}) + "\n"
            + json.dumps({"at": day(-1), "recipe": "qa/scenarios", "cost_usd": 100}) + "\n"
            + "{torn\n\n" + json.dumps({"at": day(), "recipe": "qa/a11y", "cost_usd": 0.05}))
        self.assertEqual(stip.spent_today(s), 2.0)
        self.assertEqual(stip.budget_view(s), {"daily_usd": 5, "spent_today_usd": 2.0})
        self.assertIsNone(stip.budget_spent(s))
        s.cfg["daily_budget_usd"] = 2
        self.assertEqual(stip.budget_spent(s), (2.0, 2.0))  # at the budget is spent
        s.cfg["daily_budget_usd"] = "two"
        self.assertIsNone(stip.budget_view(s))  # the views go on with a value `run` refuses

    def test_a_qa_cost_is_appended_on_its_own_line_after_a_torn_one(self):
        s = types.SimpleNamespace(state_dir=self.tmp / "state")  # the folder is made when it is missing
        stip.note_qa_cost(s, day(), "qa/scenarios", "runs/r1/report.md", 0.3)
        with (s.state_dir / stip.QA_COSTS).open("a") as f:
            f.write('{"at": "' + day() + '", "cost_usd": 0.1')  # a crash left this line torn
        stip.note_qa_cost(s, day(), "qa/scenarios", None, 0.4)
        self.assertEqual(stip.spent_today(s), 0.7)

    # ----- the run

    def test_a_budget_of_zero_starts_nothing_and_a_revision_still_runs_and_counts(self):
        lab = Lab(self.tmp, daily_budget_usd=0)
        lab.spec("alpha")
        p = lab.stip("run")
        self.assertIn("daily budget spent: $0 of $0 today", p.stdout)
        self.assertEqual((lab.state("alpha")["status"], lab.calls()), ("approved", []))
        self.assertEqual(self.events(lab, "alpha"), ["approved"], "a spec that did not start has no pause to record")
        dry = lab.stip("run", "--dry-run").stdout
        self.assertIn("Ready now: none", dry)
        self.assertIn("- alpha: the daily budget ($0) is spent", dry)
        self.assertIn("Daily budget: $0 of $0 spent today", dry)
        state = lab.root / ".stip/state/alpha.json"  # as a pause left it, then approved again: it starts over
        state.write_text(json.dumps({**lab.state("alpha"), "paused": {"at": day(), "stage": "review", "proven": True}}))
        lab.stip("approve", "alpha")
        self.assertNotIn("paused", lab.state("alpha"))
        lab.stip("comment", "alpha", "--line", "4", "why?")
        lab.stip("revise", "alpha")  # started by a person: it runs whatever the budget says
        self.assertEqual(self.budget(lab), {"daily_usd": 0, "spent_today_usd": 0.01})

    def test_a_budget_nobody_can_read_stops_the_run_before_it_starts(self):
        lab = Lab(self.tmp, daily_budget_usd="ten")
        lab.spec("alpha")
        for args in (("run",), ("run", "--dry-run")):
            p = lab.stip(*args, check=False)
            self.assertEqual(p.returncode, 1, p.stdout)
            self.assertIn("daily_budget_usd", p.stderr)
        self.assertEqual((lab.state("alpha")["status"], lab.calls()), ("approved", []))
        self.assertIsNone(self.budget(lab))  # the views go on
        self.assertEqual(lab.stip("status").returncode, 0)

    def test_specs_paused_before_their_review_continue_there_proven_or_not(self):
        lab = Lab(self.tmp, daily_budget_usd=0.005)
        lab.spec("alpha")
        lab.spec("beta", max_attempts=1)
        lab.plan(alpha=["right"], beta=["wrong"], meet=["alpha", "beta"])  # the two builders run together
        p = lab.stip("run")  # both start while nothing is spent, so the day goes over by the step already running
        self.assertIn("daily budget spent: $0.02 of $0.005 today", p.stdout)
        for sid in ("alpha", "beta"):
            st = lab.state(sid)
            self.assertEqual((st["status"], st["attempts"], self.roles(lab, sid)), ("resume", 1, ["builder"]))
            self.assertEqual(self.events(lab, sid)[-1], PAUSED.format("0.005"))
            self.assertEqual(st["paused"]["stage"], "review")
        self.assertIn("paused before its review", lab.stip("status").stdout)
        before = self.events(lab, "alpha")
        lab.stip("run")  # still no budget: a paused spec is left as it is, with no new event
        self.assertEqual((self.events(lab, "alpha"), self.roles(lab, "alpha")), (before, ["builder"]))
        self.set_budget(lab, 1)
        lab.stip("run")
        alpha, beta = lab.state("alpha"), lab.state("beta")
        self.assertEqual((alpha["status"], alpha["proven"], alpha["attempts"]), ("pr", True, 1))
        self.assertEqual((beta["status"], beta["proven"], beta["attempts"]), ("pr", False, 1))
        self.assertIn("attempt budget (1) ran out", beta["unproven_reason"])
        for sid in ("alpha", "beta"):
            self.assertEqual(self.roles(lab, sid), ["builder", "reviewer"], "the build started over")
        self.assertNotIn("paused", alpha)
        self.assertEqual(alpha["review"]["verdict"], "ok")

    def test_a_spec_paused_before_its_review_fix_continues_with_the_fix(self):
        lab = Lab(self.tmp, daily_budget_usd=0.015)
        lab.spec("alpha")
        lab.plan(alpha=["right"], **{"review:alpha": "changes"})
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], self.roles(lab)), ("resume", ["builder", "reviewer"]))
        self.assertEqual(self.events(lab, "alpha")[-1], PAUSED.format("0.015"))
        self.assertEqual(len(st["review"]["findings"]), 1)
        self.set_budget(lab, 1)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["review"]["fixed"]), ("pr", True, True))
        self.assertEqual(self.roles(lab), ["builder", "reviewer", "builder"], "the review ran twice, or its fix never ran")
        self.assertIn("review fix kept", self.events(lab, "alpha"))

    # ----- the QA

    def test_a_qa_paused_between_two_recipes_continues_at_the_second(self):
        lab = Lab(self.tmp, daily_budget_usd=0.4)
        self.with_burner(lab)
        self.qa_spec(lab, qa=("qa/scenarios", "qa/smoke"))
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], [q["recipe"] for q in st["qa"]]), ("resume", ["qa/scenarios"]))
        self.assertEqual(self.events(lab, "alpha")[-1], PAUSED.format("0.4"))
        self.set_budget(lab, 5)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True))
        self.assertEqual([(q["recipe"], q["state"]) for q in st["qa"]], [("qa/scenarios", "passed"), ("qa/smoke", "passed")])
        self.assertEqual([c[1] for c in self.burner_calls()], ["qa/scenarios", "qa/smoke"], "a recipe ran twice")
        self.assertEqual(self.roles(lab), ["builder", "reviewer"])
        self.assertAlmostEqual(st["cost_usd"], 1.02)
        self.assertEqual(self.budget(lab)["spent_today_usd"], 1.02)

    def test_both_runs_of_a_failed_recipe_count_and_so_does_qa_again(self):
        lab = Lab(self.tmp, daily_budget_usd=50)
        self.with_burner(lab)
        self.qa_spec(lab)
        lab.stip("run", env={**lab.env, "FAKE_QA_FAILED": "1", "FAKE_QA_COST": "0.25"})
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["qa"][0]["state"], st["qa"][0]["runs"]), ("pr", "failed", 2))
        self.assertAlmostEqual(st["cost_usd"], 0.52)
        self.assertEqual(self.budget(lab)["spent_today_usd"], 0.52)
        self.set_budget(lab, 0.1)  # spent: `qa <id>` is started by a person, so it runs, and it counts
        lab.stip("qa", "alpha")
        self.assertEqual(len(self.burner_calls()), 3)
        self.assertAlmostEqual(lab.state("alpha")["cost_usd"], 1.02)
        self.assertEqual(self.budget(lab)["spent_today_usd"], 1.02)
        lab.stip("qa", "alpha", env={**lab.env, "FAKE_QA_COST": "none"})  # a report without a cost costs nothing
        self.assertEqual(self.budget(lab)["spent_today_usd"], 1.02)

    def test_without_burner_there_is_no_qa_to_pause_for(self):
        lab = Lab(self.tmp, daily_budget_usd=0.015)
        self.with_burner(lab, present=False)
        self.qa_spec(lab)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["qa"][0]["state"]), ("pr", "unavailable"))
        self.assertNotIn(PAUSED.format("0.015"), self.events(lab, "alpha"))

    def test_a_promotion_qa_runs_whatever_the_budget_says_and_counts(self):
        lab = Lab(self.tmp, daily_budget_usd=0, promotion=["staging"],
                  qa_promote={"recipes": ["qa/a11y", "ux/x"], "command": TRY["command"], "port": 8000})
        self.with_burner(lab)
        lab.git("branch", "staging", "main")
        data = json.loads(lab.stip("promote", "staging", "--qa", "--dry-run", "--json").stdout)
        self.assertEqual([x["state"] for x in data["qa"]], ["passed", "passed"])
        self.assertEqual(self.budget(lab), {"daily_usd": 0, "spent_today_usd": 1.0})


class BudgetCiTest(unittest.TestCase):
    """The daily budget and the CI of an open PR, with the fake gh and the bare origin of the CI tests."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.gh_dir = self.tmp / "gh"
        (self.gh_dir / "bin").mkdir(parents=True)
        gh = self.gh_dir / "bin" / "gh"
        gh.write_text(CI_GH)
        gh.chmod(0o755)
        subprocess.run(["git", "init", "-q", "--bare", str(self.gh_dir / "origin.git")], check=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def scenario(self, checks: list) -> None:
        (self.gh_dir / "ci.json").write_text(json.dumps({"checks": checks, "required": ["test"]}))

    def lab(self, budget: float, max_attempts: int = 3) -> Lab:
        self.scenario([RED])
        lab = Lab(self.tmp, ci_poll_s=0.1, ci_wait_s=20, daily_budget_usd=budget)
        lab.env.update(PATH=f"{self.gh_dir / 'bin'}{os.pathsep}{lab.env['PATH']}", CI_GH_DIR=str(self.gh_dir))
        lab.git("remote", "add", "origin", str(self.gh_dir / "origin.git"))
        lab.git("push", "-q", "origin", "dev")
        lab.spec("alpha", max_attempts=max_attempts)
        lab.plan(alpha=["right", "cifix"])
        return lab

    def set_budget(self, lab: Lab, value) -> None:
        path = lab.root / ".stip/config.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "daily_budget_usd": value}, indent=2))

    def events(self, lab: Lab) -> list[str]:
        return [str(h.get("event", "")) for h in lab.state("alpha").get("history", [])]

    def reruns(self) -> int:
        calls = [json.loads(x) for x in (self.gh_dir / "gh.jsonl").read_text().splitlines()]
        return len([c for c in calls if c[:2] == ["run", "rerun"]])

    def on_origin(self) -> str:
        return subprocess.run(["git", "--git-dir", str(self.gh_dir / "origin.git"), "show", "bot/alpha:src/alpha.py"],
                              capture_output=True, text=True).stdout

    def fixes(self, lab: Lab) -> int:
        return len([c for c in lab.calls() if c["role"] == "builder" and c["ci_fix"]])

    def reviews(self, lab: Lab) -> int:
        return len([c for c in lab.calls() if c["role"] == "reviewer"])

    def test_a_red_ci_waits_for_the_budget_before_its_fix_then_before_the_review_of_the_fix(self):
        lab = self.lab(0.015, max_attempts=2)  # the fix is the spec's last attempt: its review is still owed
        p = lab.stip("run")
        self.assertIn("daily budget spent: $0.02 of $0.015 today", p.stdout)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], st["ci"]["state"], self.fixes(lab)), ("pr", 1, "fail", 0))
        self.assertEqual(self.events(lab).count(PAUSED.format("0.015")), 1)
        lab.stip("run")  # still no budget: the CI is read again, nothing starts and nothing is added
        self.assertEqual((self.events(lab).count(PAUSED.format("0.015")), self.fixes(lab)), (1, 0))

        self.set_budget(lab, 0.025)  # enough for the fix, not for its review
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], st["ci"]["state"], self.fixes(lab)), ("pr", 2, "fail", 1))
        self.assertEqual(self.events(lab)[-1], PAUSED.format("0.025"))
        self.assertNotIn("# ci ok", self.on_origin(), "an unreviewed fix was pushed")
        self.assertIn("# ci ok", (Path(st["worktree"]) / "src/alpha.py").read_text(), "the paid fix was dropped")
        self.assertEqual(self.reviews(lab), 1)
        self.assertTrue(stip.budget_left(st), "the held fix used the last attempt: the next run still moves the spec")

        self.set_budget(lab, 1)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], st["ci"]["state"], st["ci"]["fixes"]), ("pr", 2, "pass", 1))
        self.assertIn("# ci ok", self.on_origin())
        self.assertEqual((self.fixes(lab), self.reviews(lab)), (1, 2))
        self.assertEqual(self.reruns(), 1, "a commit got a second rerun, or the held fix a rerun of the old result")
        self.assertNotIn("paused_fix", st["ci"])
        self.assertEqual(st["ci"]["last_fix"]["review"]["verdict"], "ok")

    def test_a_held_ci_fix_is_dropped_when_the_ci_passes_without_it(self):
        lab = self.lab(0.025)
        lab.stip("run")
        self.assertIn("paused_fix", lab.state("alpha")["ci"])
        self.scenario([{**RED, "bucket": "pass"}])  # the tech lead turned the CI green meanwhile
        self.set_budget(lab, 1)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["ci"]["state"], st["ci"]["fixes"]), ("pr", "pass", 0))
        self.assertNotIn("paused_fix", st["ci"])
        self.assertNotIn("# ci ok", (Path(st["worktree"]) / "src/alpha.py").read_text(), "an unreviewed fix stayed")
        self.assertNotIn("# ci ok", self.on_origin())
        self.assertEqual(self.reviews(lab), 1)
        self.assertIn("ci fix dropped: the CI passed without it", self.events(lab))


if __name__ == "__main__":
    unittest.main()
