"""Unit tests for the daily budget: the edges the acceptance tests leave out."""
import contextlib
import importlib.util
import io
import json
import os
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import types
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import CI_GH, ENGINE, GIT_ENV, NEVER, RED, Lab  # noqa: E402  (its fake agent costs $0.01 a call)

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


def kill_during_the_review(lab: Lab, tmp: Path, does: str = "") -> None:
    """A run that dies in the middle of a review, whose reviewer ran the Python lines `does` first."""
    path, at, slow = lab.root / ".stip/config.json", tmp / "review.at", tmp / "slow.py"
    config = path.read_text()
    slow.write_text(f"import pathlib, time\n{does}\npathlib.Path({str(at)!r}).write_text('')\ntime.sleep(60)\n")
    agents = {**json.loads(config)["agents"], "reviewer": [sys.executable, str(slow)]}
    path.write_text(json.dumps({**json.loads(config), "agents": agents}))
    p = subprocess.Popen([sys.executable, str(lab.root / ".stip/stip.py"), "run"], cwd=lab.root, env=lab.env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        deadline = time.time() + 60
        while not at.exists():
            assert time.time() < deadline and p.poll() is None, "no review started"
            time.sleep(0.05)
    finally:
        os.killpg(p.pid, signal.SIGKILL)
        p.wait()
        path.write_text(config)


def reviewer_that_also(lab: Lab, tmp: Path, does: str) -> None:
    """The fake reviewer, after it ran the Python lines `does` in the worktree."""
    path, also = lab.root / ".stip/config.json", tmp / "also.py"
    config = json.loads(path.read_text())
    also.write_text(f"import pathlib, subprocess, sys\n{does}\nsys.exit(subprocess.run({config['agents']['reviewer']!r}).returncode)\n")
    config["agents"]["reviewer"] = [sys.executable, str(also)]
    path.write_text(json.dumps(config))


def during_step(lab: Lab, tmp: Path, role: str, call: int, does: str) -> None:
    """Someone runs the Python lines `does` in the worktree as the fake agent of that role ends its call number `call`."""
    path, also, calls = lab.root / ".stip/config.json", tmp / f"{role}.py", tmp / f"{role}.calls"
    config, lines = json.loads(path.read_text()), "\n    ".join(does.splitlines())
    also.write_text(f"""import pathlib, subprocess, sys
code, calls = subprocess.run({config['agents'][role]!r}).returncode, pathlib.Path({str(calls)!r})
calls.write_text((calls.read_text() if calls.exists() else '') + 'x')
if calls.read_text() == {'x' * call!r}:
    {lines}
sys.exit(code)
""")
    config["agents"][role] = [sys.executable, str(also)]
    path.write_text(json.dumps(config))


SWITCH = ("subprocess.run(['git', 'switch', '-q', '-c', 'mine', 'dev'], check=True)\n"  # dev does not have the spec's files
          "pathlib.Path('mine.txt').write_text('notes')")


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

    def test_a_held_ci_fix_waits_while_someone_works_in_the_worktree_and_ends_once_they_committed(self):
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
            git("update-ref", stip.held_ref("alpha"), fix)
            git("reset", "-q", "--hard", base)
            events: list[str] = []
            s = types.SimpleNamespace(root=wt, state_dir=wt / ".git/state", save=lambda sid, st, event: events.append(event),
                                      spec_json=lambda sid, folder: {"files": ["src/"], "docs": ["more.txt"]})
            st = {"id": "alpha", "worktree": str(wt), "branch": "bot/alpha", "attempts": 2, "max_attempts": 2,
                  "ci": {"state": "fail", "paused_fix": {"from": base, "head": fix, "attempt": 2}}}

            def held() -> dict | None:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    return stip.held_fix(s, "alpha", st)

            (wt / "app.log").write_text("of a try\n")  # no file of the spec: it is nobody's work
            self.assertEqual((held()["head"], stip.worktree_in_use(s, "alpha", st), events), (fix, "", []))
            (wt / "app.log").unlink()
            self.assertTrue(stip.budget_left(st), "a paid fix was reported as abandoned")
            self.assertIn("a tested fix waits for its review", stip.ci_label(st))
            git("switch", "-q", "-c", "mine")
            self.assertEqual((held()["head"], stip.worktree_in_use(s, "alpha", st)), (fix, "mine is checked out there"))
            git("switch", "-q", "bot/alpha")
            commit("human")
            (wt / "more.txt").write_text("not committed yet")
            self.assertEqual((held()["head"], stip.worktree_in_use(s, "alpha", st)), (fix, "1 uncommitted change(s) there"))
            commit("more")  # the branch is theirs now: the hold ends, and nothing of theirs is touched
            self.assertIsNone(held())
            self.assertNotIn("paused_fix", st["ci"])
            self.assertEqual(events, ["ci fix dropped: the branch moved since the pause"])
            self.assertEqual(git("for-each-ref", "refs/stip"), "")
            self.assertEqual(sorted(x.name for x in wt.glob("*.txt")), ["base.txt", "human.txt", "more.txt"])
            self.assertFalse(stip.budget_left(st))
            self.assertNotIn("waits for its review", stip.ci_label(st))


    def repo(self, wt: Path, *steps: list[str]):
        """A worktree of alpha, and `git` in it, after these git commands."""
        def git(*args: str) -> str:
            return subprocess.run(["git", *args], cwd=wt, capture_output=True, text=True, check=True).stdout.strip()
        for args in (["init", "-q", "-b", "bot/alpha"], ["config", "user.name", "t"], ["config", "user.email", "t@example.invalid"],
                     ["config", "commit.gpgsign", "false"], ["commit", "-q", "--allow-empty", "-m", "build"], *steps):
            git(*args)
        return types.SimpleNamespace(root=wt), {"id": "alpha", "worktree": str(wt), "branch": "bot/alpha"}, git

    def test_evidence_on_another_branch_proves_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            wt = Path(tmp)
            s, st, git = self.repo(wt, ["switch", "-q", "-c", "mine"], ["commit", "-q", "--allow-empty", "-m", "elsewhere"])
            head = git("rev-parse", "HEAD")
            self.assertEqual(stip.settle(s, "alpha", st, True, {"head": head})[0], False)
            self.assertIn("did not run on the last commit of bot/alpha: mine is checked out there", st["unproven_reason"])
            (wt / "mine.txt").write_text("not the engine's\n")
            git("branch", "-q", "-f", "bot/alpha", "HEAD~1")
            proven = {"head": git("rev-parse", "bot/alpha")}
            self.assertEqual(stip.settle(s, "alpha", st, True, proven), (True, proven), "its branch did not move")
            self.assertEqual((git("rev-parse", "mine"), (wt / "mine.txt").exists()), (head, True), "the engine touched another branch")
            git("switch", "-q", "bot/alpha")

            def moves(s, sid, st):  # and it moves again while the checks run once more
                head = git("rev-parse", "HEAD")
                git("commit", "-q", "--allow-empty", "-m", "by hand")
                return True, {"head": head}

            git("commit", "-q", "--allow-empty", "-m", "by hand")
            with unittest.mock.patch.object(stip, "check_tip", moves), contextlib.redirect_stdout(io.StringIO()):
                self.assertFalse(stip.settle(s, "alpha", st, True, proven)[0])
            self.assertIn("last commit of bot/alpha: it moved while they ran", st["unproven_reason"])

    def test_another_branch_in_the_worktree_is_left_alone_and_the_spec_s_goes_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            wt = Path(tmp)
            s, st, git = self.repo(wt, ["commit", "-q", "--allow-empty", "-m", "fix"], ["switch", "-q", "-c", "mine"],
                                   ["commit", "-q", "--allow-empty", "-m", "elsewhere"])
            (wt / "mine.txt").write_text("notes\n")
            build, fix, mine = git("rev-parse", "bot/alpha~1"), git("rev-parse", "bot/alpha"), git("rev-parse", "mine")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                stip.sweep(s, "alpha", wt, "after its review")
                self.assertEqual((git("for-each-ref", "refs/stip"), out.getvalue()), ("", ""), "there was nothing to undo")
                stip.sweep(s, "alpha", wt, "after its CI fix, attempt 2", build)
            self.assertIn(f"alpha: bot/alpha is back on {build[:10]} after its CI fix, attempt 2, what it had is kept on refs/stip/swept/alpha", out.getvalue())
            self.assertEqual((git("rev-parse", "bot/alpha"), git("rev-parse", "refs/stip/swept/alpha^")), (build, fix))
            self.assertEqual((git("rev-parse", "HEAD"), git("rev-parse", "--abbrev-ref", "HEAD"), (wt / "mine.txt").read_text()),
                             (mine, "mine", "notes\n"), "the engine touched another branch")

    def test_what_changed_inside_a_submodule_is_nobodys_work_and_no_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib, wt = Path(tmp) / "lib", Path(tmp) / "wt"
            lib.mkdir()
            wt.mkdir()
            (lib / "cache").write_text("empty\n")
            self.repo(lib, ["add", "-A"], ["commit", "-q", "-m", "cache"])
            s, st, git = self.repo(wt, ["-c", "protocol.file.allow=always", "submodule", "add", "-q", str(lib), "lib"], ["commit", "-q", "-m", "lib"])
            s.spec_json = lambda sid, folder: {"files": ["lib"]}
            (wt / "lib/cache").write_text("by the checks\n")
            head = git("rev-parse", "HEAD")
            self.assertTrue(git("status", "--porcelain"))
            self.assertEqual(stip.worktree_in_use(s, "alpha", st), "")
            stip.commit_leftovers(wt, "alpha", "attempt 1")
            self.assertEqual(git("rev-parse", "HEAD"), head)

    def test_a_merge_leaves_the_worktree_when_nothing_can_be_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, wt = Path(tmp) / "repo", Path(tmp) / "wt"
            root.mkdir()
            s, st, git = self.repo(root, ["switch", "-q", "-c", "dev"], ["worktree", "add", "-q", str(wt), "bot/alpha"])
            st["worktree"] = str(wt)
            (wt / "mine.txt").write_text("notes\n")
            err = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                with unittest.mock.patch.object(stip, "keep_swept", side_effect=stip.StipError("no space left")):
                    stip.remove_worktree(s, "alpha", st)
                self.assertEqual((wt / "mine.txt").read_text(), "notes\n")
                stip.remove_worktree(s, "alpha", st)
            self.assertIn("is not removed: no space left", err.getvalue())
            self.assertEqual((wt.exists(), git("show", "refs/stip/swept/alpha:mine.txt")), (False, "notes"))
            git("worktree", "add", "-q", "-b", "mine", str(wt), "bot/alpha")  # someone's own branch: the worktree is theirs
            (wt / "mine.txt").write_text("more notes\n")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                stip.remove_worktree(s, "alpha", st)
            self.assertIn(f"is not removed: mine is checked out there. Once you are done there: git worktree remove {wt}", err.getvalue())
            self.assertEqual((wt / "mine.txt").read_text(), "more notes\n")

    def test_what_git_cannot_add_stops_no_sweep(self):
        with tempfile.TemporaryDirectory() as tmp:
            wt = Path(tmp)
            s, _, git = self.repo(wt)
            subprocess.run(["git", "init", "-q", str(wt / "nested")], check=True)  # with no commit, git refuses to add it
            (wt / "typed.txt").write_text("notes\n")
            with contextlib.redirect_stdout(io.StringIO()):
                stip.sweep(s, "alpha", wt, "after the checks")
            self.assertEqual(git("show", "refs/stip/swept/alpha:typed.txt"), "notes")
            self.assertEqual(((wt / "typed.txt").exists(), (wt / "nested/.git").exists()), (False, True))
            (wt / "typed.txt").write_text("a builder's\n")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                stip.commit_leftovers(wt, "alpha", "attempt 1")
            self.assertEqual(git("show", "--name-only", "--format=%s", "HEAD").split("\n\n"),
                             ["chore(alpha): uncommitted work from attempt 1", "typed.txt"])
            self.assertIn("alpha: a git repository in its worktree is in no commit: nested/", out.getvalue())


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
        bin_dir.mkdir(exist_ok=True)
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

    def test_a_rejected_build_set_aside_still_counts(self):
        lab = Lab(self.tmp, daily_budget_usd=5)
        lab.spec("alpha")
        lab.stip("run")
        s = stip.Stip(lab.root)
        first = stip.spent_today(s)
        self.assertGreater(first, 0)
        lab.stip("reject", "alpha", "start over")
        lab.stip("approve", "alpha")
        lab.stip("run")
        self.assertEqual(len(lab.state("alpha")["previous_builds"]), 1)  # its records moved aside
        self.assertEqual(stip.spent_today(s), round(2 * first, 4))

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

    # ----- what happens in the worktree during a pause

    def commit_all(self, lab: Lab, wt: Path, message: str) -> None:
        lab.git("-C", str(wt), "add", "-A")
        lab.git("-C", str(wt), "commit", "-q", "-m", message)

    def test_a_spec_paused_after_its_build_waits_while_someone_works_in_its_worktree(self):
        lab = Lab(self.tmp, daily_budget_usd=0.005)
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["paused"]["stage"]), ("resume", "review"))
        wt = Path(st["worktree"])
        code = wt / "src/alpha.py"
        code.write_text(code.read_text() + "# an hour of the tech lead\n")
        (wt / "mine.txt").write_text("notes\n")
        self.set_budget(lab, 1)
        why = "paused before its review, and someone works in its worktree: 1 uncommitted change(s) there"
        self.assertIn(why, lab.stip("run").stdout)
        self.assertEqual((lab.state("alpha")["status"], self.roles(lab)), ("resume", ["builder"]))
        self.assertIn("an hour of the tech lead", code.read_text(), "the review cleaned the tech lead's work")
        self.assertTrue((wt / "mine.txt").exists())
        self.assertIn(f"- alpha: {why}", lab.stip("run", "--dry-run").stdout)
        self.commit_all(lab, wt, "fix: by hand")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], self.roles(lab)), ("pr", True, ["builder", "reviewer"]))
        self.assertEqual(st["evidence"][-1]["head"], lab.git("rev-parse", "bot/alpha"), "the evidence is on another commit")
        self.assertIn("an hour of the tech lead", lab.git("show", "bot/alpha:src/alpha.py"))
        self.assertIn("checked again, its branch moved during the pause: green", self.events(lab, "alpha"))

    def test_a_log_left_during_a_pause_is_not_reviewed(self):
        lab = Lab(self.tmp, daily_budget_usd=0.005)
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        log = Path(lab.state("alpha")["worktree"]) / "app.log"
        log.write_text("of a try\n")
        reviewer_that_also(lab, self.tmp, f"assert not pathlib.Path({str(log)!r}).exists(), 'the reviewer sees it'")
        self.set_budget(lab, 1)
        self.assertIn("1 uncommitted change(s) swept out of its worktree after the pause", lab.stip("run").stdout)
        self.assertEqual((lab.state("alpha")["status"], lab.state("alpha")["review"]["verdict"]), ("pr", "ok"))
        self.assertEqual(self.swept(lab, "app.log"), "of a try")

    def test_a_red_commit_made_during_a_pause_goes_back_to_a_builder(self):
        lab = Lab(self.tmp, daily_budget_usd=0.015)
        self.with_burner(lab)
        self.qa_spec(lab)
        lab.plan(alpha=["right", "right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["paused"]["stage"], st["paused"]["proven"]), ("resume", "qa", True))
        wt = Path(st["worktree"])
        (wt / "src/alpha.py").write_text("def answer():\n    return 0\n")
        (wt / "tests/acceptance/alpha/alpha_test.py").write_text("print('AC-1 ok')\n")  # the approved tests judge it, not these
        self.commit_all(lab, wt, "wip: half an idea")
        self.set_budget(lab, 10)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 2), st["history"])
        self.assertEqual(st["evidence"][-1]["head"], lab.git("rev-parse", "bot/alpha"), "a pull request was proven on another commit")
        self.assertIn("checked again, its branch moved during the pause: red", self.events(lab, "alpha"))
        self.assertEqual(self.roles(lab), ["builder", "reviewer", "builder", "reviewer"], "the new code was not reviewed")
        prompt = next((lab.root / ".stip/state/alpha/steps").glob("*-build-2")) / "prompt.md"
        self.assertIn("This is attempt 2 of", prompt.read_text())
        self.assertIn("Someone committed on the branch while the spec was paused", prompt.read_text())

    def test_the_qa_recipes_played_before_a_commit_are_played_again(self):
        lab = Lab(self.tmp, daily_budget_usd=0.4)
        self.with_burner(lab)
        self.qa_spec(lab, qa=("qa/scenarios", "qa/smoke"))
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["paused"]["stage"], [q["recipe"] for q in st["qa"]]), ("qa", ["qa/scenarios"]))
        (Path(st["worktree"]) / "NOTES.md").write_text("by hand\n")
        self.commit_all(lab, Path(st["worktree"]), "docs: by hand")
        self.set_budget(lab, 5)
        lab.stip("run")
        self.assertEqual([c[1] for c in self.burner_calls()], ["qa/scenarios", "qa/scenarios", "qa/smoke"])
        self.assertEqual([q["recipe"] for q in lab.state("alpha")["qa"]], ["qa/scenarios", "qa/smoke"])

    def test_what_an_interrupted_step_left_does_not_stop_the_next_run(self):
        lab = Lab(self.tmp, daily_budget_usd=0.015)
        lab.spec("alpha")
        lab.plan(alpha=["right"], **{"review:alpha": "changes"})
        lab.stip("run")
        path = lab.root / ".stip/state/alpha.json"
        st = json.loads(path.read_text())
        self.assertEqual((st["status"], st["paused"]["stage"]), ("resume", "fix"))
        path.write_text(json.dumps({**st, "status": "building"}))  # the next run had gone on, and died during the fix
        (Path(st["worktree"]) / "half.txt").write_text("written by the builder that was cut\n")
        self.set_budget(lab, 1)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["review"]["fixed"]), ("pr", True, True), st["history"])
        self.assertEqual(self.roles(lab), ["builder", "reviewer", "builder"])
        self.assertIn("written by the builder", lab.git("show", "bot/alpha:half.txt"))
        self.assertEqual(st["evidence"][-1]["head"], lab.git("rev-parse", "bot/alpha"))

    def test_what_the_checks_write_in_the_worktree_is_nobodys_work(self):
        lab = Lab(self.tmp, daily_budget_usd=0.005, check="echo junk > report.txt")
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        wt = Path(lab.state("alpha")["worktree"])
        self.assertEqual(lab.git("-C", str(wt), "status", "--porcelain"), "")
        self.set_budget(lab, 1)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True), st["history"])
        self.assertNotIn("report.txt", lab.git("ls-tree", "-r", "--name-only", "bot/alpha"))
        self.assertEqual(st["evidence"][-1]["head"], lab.git("rev-parse", "bot/alpha"))
        lab.stip("check", "alpha")  # what the tech lead runs leaves its report for them to read
        self.assertTrue((wt / "report.txt").exists())

    def swept(self, lab: Lab, path: str) -> str:
        return lab.git("show", f"refs/stip/swept/alpha:{path}")

    def test_what_a_killed_review_left_is_swept_and_not_committed(self):
        lab = Lab(self.tmp, daily_budget_usd=0.005)
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        self.set_budget(lab, 1)
        kill_during_the_review(lab, self.tmp, "pathlib.Path('scratch.txt').write_text('of the reviewer')")
        self.assertIn("1 uncommitted change(s) swept out of its worktree after the interrupted run", lab.stip("run").stdout)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], self.roles(lab)), ("pr", True, ["builder", "reviewer"]), st["history"])
        self.assertNotIn("scratch.txt", lab.git("ls-tree", "-r", "--name-only", "bot/alpha"))
        self.assertEqual(self.swept(lab, "scratch.txt"), "of the reviewer")

    def test_a_run_killed_after_it_checked_a_commit_goes_on_from_the_same_step(self):
        lab = Lab(self.tmp, daily_budget_usd=0.005)
        lab.spec("alpha", max_attempts=1)  # none is left: from the first step again, the build would end unproven
        lab.plan(alpha=["right"])
        lab.stip("run")
        wt = Path(lab.state("alpha")["worktree"])
        (wt / "NOTES.md").write_text("by hand\n")
        self.commit_all(lab, wt, "docs: by hand")
        self.set_budget(lab, 1)
        kill_during_the_review(lab, self.tmp)
        self.assertIn("checked again, its branch moved during the pause: green", self.events(lab, "alpha"))
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 1), st["history"])
        self.assertNotIn("paused", st)

    def test_what_is_typed_while_the_checks_run_is_kept(self):
        lab = Lab(self.tmp, check=f"touch {self.tmp / 'checking'}; while [ ! -e {self.tmp / 'typed'} ]; do sleep 0.05; done")
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        p = subprocess.Popen([sys.executable, str(lab.root / ".stip/stip.py"), "run"], cwd=lab.root, env=lab.env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(lambda: (p.kill(), p.communicate()) if p.poll() is None else None)
        deadline = time.time() + 60
        while not (self.tmp / "checking").exists():
            self.assertLess(time.time(), deadline, "the checks did not start")
            time.sleep(0.05)
        (lab.root / ".stip/worktrees/alpha/typed.txt").write_text("during the checks\n")
        (self.tmp / "typed").write_text("")
        out = p.communicate(timeout=60)[0]
        self.assertIn("swept out of its worktree after the checks, kept on refs/stip/swept/alpha", out)
        self.assertEqual(self.swept(lab, "typed.txt"), "during the checks")
        self.assertNotIn("typed.txt", lab.git("ls-tree", "-r", "--name-only", "bot/alpha"))
        self.assertEqual(lab.state("alpha")["proven"], True)

    def test_a_qa_that_writes_in_the_worktree_holds_nothing_back(self):
        for budget in (0.4, 5):  # paused between its two recipes, then both in one run
            with self.subTest(budget=budget), tempfile.TemporaryDirectory(dir=self.tmp) as tmp:
                lab = Lab(Path(tmp), daily_budget_usd=budget)
                self.with_burner(lab)
                self.qa_spec(lab, qa=("qa/scenarios", "qa/smoke"))
                (self.tmp / "bin/burner").write_text(FAKE_BURNER.replace("run_dir = ", """db = Path(args[args.index("--target-app") + 1]) / "app.db"
assert not db.exists(), "the recipe before left it"
db.write_text("x")
run_dir = """, 1))
                lab.stip("run")
                if budget < 5:
                    self.assertEqual(lab.state("alpha")["paused"]["stage"], "qa")
                    self.set_budget(lab, 5)
                    lab.stip("run")
                st = lab.state("alpha")
                self.assertEqual((st["status"], st["proven"], [q["state"] for q in st["qa"]]), ("pr", True, ["passed", "passed"]), st["history"])
                self.assertNotIn("app.db", lab.git("ls-tree", "-r", "--name-only", "bot/alpha"))
                self.assertEqual(len(st["evidence"]), 1, "the build was checked again for a file of its QA")

    def test_a_commit_made_during_the_checks_is_not_the_one_they_checked(self):
        lab = Lab(self.tmp, check=f"[ -e {self.tmp / 'once'} ] || {{ touch {self.tmp / 'once'}; "
                                  "echo 'def answer(): return 0' > src/alpha.py; git commit -qam 'by hand'; }")
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["unproven_reason"]), ("pr", False, "the final commit failed the checks"))
        self.assertEqual([e["acceptance"]["code"] for e in st["evidence"]], [0, 1])

    def test_a_repository_the_checks_make_is_neither_in_the_pr_nor_an_error(self):
        for commit in ("", " && git -C fixture commit -q --allow-empty -m x"):
            with self.subTest(commit=bool(commit)), tempfile.TemporaryDirectory(dir=self.tmp) as tmp:
                lab = Lab(Path(tmp), check=f"[ -e fixture ] || {{ git init -q fixture{commit}; }}")
                lab.spec("alpha")
                lab.plan(alpha=["right"])
                out = lab.stip("run").stdout
                st = lab.state("alpha")
                self.assertEqual((st["status"], st["proven"], len(st["evidence"])), ("pr", True, 1), st.get("error"))
                self.assertEqual(st["evidence"][-1]["head"], lab.git("rev-parse", "bot/alpha"))
                self.assertNotIn("fixture", lab.git("ls-tree", "-r", "--name-only", "bot/alpha"))
                self.assertNotIn("swept", out, "nothing left the worktree")

    def test_a_commit_made_during_the_qa_is_checked_before_the_pr(self):
        for code, proven in (("alpha.py", False), ("other.py", True)):
            with self.subTest(code), tempfile.TemporaryDirectory(dir=self.tmp) as tmp:
                lab = Lab(Path(tmp))
                self.with_burner(lab)
                self.qa_spec(lab)
                burner = self.tmp / "bin/burner"
                burner.write_text(burner.read_text() + f"""
import subprocess
app = Path(args[args.index('--target-app') + 1])
(app / 'src/{code}').write_text('def answer():\\n    return 0\\n')
subprocess.run(['git', 'add', '-A'], cwd=app, check=True)
subprocess.run(['git', 'commit', '-q', '-m', 'by hand, during the QA'], cwd=app, check=True)
""")
                lab.stip("run")
                st = lab.state("alpha")
                self.assertEqual((st["status"], st["proven"], len(st["evidence"])), ("pr", proven, 2), st["history"])
                self.assertEqual(st["evidence"][-1]["head"], lab.git("rev-parse", "bot/alpha"))

    def test_what_a_reviewer_writes_is_not_in_the_fix_of_its_findings(self):
        lab = Lab(self.tmp)
        lab.spec("alpha")
        lab.plan(alpha=["right", "right"], **{"review:alpha": "changes"})
        reviewer_that_also(lab, self.tmp, "pathlib.Path('scratch.txt').write_text('of the reviewer')")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["review"]["fixed"]), ("pr", True, True), st["history"])
        self.assertNotIn("scratch.txt", lab.git("ls-tree", "-r", "--name-only", "bot/alpha"))
        self.assertEqual(self.swept(lab, "scratch.txt"), "of the reviewer")

    def test_a_red_commit_made_during_the_review_gets_no_qa(self):
        lab = Lab(self.tmp)
        self.with_burner(lab)
        self.qa_spec(lab)
        reviewer_that_also(lab, self.tmp, "pathlib.Path('src/alpha.py').write_text('def answer(): return 0')\n"
                           "subprocess.run(['git', 'commit', '-qam', 'by hand, during the review'], check=True)")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], len(st["evidence"])), ("pr", False, 2), st["history"])
        self.assertEqual(self.burner_calls(), [], "a QA was paid for on code whose checks are red")

    def test_a_branch_someone_checks_out_during_a_step_is_left_alone_and_the_spec_waits(self):
        for step, role, call, verdict, stage in (("an attempt", "builder", 1, "ok", "next attempt"), ("a review", "reviewer", 1, "ok", "QA"),
                                                 ("a review that finds", "reviewer", 1, "changes", "review fix"),
                                                 ("a review fix", "builder", 2, "changes", "review fix")):
            with self.subTest(step), tempfile.TemporaryDirectory(dir=self.tmp) as tmp:
                lab = Lab(Path(tmp))
                lab.spec("alpha")
                lab.plan(alpha=["right"], **{"review:alpha": verdict})
                during_step(lab, Path(tmp), role, call, SWITCH)
                self.assertIn(f"alpha: paused before its {stage}: someone works in its worktree: mine is checked out there", lab.stip("run").stdout)
                calls = len(lab.calls())
                self.assertIn("someone works in its worktree: mine is checked out there", lab.stip("run").stdout)
                st = lab.state("alpha")
                self.assertEqual((st["status"], len(lab.calls())), ("resume", calls), "a step started on another branch")
                if st.get("evidence"):
                    self.assertEqual(lab.git("rev-parse", "bot/alpha"), st["evidence"][-1]["head"], "a fix nobody checked stayed on the branch")
                wt = Path(st["worktree"])
                self.assertEqual((lab.git("rev-parse", "mine"), (wt / "mine.txt").read_text()), (lab.git("rev-parse", "dev"), "notes"))
                (wt / "mine.txt").unlink()
                lab.git("-C", str(wt), "switch", "-q", "bot/alpha")
                self.assertIn(f"paused before its {stage}: the next run continues it", lab.stip("status").stdout)
                lab.stip("run")
                st = lab.state("alpha")
                self.assertEqual((st["status"], st["proven"], st["evidence"][-1]["head"] == lab.git("rev-parse", "bot/alpha"), st["review"]["fixed"]),
                                 ("pr", True, True, verdict == "changes"), st["history"])

    def test_no_qa_is_played_on_a_branch_someone_checked_out(self):
        lab = Lab(self.tmp)
        self.with_burner(lab)
        self.qa_spec(lab, qa=("qa/one", "qa/two"))
        burner = self.tmp / "bin/burner"
        burner.write_text(burner.read_text() + f"""
if calls == 0:
    import subprocess
    subprocess.run(['git', 'switch', '-q', '-c', 'mine', 'dev'], cwd=args[args.index('--target-app') + 1], check=True)
""")
        self.assertIn("alpha: paused before its QA: someone works in its worktree: mine is checked out there", lab.stip("run").stdout)
        self.assertEqual(len(self.burner_calls()), 1)
        lab.git("-C", lab.state("alpha")["worktree"], "switch", "-q", "bot/alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], [q["state"] for q in st["qa"]], len(self.burner_calls())), ("pr", ["passed", "passed"], 2), st["history"])

    def test_a_merge_keeps_what_nobody_committed_in_the_worktree(self):
        lab = Lab(self.tmp)
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        (Path(lab.state("alpha")["worktree"]) / "mine.txt").write_text("notes\n")
        p = lab.stip("accept", "alpha")
        self.assertIn("Warning: the merge goes without them. See them with: git diff refs/stip/swept/alpha^", p.stderr)
        self.assertEqual((lab.state("alpha")["status"], self.swept(lab, "mine.txt")), ("merged", "notes"))
        self.assertIn("mine.txt", lab.git("diff", "--name-only", "refs/stip/swept/alpha^", "refs/stip/swept/alpha"))

    def test_a_test_edited_before_the_last_attempt_is_not_the_builders_fault(self):
        lab = Lab(self.tmp, daily_budget_usd=0.005)
        lab.spec("alpha", max_attempts=2)
        lab.plan(alpha=["wrong", "right"])
        lab.stip("run")
        test = Path(lab.state("alpha")["worktree"]) / "tests/acceptance/alpha/alpha_test.py"
        test.write_text("print('debug')\n" + test.read_text())
        self.set_budget(lab, 1)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 2), st["history"])

    def test_an_answer_typed_during_a_pause_reaches_the_next_attempt(self):
        lab = Lab(self.tmp, daily_budget_usd=0.005)
        lab.spec("alpha")
        lab.plan(alpha=["wrong", "right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["paused"]["stage"], st["attempts"]), ("resume", "build", 1))
        lab.stip("answer", "alpha", "Use metres.")
        self.set_budget(lab, 1)
        lab.stip("run")
        prompt = (next((lab.root / ".stip/state/alpha/steps").glob("*-build-2")) / "prompt.md").read_text()
        self.assertIn("After your last attempt the engine ran the checks and they failed", prompt)
        self.assertIn("Since then, the tech lead added:\n- Use metres.", prompt)

    def test_a_build_under_way_is_sent_back_before_its_spec_is_approved_again(self):
        lab = Lab(self.tmp, daily_budget_usd=0.005)
        lab.spec("alpha")
        lab.plan(alpha=["right", "right", "right"])
        lab.stip("run")
        paused = lab.state("alpha")
        p = lab.stip("approve", "alpha", check=False)
        self.assertEqual((p.returncode, lab.state("alpha")), (1, paused), "the pause and the cost were wiped")
        self.assertIn("alpha has a build under way on bot/alpha (status resume)", p.stderr)
        self.assertIn("stip.py reject alpha", p.stderr)
        self.set_budget(lab, 1)
        lab.stip("reject", "alpha", "wrong unit")
        lab.stip("approve", "alpha")
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["status"], lab.git("branch", "--list", "rejected/*").strip()),
                         ("pr", "rejected/alpha-1"))

    def test_a_spec_whose_branch_was_deleted_by_hand_is_approved_again(self):
        lab = Lab(self.tmp, daily_budget_usd=0.005)
        lab.spec("alpha")
        lab.plan(alpha=["right", "right"])
        lab.stip("run")
        lab.git("worktree", "remove", "--force", lab.state("alpha")["worktree"])
        lab.git("branch", "-D", "bot/alpha")
        lab.stip("approve", "alpha")
        self.set_budget(lab, 1)
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["status"], lab.state("alpha")["proven"]), ("pr", True))

    def test_what_the_tech_lead_left_in_a_parked_worktree_is_not_dropped_by_the_review(self):
        lab = Lab(self.tmp)
        lab.spec("alpha", max_attempts=1)
        lab.plan(alpha=["park"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"]), ("parked", 1))
        (Path(st["worktree"]) / "mine.txt").write_text("notes\n")
        lab.stip("answer", "alpha", "I did it by hand.")
        lab.stip("run")  # no attempt is left: the review comes next, and it cleans the worktree
        self.assertEqual((lab.state("alpha")["status"], lab.git("show", "bot/alpha:mine.txt")), ("pr", "notes"))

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

    def scenario(self, checks: list, **more) -> None:
        text = json.dumps({"checks": checks, "required": ["test"], **more})
        (self.gh_dir / "ci.new").write_text(text)
        (self.gh_dir / "ci.new").replace(self.gh_dir / "ci.json")  # a run may be reading it

    def lab(self, budget: float, max_attempts: int = 3) -> Lab:
        self.scenario([RED])
        lab = Lab(self.tmp, ci_poll_s=0.1, ci_wait_s=20, daily_budget_usd=budget)
        lab.env.update(PATH=f"{self.gh_dir / 'bin'}{os.pathsep}{lab.env['PATH']}", CI_GH_DIR=str(self.gh_dir))
        lab.git("remote", "add", "origin", str(self.gh_dir / "origin.git"))
        lab.git("push", "-q", "origin", "dev")
        lab.spec("alpha", max_attempts=max_attempts)
        lab.plan(alpha=["right", "cifix"])
        return lab

    def gh_that_merges(self) -> None:
        gh = self.gh_dir / "bin" / "gh"
        gh.write_text(gh.read_text().replace('elif a[:2] == ["pr", "create"]:', '''elif a[:2] in (["pr", "view"], ["pr", "list"]):
    print("{}" if a[1] == "view" else "[]")
elif a[:2] in (["pr", "ready"], ["pr", "merge"], ["pr", "edit"]):
    pass
elif a[:2] == ["pr", "create"]:'''))

    def configure(self, lab: Lab, **cfg) -> None:
        path = lab.root / ".stip/config.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), **cfg}, indent=2))

    def set_budget(self, lab: Lab, value) -> None:
        self.configure(lab, daily_budget_usd=value)

    def wait_for(self, what, message: str) -> None:
        deadline = time.time() + 60
        while not what():
            self.assertLess(time.time(), deadline, message)
            time.sleep(0.05)

    def events(self, lab: Lab) -> list[str]:
        return [str(h.get("event", "")) for h in lab.state("alpha").get("history", [])]

    def reruns(self) -> int:
        calls = [json.loads(x) for x in (self.gh_dir / "gh.jsonl").read_text().splitlines()]
        return len([c for c in calls if c[:2] == ["run", "rerun"]])

    def on_origin(self) -> str:
        return subprocess.run(["git", "--git-dir", str(self.gh_dir / "origin.git"), "show", "bot/alpha:src/alpha.py"],
                              capture_output=True, text=True).stdout

    def head(self, lab: Lab) -> str:
        return lab.git("-C", lab.state("alpha")["worktree"], "rev-parse", "HEAD")

    def held_refs(self, lab: Lab) -> str:
        return lab.git("for-each-ref", "--format=%(refname)", "refs/stip/held")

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
        self.assertNotIn("swept", lab.stip("run").stdout, "the fix that waits has its own ref")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], st["ci"]["state"], self.fixes(lab)), ("pr", 2, "fail", 1))
        self.assertEqual(self.events(lab)[-1], PAUSED.format("0.025"))
        self.assertNotIn("# ci ok", self.on_origin(), "an unreviewed fix was pushed")
        self.assertIn("# ci ok", lab.git("show", "refs/stip/held/alpha:src/alpha.py"), "the paid fix was dropped")
        self.assertEqual(self.head(lab), lab.git("rev-parse", "origin/bot/alpha"),
                         "try, qa and check would run a commit that is not the PR's")
        self.assertIn("CI fail: test (a tested fix waits for its review)", lab.stip("status").stdout)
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
        self.assertEqual((self.head(lab), self.held_refs(lab)), (lab.git("rev-parse", "origin/bot/alpha"), ""))

    def test_a_held_fix_outlives_a_run_that_dies_during_its_review(self):
        lab = self.lab(0.025, max_attempts=2)  # the fix used the last attempt: lost, nothing could replace it
        lab.stip("run")
        self.assertEqual(self.held_refs(lab), "refs/stip/held/alpha")
        self.set_budget(lab, 1)
        kill_during_the_review(lab, self.tmp)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], st["ci"]["state"], st["ci"]["fixes"]), ("pr", 2, "pass", 1), st["history"])
        self.assertEqual((self.fixes(lab), self.held_refs(lab), "paused_fix" in st["ci"]), (1, "", False))
        self.assertIn("# ci ok", self.on_origin())

    def test_a_held_fix_that_its_review_refuses_is_undone_for_good(self):
        lab = self.lab(0.025, max_attempts=2)
        lab.plan(alpha=["right", "cifix"], **{"ci-review:alpha": "changes"})
        lab.stip("run")
        self.assertEqual(self.held_refs(lab), "refs/stip/held/alpha")
        self.set_budget(lab, 1)
        out = lab.stip("run").stdout
        st = lab.state("alpha")
        self.assertIn("CI fix undone: a fresh reviewer found 1 medium in it", out)
        self.assertEqual((st["status"], st["ci"]["state"], st["ci"]["last_fix"]["kept"]), ("pr", "fail", False), st["history"])
        self.assertEqual((self.fixes(lab), self.reviews(lab), self.held_refs(lab), "paused_fix" in st["ci"]), (1, 2, "", False))
        self.assertNotIn("# ci ok", self.on_origin())

    def test_a_held_fix_github_refuses_is_reviewed_once_and_pushed_later(self):
        lab = self.lab(0.025, max_attempts=2)
        lab.stip("run")
        hook = self.gh_dir / "origin.git/hooks/pre-receive"
        hook.write_text("#!/bin/sh\necho protected >&2\nexit 1\n")
        hook.chmod(0o755)
        self.set_budget(lab, 1)
        for _ in range(3):
            lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((self.reviews(lab), self.fixes(lab), st["attempts"]), (2, 1, 2), "a refused push was paid for again")
        self.assertIn("protected", st["ci"]["error"])
        self.assertIn("(a reviewed fix waits for its push)", lab.stip("status").stdout)
        self.set_budget(lab, 0.001)  # nothing is left to pay for: the push does not wait for the budget
        hook.unlink()
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["ci"]["state"], st["ci"]["fixes"], self.reviews(lab)), ("pass", 1, 2), st["history"])
        self.assertIn("# ci ok", self.on_origin())
        self.assertEqual(self.held_refs(lab), "")

    def test_no_ci_fix_starts_while_someone_works_in_the_worktree(self):
        lab = self.lab(0.015, max_attempts=2)
        lab.stip("run")
        wt = Path(lab.state("alpha")["worktree"])
        (wt / "docs/alpha.md").write_text("an hour of the tech lead\n")
        (wt / "mine.txt").write_text("notes\n")
        self.set_budget(lab, 1)
        for _ in range(2):
            self.assertIn("alpha: CI red (test), its fix waits: 1 uncommitted change(s) there", lab.stip("run").stdout)
            self.assertIn("CI fail: test (its fix waits: someone works in its worktree: 1 uncommitted change(s) there)", lab.stip("status").stdout)
        self.assertEqual((self.fixes(lab), lab.state("alpha")["attempts"]), (0, 1))
        self.assertEqual(((wt / "mine.txt").read_text(), (wt / "docs/alpha.md").read_text()), ("notes\n", "an hour of the tech lead\n"))
        lab.git("-C", str(wt), "checkout", "-q", "docs/alpha.md")  # what is left is none of the spec's files
        self.assertIn("1 uncommitted change(s) swept out of its worktree before its CI fix", lab.stip("run").stdout)
        st = lab.state("alpha")
        self.assertEqual((st["ci"]["state"], self.fixes(lab), "waits" in st["ci"]), ("pass", 1, False))
        self.assertEqual(lab.git("show", "refs/stip/swept/alpha:mine.txt"), "notes")
        self.assertNotIn("mine.txt", lab.git("ls-tree", "-r", "--name-only", "origin/bot/alpha"))

    def during_the_ci_review(self, does: str, **plan) -> tuple[Lab, str]:
        """A run whose first CI fix is under review when someone runs the Python lines `does` in the worktree."""
        lab = self.lab(1)
        self.gh_that_merges()
        lab.plan(alpha=["right", "cifix"], **plan)
        during_step(lab, self.tmp, "reviewer", 2, does)  # the first review is the build's
        return lab, lab.stip("run").stdout

    BY_HAND = ("pathlib.Path('src/alpha.py').write_text('def answer(): return 0  # by hand')\n"
               "subprocess.run(['git', 'commit', '-qam', 'by hand, during the review'], check=True)")

    def test_a_commit_made_during_the_review_of_a_ci_fix_waits_for_its_push_and_no_merge_loses_it(self):
        lab, out = self.during_the_ci_review(self.BY_HAND)
        st = lab.state("alpha")
        self.assertEqual((st["ci"]["state"], st["proven"], self.fixes(lab)), ("pass", True, 1), st["history"])
        pushed = lab.git("rev-parse", "origin/bot/alpha")
        self.assertEqual((st["evidence"][-1]["head"], st["ci"]["last_fix"]["head"]), (pushed, pushed))
        self.assertEqual((lab.git("rev-parse", "bot/alpha~1"), "by hand" in self.on_origin(), "swept" in out), (pushed, False, False))
        p = lab.stip("accept", "alpha", check=False)
        self.assertIn("alpha is not merged: bot/alpha has 1 commit(s) that its pull request does not have", p.stderr)
        self.assertEqual((lab.state("alpha")["status"], Path(st["worktree"]).is_dir()), ("pr", True))
        for command in ("git push origin bot/alpha", f"git -C {st['worktree']} reset --hard origin/bot/alpha"):
            self.assertIn(command, p.stderr)
        subprocess.run(shlex.split("git push -q origin bot/alpha"), cwd=lab.root, env=lab.env, check=True)
        lab.stip("accept", "alpha")
        self.assertEqual((lab.state("alpha")["status"], "by hand" in self.on_origin()), ("merged", True))

    def test_a_commit_made_during_the_review_that_refuses_a_ci_fix_is_swept_with_it(self):
        lab, out = self.during_the_ci_review(self.BY_HAND, **{"ci-review:alpha": "changes"})
        self.assertIn("alpha: 2 commit(s) swept out of its worktree after its CI fix, attempt 2, kept on refs/stip/swept/alpha", out)
        self.assertIn("by hand", lab.git("log", "--format=%s", "refs/stip/swept/alpha"))
        self.assertNotIn("by hand", self.on_origin())
        self.assertEqual(lab.git("rev-parse", "bot/alpha"), lab.git("rev-parse", "origin/bot/alpha"))

    def test_another_branch_checked_out_during_the_review_of_a_ci_fix_is_left_alone(self):
        for verdict, state in (("ok", "pass"), ("changes", "fail")):
            with self.subTest(verdict):
                self.tearDown()
                self.setUp()
                lab, out = self.during_the_ci_review(SWITCH, **{"ci-review:alpha": verdict})
                st = lab.state("alpha")
                self.assertEqual((st["ci"]["state"], self.fixes(lab), "# ci ok" in self.on_origin()), (state, 1, state == "pass"), st["history"])
                wt = Path(st["worktree"])
                self.assertEqual((lab.git("-C", str(wt), "rev-parse", "HEAD"), (wt / "mine.txt").read_text()), (lab.git("rev-parse", "dev"), "notes"))
                self.assertEqual(lab.git("rev-parse", "bot/alpha"), lab.git("rev-parse", "origin/bot/alpha"))
                self.assertEqual("bot/alpha is back on" in out, state == "fail")
                self.assertEqual(st["evidence"][-1]["head"], lab.git("rev-parse", "origin/bot/alpha"))

    def test_a_ci_fix_whose_worktree_someone_took_is_undone_and_their_branch_left_alone(self):
        lab = self.lab(1)
        during_step(lab, self.tmp, "builder", 2, SWITCH)  # the first builder makes the build
        out = lab.stip("run").stdout
        st = lab.state("alpha")
        self.assertIn("alpha: CI fix undone: someone works in its worktree: mine is checked out there", out)
        self.assertEqual((st["status"], st["ci"]["state"], self.fixes(lab), self.reviews(lab)), ("pr", "fail", 1, 1), st["history"])
        self.assertIn("mine is checked out there", st["ci"]["waits"])
        self.assertEqual(lab.git("rev-parse", "mine"), lab.git("rev-parse", "dev"))
        self.assertEqual(lab.git("rev-parse", "bot/alpha"), lab.git("rev-parse", "origin/bot/alpha"))
        self.assertNotIn("# ci ok", self.on_origin())

    def test_a_git_repository_in_the_worktree_costs_no_ci_fix(self):
        # git add -A, the fake builder's own too, refuses a repository with no commit and links to one that has some
        for commit, told in (([], "a git repository in its worktree is in no commit: tool/"),
                             (["commit", "-q", "--allow-empty", "-m", "x"], "CI fix: undid changes outside the spec's files: tool")):
            with self.subTest(told):
                self.tearDown()
                self.setUp()
                lab = self.lab(0.015)
                lab.stip("run")
                wt = Path(lab.state("alpha")["worktree"])
                lab.git("init", "-q", str(wt / "tool"))
                if commit:
                    lab.git("-C", str(wt / "tool"), *commit)
                (wt / "tool/kept.txt").write_text("theirs")
                self.set_budget(lab, 1)
                out = lab.stip("run").stdout
                st = lab.state("alpha")
                self.assertEqual((st["ci"]["state"], st["ci"]["fixes"], st["attempts"]), ("pass", 1, 2), st["ci"].get("error"))
                self.assertIn(f"alpha: {told}", out)
                self.assertNotIn("tool", lab.git("ls-tree", "-r", "--name-only", "origin/bot/alpha"))
                self.assertEqual((wt / "tool/kept.txt").read_text(), "theirs")

    def test_a_commit_nobody_pushed_gives_the_red_ci_no_second_rerun(self):
        lab = self.lab(1, max_attempts=1)
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["ci"]["state"], self.reruns()), ("fail", 1))
        lab.git("-C", lab.state("alpha")["worktree"], "commit", "-q", "--allow-empty", "-m", "by hand")
        lab.stip("run")
        self.assertEqual(self.reruns(), 1, "GitHub was asked again for a commit it does not have")

    def test_a_spec_waits_while_another_branch_is_checked_out_in_its_worktree(self):
        lab = self.lab(0.005)
        self.scenario([{**RED, "bucket": "pass"}])
        lab.plan(alpha=["wrong", "right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["paused"]["stage"]), ("resume", "build"))
        lab.git("-C", st["worktree"], "switch", "-q", "-c", "mine")
        mine = lab.git("rev-parse", "mine")
        self.set_budget(lab, 1)
        self.assertIn("someone works in its worktree: mine is checked out there", lab.stip("run").stdout)
        self.assertEqual((lab.state("alpha")["attempts"], lab.git("rev-parse", "mine")), (1, mine), "the engine built on another branch")
        lab.git("-C", st["worktree"], "switch", "-q", "bot/alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["evidence"][-1]["head"]), ("pr", True, lab.git("rev-parse", "origin/bot/alpha")))

    def test_a_rejection_typed_as_a_fix_is_put_aside_leaves_no_ref_behind_the_next_approval(self):
        lab = self.lab(0.025)
        hook = lab.root / ".git/hooks/reference-transaction"
        reject = shlex.join([sys.executable, str(lab.root / ".stip/stip.py"), "reject", "alpha", "wrong unit"])
        hook.write_text(f"#!/bin/sh\n[ \"$1\" = committed ] || exit 0\ngrep -q refs/stip/held || exit 0\n"
                        f"rm -f {shlex.quote(str(hook))}\ncd {shlex.quote(str(lab.root))}\n"
                        f"unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE\n{reject} >&2\n")
        hook.chmod(0o755)
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["status"], self.held_refs(lab)), ("rejected", "refs/stip/held/alpha"))
        lab.stip("approve", "alpha")
        self.assertEqual(self.held_refs(lab), "")

    def test_no_ci_fix_is_paid_for_on_a_rejected_build(self):
        lab = self.lab(1)
        self.scenario([{**RED, "bucket": "pass"}])
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["ci"]["state"], "pass")
        self.scenario([RED])
        self.set_budget(lab, 0.035)
        lab.spec("beta", depends_on=["alpha"])
        lab.plan(beta=["right", "cifix"])
        lab.stip("run")
        beta = lab.state("beta")
        self.assertEqual((beta["status"], beta["base"], beta["attempts"], beta["ci"]["state"]), ("pr", "bot/alpha", 1, "fail"))
        lab.stip("reject", "alpha", "wrong unit")
        self.set_budget(lab, 1)
        out = lab.stip("run").stdout
        self.assertIn("beta: CI red (test) and built on the rejected build of alpha: reject beta too, then approve it again", out)
        self.assertEqual((lab.state("beta")["attempts"], lab.state("beta")["cost_usd"]), (1, beta["cost_usd"]))

    def test_a_held_fix_on_the_last_attempt_is_not_left_to_the_tech_lead(self):
        lab = self.lab(0.025, max_attempts=2)
        lab.spec("beta", depends_on=["alpha"])
        lab.stip("run")
        self.assertIn("paused_fix", lab.state("alpha")["ci"])
        model = json.loads(lab.stip("status", "--json").stdout)
        alpha = next(v for v in model["specs"] if v["id"] == "alpha")
        self.assertEqual((alpha["attempts"], alpha["max_attempts"], alpha["ci"]["budget_left"]), (2, 2, True))
        text = next(i["text"] for i in model["needs_you"] if i["kind"] == "ci")
        self.assertIn("the next run", text)
        self.assertNotIn("the engine stops here", text)
        self.set_budget(lab, 1)
        self.assertIn("beta: waits for the CI of alpha (fail)", lab.stip("run", "--dry-run").stdout)
        lab.stip("run", "--only", "alpha")  # as the views said
        self.assertEqual((lab.state("alpha")["ci"]["state"], lab.state("alpha")["ci"]["fixes"]), ("pass", 1))

    def test_a_run_that_only_waits_for_a_machine_goes_on_when_the_day_changes(self):
        lab = self.lab(0.025)
        self.scenario([{**RED, "bucket": "cancel"}], jobs={"8": NEVER})
        self.configure(lab, ci_no_machine_reruns=100000)
        lab.spec("beta")
        lab.plan(alpha=["right"], beta=["right"], gamma=["right"], meet=["beta", "alpha-is-done"])
        p = subprocess.Popen([sys.executable, str(lab.root / ".stip/stip.py"), "run"], cwd=lab.root, env=lab.env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            self.wait_for(lambda: lab.state("alpha").get("ci", {}).get("no_machine") == ["test"], "alpha has no open PR")
            (self.tmp / "alpha-is-done.arrived").write_text("")
            self.wait_for(lambda: lab.state("beta")["status"] == "resume", "beta was not paused")
            lab.spec("gamma")
            time.sleep(2)
            self.assertEqual((lab.state("beta")["status"], lab.state("gamma")["status"]), ("resume", "approved"))
            for meta in (lab.root / ".stip/state").glob("*/steps/*/meta.json"):  # what was spent was spent yesterday
                meta.write_text(json.dumps({**json.loads(meta.read_text()), "started": day(-1)}))
            self.wait_for(lambda: lab.state("beta")["status"] == "pr" or lab.state("gamma")["status"] == "pr",
                          "nothing started once the budget was renewed")
            self.assertEqual(lab.state("alpha")["ci"]["state"], "pending")
            self.assertIsNone(p.poll())
            self.scenario([{**RED, "bucket": "pass"}])
        finally:
            (self.tmp / "alpha-is-done.arrived").write_text("")
            self.scenario([{**RED, "bucket": "pass"}])
            out = p.communicate(timeout=90)[0]
        self.assertEqual(p.returncode, 0, out)
        self.assertEqual(lab.state("alpha")["status"], "pr", out)

    def test_a_spec_waits_while_a_worker_is_still_on_the_pull_request_below(self):
        lab = self.lab(1)
        self.scenario([{**RED, "bucket": "pass"}])
        lab.stip("run")
        lab.spec("beta", depends_on=["alpha"])
        s = stip.Stip(lab.root)
        self.assertEqual(stip.schedule(s, set())[0], ["beta"])
        for ci in ({}, lab.state("alpha")["ci"]):  # just opened: nobody read its CI yet; green: a held fix may still go
            s.state_path("alpha").write_text(json.dumps({**lab.state("alpha"), "ci": ci}))
            ready, waiting = stip.schedule(s, {"alpha"})
            self.assertEqual(ready, [])
            self.assertIn("waits for the CI of alpha", waiting["beta"])

    def test_a_held_ci_fix_never_touches_what_someone_changes_in_the_worktree(self):
        lab = self.lab(0.025)
        lab.stip("run")
        self.assertIn("paused_fix", lab.state("alpha")["ci"])
        wt = Path(lab.state("alpha")["worktree"])
        mine = {wt / "src/alpha.py": "def answer():\n    return 42  # mine\n", wt / "notes.txt": "mine\n"}
        for path, text in mine.items():  # the tech lead fixes the CI there: a tracked edit and a new file
            path.write_text(text)
        self.set_budget(lab, 1)
        waits = "ci fix waits: someone works in its worktree"
        for _ in range(2):  # the CI is still red: the fix waits for them, and the history says it once
            self.assertIn("alpha: the tested CI fix still waits for its review: 1 uncommitted change(s) there",
                          lab.stip("run").stdout)
            self.assertEqual({p: p.read_text() for p in mine}, mine)
            self.assertEqual((self.events(lab).count(waits), self.fixes(lab), self.reviews(lab)), (1, 1, 1))
            self.assertEqual(self.held_refs(lab), "refs/stip/held/alpha")
        self.scenario([{**RED, "bucket": "pass"}])  # then the CI passes without the fix
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["ci"]["state"], st["ci"]["fixes"]), ("pr", "pass", 0))
        self.assertNotIn("paused_fix", st["ci"])
        self.assertEqual({p: p.read_text() for p in mine}, mine)
        self.assertEqual((self.head(lab), self.held_refs(lab)), (lab.git("rev-parse", "origin/bot/alpha"), ""))
        self.assertNotIn("# ci ok", self.on_origin())
        self.assertEqual(self.reviews(lab), 1)
        self.assertIn("ci fix dropped: the CI passed without it", self.events(lab))

    def test_a_held_ci_fix_is_not_in_the_merge_and_accept_says_so(self):
        lab = self.lab(0.025)
        lab.stip("run")
        self.gh_that_merges()
        self.assertEqual(self.held_refs(lab), "refs/stip/held/alpha")
        p = lab.stip("accept", "alpha")
        self.assertIn("Warning: a CI fix of alpha still waits for its review: the merge goes without it.", p.stderr)
        self.assertEqual((lab.state("alpha")["status"], self.held_refs(lab)), ("merged", ""))
        self.assertNotIn("paused_fix", lab.state("alpha")["ci"])


if __name__ == "__main__":
    unittest.main()
