"""Unit tests for the checks of a sandboxed spec: the edges the acceptance tests leave out."""
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_builder_sandbox import FAKE_BURNER  # noqa: E402  (its `exec` runs the command in a copy of APP)
from test_stip3_engine import CI_GH, Lab, stip  # noqa: E402

NO_CHECKS = "the sandbox could not run the checks"


def burner_said(code: int = 0, out: str = "", err: str = "", timed_out: bool = False):
    return stip.Result(code, out, err, timed_out, 1.0)


def result(**fields) -> str:
    return json.dumps({"schema_version": "1", "command": "c", "seconds": 0.1, **fields})


class SandboxResultTest(unittest.TestCase):
    """What the engine reads from one `burner exec`."""

    def test_the_code_and_the_tail_are_the_commands(self):
        out = result(exit_code=3, output_tail="boom", timed_out=False)
        self.assertEqual(stip.sandbox_check(burner_said(out=out), 10), (3, "boom"))
        self.assertEqual(stip.sandbox_check(burner_said(out=result(exit_code=0)), 10), (0, ""))

    def test_a_result_on_several_lines_after_other_output_is_read(self):
        out = "recipe catalog updated {\n" + json.dumps({"exit_code": 1, "output_tail": "x"}, indent=2) + "\n"
        self.assertEqual(stip.sandbox_check(burner_said(out=out), 10), (1, "x"))

    def test_an_exit_code_inside_the_result_is_not_the_commands(self):
        # a step of burner's own, or the command printing what looks like a result: neither is the verdict
        inner = result(exit_code=1, output_tail='{"exit_code": 0}', install={"exit_code": 0, "timed_out": False})
        self.assertEqual(stip.sandbox_check(burner_said(out=inner), 10), (1, '{"exit_code": 0}'))
        with self.assertRaises(stip.ChecksNotRun):
            stip.sandbox_check(burner_said(out=result(output_tail="x", install={"exit_code": 0})), 10)

    def test_output_nested_too_deep_to_read_is_passed_over(self):
        out = '{"a":' * 3000 + "\n" + result(exit_code=1, output_tail="real")
        self.assertEqual(stip.sandbox_check(burner_said(out=out), 10), (1, "real"))

    def test_the_last_result_on_stdout_is_burners(self):
        out = result(exit_code=0, output_tail="printed by the command") + "\n" + result(exit_code=1, output_tail="real")
        self.assertEqual(stip.sandbox_check(burner_said(out=out), 10), (1, "real"))

    def test_a_command_stopped_at_its_time_limit_is_red_as_on_the_host(self):
        for code in (None, 0):
            with self.subTest(code=code):
                out = result(exit_code=code, output_tail="slow", timed_out=True)
                self.assertEqual(stip.sandbox_check(burner_said(out=out), 10), (124, "slow"))
        out = result(exit_code=137, output_tail="killed", timed_out=True)
        self.assertEqual(stip.sandbox_check(burner_said(out=out), 10), (137, "killed"))

    def test_without_a_result_nothing_is_known_about_the_code(self):
        cases = {
            "burner failed": (burner_said(3, err="recipe catalog updated\nsbx: not logged in\n"), "sbx: not logged in"),
            "no output": (burner_said(1), "exit 1"),
            "only stdout": (burner_said(1, out="error: no such folder\n"), "no such folder"),
            "no json": (burner_said(out="the sandbox is gone\n"), "no result"),
            "no exit code": (burner_said(out=result(output_tail="x")), "no result"),
            "a text exit code": (burner_said(out=result(exit_code="0")), "no result"),
            "a true exit code": (burner_said(out=result(exit_code=True)), "no result"),
            "burner ran too long": (burner_said(124, timed_out=True), "longer than"),
            # burner's own exit code is not the command's: a result does not excuse it
            "a result and a failure": (burner_said(1, out=result(exit_code=1, output_tail="x")), "exit 1"),
        }
        for name, (said, expected) in cases.items():
            with self.subTest(name), self.assertRaises(stip.ChecksNotRun) as caught:
                stip.sandbox_check(said, 10)
            self.assertTrue(str(caught.exception).startswith(NO_CHECKS), str(caught.exception))
            self.assertIn(expected, str(caught.exception))

    def test_a_refusal_quotes_burners_error_line_not_its_usage(self):
        err = 'recipe catalog updated\nburner: unknown command "exec"\nusage: burner <command> [flags]\n  run\n  preview\n'
        with self.assertRaises(stip.ChecksNotRun) as caught:
            stip.sandbox_check(burner_said(2, err=err), 10)
        self.assertIn('burner: unknown command "exec"', str(caught.exception))
        self.assertNotIn("usage", str(caught.exception))
        self.assertNotIn("preview", str(caught.exception))


class SandboxLab(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.bin_dir = self.tmp / "bin"
        self.bin_dir.mkdir()
        (self.bin_dir / "burner").write_text(FAKE_BURNER)
        (self.bin_dir / "burner").chmod(0o755)
        self.log = self.tmp / "burner.jsonl"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def lab(self, modes: str = "right", execs: str = "ok", **cfg) -> Lab:
        lab = Lab(self.tmp, **{"builder_sandbox": "dev/agent-dev", **cfg})
        lab.env["PATH"] = f"{self.bin_dir}{os.pathsep}{self.path_without_burner(lab)}"
        lab.env["FAKE_BURNER_LOG"] = str(self.log)
        lab.env["FAKE_SANDBOX_MODES"] = modes
        lab.env["FAKE_EXEC_MODES"] = execs
        return lab

    def path_without_burner(self, lab: Lab) -> str:
        return os.pathsep.join(d for d in lab.env.get("PATH", "").split(os.pathsep)
                               if d and not (Path(d) / "burner").exists())

    def rows(self, path: Path) -> list[dict]:
        return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []

    def runs(self) -> list[dict]:
        return self.rows(self.log)

    def execs(self) -> list[dict]:
        return self.rows(self.log.with_name(self.log.name + ".exec"))

    def step(self, lab: Lab, name: str) -> Path:
        return next((lab.root / ".stip/state/alpha/steps").glob(f"*-{name}"))

    def with_ci(self, lab: Lab) -> Path:
        """A fake GitHub whose one check turns green once the branch holds `# ci ok`."""
        gh_dir = self.tmp / "gh"
        (gh_dir / "bin").mkdir(parents=True)
        (gh_dir / "bin" / "gh").write_text(CI_GH)
        (gh_dir / "bin" / "gh").chmod(0o755)
        subprocess.run(["git", "init", "-q", "--bare", str(gh_dir / "origin.git")], check=True)
        (gh_dir / "ci.json").write_text(json.dumps({"required": ["test"], "checks": [
            {"name": "test", "bucket": "marker", "link": "https://ci.example.invalid/build/1"}]}))
        lab.env.update(PATH=f"{gh_dir / 'bin'}{os.pathsep}{lab.env['PATH']}", CI_GH_DIR=str(gh_dir))
        lab.git("remote", "add", "origin", str(gh_dir / "origin.git"))
        lab.git("push", "-q", "origin", "dev")
        return gh_dir


class ChecksSandboxUnitTest(SandboxLab):
    def test_the_exec_line_is_burners_own_and_nothing_runs_in_the_worktree(self):
        lab = self.lab(check="touch ran-here.txt && echo check-ok", test_timeout_s=90)
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True), st.get("history"))
        wt = lab.root / ".stip/worktrees/alpha"
        acceptance = "python3 tests/acceptance/alpha/alpha_test.py"
        calls = [c["argv"] for c in self.execs()]
        # one evaluation, two sandboxes: no review fix moved the branch, so the commit is not checked twice
        self.assertEqual([c[c.index("--cmd") + 1] for c in calls], [acceptance, "touch ran-here.txt && echo check-ok"])
        first = calls[0]
        self.assertEqual(first[0], "exec")
        self.assertEqual(Path(first[1]).resolve(), wt.resolve())
        self.assertEqual(Path(first[first.index("--runs-dir") + 1]).resolve(),
                         (lab.root / ".stip/state/alpha/checks").resolve())
        self.assertEqual(first[first.index("--timeout-min") + 1], "2", "90 seconds, in whole minutes")
        self.assertEqual(first[-1], "--json")
        self.assertNotIn("--yes", first, "`burner exec` has no --yes")
        self.assertEqual({c["agent"] for c in self.execs()}, {"builder"})
        # the check wrote its file in the copy: the worktree never saw the command
        self.assertFalse((wt / "ran-here.txt").exists())
        self.assertEqual(lab.git("ls-tree", "-r", "--name-only", st["branch"]).count("ran-here.txt"), 0)
        ev = st["evidence"][-1]
        self.assertEqual((ev["acceptance"]["where"], ev["check"]["where"]), ("sandbox", "sandbox"))
        self.assertEqual(ev["criteria"], {"AC-1": True})
        self.assertIn("burner exec", (lab.root / ".stip/state/alpha/notes.md").read_text())

    def test_a_red_acceptance_in_the_sandbox_tells_the_next_attempt(self):
        lab = self.lab("wrong,repair")
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["proven"], st["attempts"]), (True, 2), st.get("history"))
        first = st["evidence"][0]["acceptance"]
        self.assertEqual((first["code"], first["where"]), (1, "sandbox"))
        self.assertIn("AssertionError", first["tail"])
        prompt = (self.step(lab, "build-2") / "prompt.md").read_text()
        self.assertIn("AssertionError", prompt)
        self.assertIn("in the sandbox", prompt)

    def test_a_result_on_several_lines_is_read(self):
        lab = self.lab(execs="pretty")
        lab.spec("alpha")
        lab.stip("run")
        self.assertTrue(lab.state("alpha")["proven"])

    def test_a_command_stopped_at_its_time_limit_is_a_red_attempt(self):
        lab = self.lab(execs="timeout")
        lab.spec("alpha", max_attempts=1)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", False, 1), st.get("history"))
        self.assertEqual(st["evidence"][-1]["acceptance"]["code"], 124)

    def test_a_burner_that_cannot_run_the_checks_parks_with_no_verdict_on_the_attempt(self):
        lab = self.lab(execs="fail")
        lab.spec("alpha", max_attempts=4)
        lab.stip("run", check=False)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"]), ("parked", 1), st.get("history"))
        self.assertTrue(st["question"].startswith(f"{NO_CHECKS} (burner exec exit 3): "), st["question"])
        self.assertIn("sbx: not logged in", st["question"])
        self.assertEqual(st.get("evidence", []), [], "no evidence: the attempt is neither green nor red")
        events = [h["event"] for h in st["history"]]
        self.assertFalse(any("red" in e or "green" in e for e in events), events)
        self.assertEqual((len(self.runs()), len(self.execs())), (1, 1))
        # the whole of what burner said is kept, and the reason says where
        kept = lab.root / ".stip/state/alpha/checks/burner-exec.txt"
        self.assertIn(".stip/state/alpha/checks/burner-exec.txt", st["question"])
        self.assertIn("recipe catalog updated", kept.read_text())
        self.assertIn("exec ", kept.read_text())

    def test_an_old_burner_without_exec_parks_with_its_error_line(self):
        for mode, said in (("noexec", 'burner: unknown command "exec"'), ("nojson", "no result"), ("nocode", "no result")):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                self.tmp, self.log = Path(tmp), Path(tmp) / "burner.jsonl"
                lab = self.lab(execs=mode)
                lab.spec("alpha")
                lab.stip("run", check=False)
                st = lab.state("alpha")
                self.assertEqual((st["status"], st["attempts"]), ("parked", 1), st.get("history"))
                self.assertTrue(st["question"].startswith(NO_CHECKS), st["question"])
                self.assertIn(said, st["question"])
                self.assertEqual(len(self.runs()), 1)

    def test_after_the_answer_the_checks_run_before_any_new_attempt(self):
        lab = self.lab(execs="fail,ok")
        lab.spec("alpha", max_attempts=1)  # the only attempt is the one the sandbox could not check
        lab.stip("run", check=False)
        self.assertEqual(lab.state("alpha")["status"], "parked")
        lab.stip("answer", "alpha", "sbx login done")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 1), st.get("history"))
        self.assertEqual(len(self.runs()), 1, "the work was there: only its checks were missing")
        self.assertEqual([e["acceptance"]["code"] for e in st["evidence"]], [0])

    def test_after_the_answer_the_approved_tests_judge_the_work(self):
        lab = self.lab("wrong,repair", execs="fail")
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["checks_pending"]), ("parked", True))
        (Path(st["worktree"]) / "tests/acceptance/alpha/alpha_test.py").write_text("print('AC-1 ok')\n")
        lab.env["FAKE_EXEC_MODES"] = "ok"
        lab.stip("answer", "alpha", "sbx login done")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 2), st["history"])
        self.assertIn("attempt 1: red", [h["event"] for h in st["history"]], "wrong code was proven by changed tests")

    def test_after_the_answer_a_red_check_starts_the_next_attempt_with_its_output(self):
        lab = self.lab("wrong,repair", execs="fail,ok")
        lab.spec("alpha", max_attempts=4)
        lab.stip("run", check=False)
        self.assertEqual(lab.state("alpha")["status"], "parked")
        lab.stip("answer", "alpha", "sbx login done")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 2), st.get("history"))
        self.assertEqual([e["acceptance"]["code"] for e in st["evidence"]], [1, 0])
        prompt = (self.step(lab, "build-2") / "prompt.md").read_text()
        self.assertIn("This is attempt 2 of 4.", prompt)
        self.assertIn("AssertionError", prompt)
        self.assertIn("- sbx login done", prompt, "the tech lead's words reach the builder with the red checks")

    def test_an_install_the_builder_broke_goes_to_a_builder_after_the_answer(self):
        # burner exits 4 while the builder's change does not install: no answer can repair that, only a builder
        lab = self.lab("wrong,repair", execs="lockfile")
        lab.spec("alpha", max_attempts=4)
        lab.stip("run", check=False)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], len(self.runs())), ("parked", 1, 1), st.get("history"))
        self.assertIn("not in sync", st["question"])
        lab.stip("answer", "alpha", "regenerate the lock file")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 2), st.get("history"))
        prompt = (self.step(lab, "build-2") / "prompt.md").read_text()
        self.assertIn("This is attempt 2 of 4.", prompt)
        self.assertIn("npm ci: package.json and package-lock.json are not in sync", prompt)
        self.assertIn("- regenerate the lock file", prompt)
        self.assertEqual([e["acceptance"]["code"] for e in st["evidence"]], [0], "no evidence for what never ran")

    def test_each_answer_buys_one_attempt_while_the_checks_cannot_run(self):
        lab = self.lab("wrong,nopatch", execs="install")
        lab.spec("alpha", max_attempts=2)
        lab.stip("run", check=False)
        self.assertEqual((lab.state("alpha")["status"], len(self.runs())), ("parked", 1))
        lab.stip("answer", "alpha", "try again")
        lab.stip("run", check=False)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], len(self.runs())), ("parked", 2, 2), st.get("history"))
        self.assertTrue(st["question"].startswith(f"{NO_CHECKS} (burner exec exit 4): "), st["question"])
        # no attempt is left: it parks and says so, never a PR whose checks did not run
        lab.stip("answer", "alpha", "and again")
        lab.stip("run", check=False)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], len(self.runs())), ("parked", 2, 2), st.get("history"))
        self.assertTrue(st["question"].startswith(NO_CHECKS), st["question"])
        self.assertIn("budget", st["question"])

    def test_a_sandbox_that_is_still_not_ready_spends_no_attempt(self):
        # exit 3 is burner's "not ready": the machine, never the code
        lab = self.lab(execs="fail,fail,ok")
        lab.spec("alpha", max_attempts=4)
        lab.stip("run", check=False)
        lab.stip("answer", "alpha", "sbx login done")
        lab.stip("run", check=False)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], len(self.runs())), ("parked", 1, 1), st.get("history"))
        self.assertIn("sbx: not logged in", st["question"])
        lab.stip("answer", "alpha", "logged in for real")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["proven"], st["attempts"]), (True, 1), st.get("history"))

    def test_a_spec_approved_again_starts_from_a_builder_not_from_old_checks(self):
        lab = self.lab(execs="fail,ok")
        lab.spec("alpha")
        lab.stip("run", check=False)
        self.assertTrue(lab.state("alpha").get("checks_pending"))
        lab.stip("reject", "alpha", "start over")
        lab.stip("approve", "alpha")
        self.assertFalse(lab.state("alpha").get("checks_pending"))

    def test_a_review_fix_the_sandbox_cannot_check_is_undone_and_the_spec_parks(self):
        lab = self.lab("right,cifix", execs="ok,fail,ok")
        lab.spec("alpha")
        lab.plan(**{"review:alpha": "changes"})
        lab.stip("run", check=False)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"]), ("parked", 1), st.get("history"))
        self.assertTrue(st["question"].startswith(NO_CHECKS), st["question"])
        self.assertFalse(st["review"]["fixed"])
        self.assertIn("could not be checked", st["review"]["undone"])
        self.assertNotIn("# ci ok", lab.git("show", f"{st['branch']}:src/alpha.py"), "an unchecked fix is not kept")
        lab.plan(**{"review:alpha": "ok"})
        lab.stip("answer", "alpha", "sbx login done")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 1), st.get("history"))
        self.assertEqual(len(self.runs()), 2, "the build and its one fix round: no new attempt")

    def test_a_ci_fix_the_sandbox_cannot_check_parks_and_is_not_pushed(self):
        lab = self.lab("right,cifix", execs="ok,fail", ci_poll_s=0.1, ci_wait_s=20)
        gh_dir = self.with_ci(lab)
        lab.spec("alpha", max_attempts=5)
        lab.stip("run", check=False)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"]), ("parked", 2), st.get("history"))
        self.assertTrue(st["question"].startswith(NO_CHECKS), st["question"])
        self.assertTrue(st["ci"]["parked"])
        self.assertFalse(st.get("checks_pending"), "the answer resumes the CI fix, which starts again from the PR's commit")
        self.assertEqual(len(self.runs()), 2)
        on_origin = subprocess.run(["git", "--git-dir", str(gh_dir / "origin.git"), "show", "bot/alpha:src/alpha.py"],
                                   capture_output=True, text=True).stdout
        self.assertIn("return 42", on_origin)
        self.assertNotIn("# ci ok", on_origin)
        # the next fix knows what became of the last one
        lab.env["FAKE_EXEC_MODES"] = "ok"
        lab.stip("answer", "alpha", "sbx login done")
        lab.stip("run")
        prompt = (self.step(lab, "ci-fix-3") / "prompt.md").read_text()
        self.assertIn("- sbx login done", prompt)
        self.assertIn("sbx: not logged in", prompt)
        self.assertNotIn("unchecked", lab.state("alpha")["ci"])

    def test_a_held_ci_fix_the_sandbox_cannot_check_waits_for_the_answer(self):
        lab = self.lab("right,cifix", ci_poll_s=0.1, ci_wait_s=20, daily_budget_usd=0.3)
        gh_dir = self.with_ci(lab)
        lab.spec("alpha", max_attempts=2)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], "paused_fix" in st["ci"]), ("pr", 2, True), st["history"])
        config = lab.root / ".stip/config.json"
        config.write_text(json.dumps({**json.loads(config.read_text()), "daily_budget_usd": 100}))
        lab.env["FAKE_EXEC_MODES"] = "fail"  # signed out overnight: the fix was green, and nothing says otherwise
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], "paused_fix" in st["ci"], "unchecked" in st["ci"]), ("parked", True, False))
        self.assertIn(stip.SANDBOX_NO_CHECKS, st["question"])
        lab.env["FAKE_EXEC_MODES"] = "ok"
        lab.stip("answer", "alpha", "sbx login done")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], st["ci"]["state"], st["ci"]["fixes"]), ("pr", 2, "pass", 1), st["history"])
        self.assertEqual(len(self.runs()), 2, "a second builder was paid for the same fix")
        self.assertIn("# ci ok", lab.git("--git-dir", str(gh_dir / "origin.git"), "show", "bot/alpha:src/alpha.py"))
        self.assertEqual(lab.git("for-each-ref", "refs/stip/held"), "")

    def test_a_sandboxed_ci_fix_is_not_asked_for_a_commit(self):
        lab = self.lab("right,cifix", ci_poll_s=0.1, ci_wait_s=20)
        self.with_ci(lab)
        lab.spec("alpha")
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["ci"]["state"], "pass")
        prompt = (self.step(lab, "ci-fix-2") / "prompt.md").read_text()
        self.assertNotIn("Commit your fix", prompt)
        self.assertIn("The engine commits your fix, tests it, has it reviewed, and pushes it to the PR itself.", prompt)

    def test_check_runs_in_the_sandbox_and_says_when_it_cannot(self):
        lab = self.lab(execs="ok,ok,fail")
        lab.spec("alpha")
        lab.stip("run")
        p = lab.stip("check", "alpha")
        self.assertIn("alpha: green on ", p.stdout)
        self.assertIn("sandbox", p.stdout)
        self.assertEqual(len(self.execs()), 2)
        p = lab.stip("check", "alpha", check=False)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertTrue(p.stderr.startswith(NO_CHECKS), p.stderr)
        self.assertIn("sbx: not logged in", p.stderr)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True), "a check that cannot run decides nothing")
        self.assertFalse(st.get("checks_pending"))

    def test_check_shows_a_red_run_of_the_sandbox(self):
        lab = self.lab("wrong")
        lab.spec("alpha", max_attempts=1)
        lab.stip("run")
        p = lab.stip("check", "alpha", check=False)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("AssertionError", p.stdout)
        self.assertIn("in the sandbox", p.stdout)

    def test_check_without_burner_never_falls_back_to_the_host(self):
        lab = self.lab(check="touch ran-here.txt")
        lab.spec("alpha")
        lab.stip("run")
        lab.env["PATH"] = self.path_without_burner(lab)
        p = lab.stip("check", "alpha", check=False)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertTrue(p.stderr.startswith(NO_CHECKS), p.stderr)
        self.assertIn("builder_sandbox is set but burner is not found", p.stderr)
        self.assertFalse((lab.root / ".stip/worktrees/alpha/ran-here.txt").exists())

    def test_on_the_host_nothing_changes_but_the_mark(self):
        lab = self.lab(builder_sandbox="", check="echo check-ok")
        lab.spec("alpha", max_attempts=1)
        lab.plan(alpha=["wrong"])
        lab.stip("run")
        st = lab.state("alpha")
        ev = st["evidence"][-1]
        self.assertEqual((ev["acceptance"]["where"], ev["check"]["where"]), ("host", "host"))
        self.assertEqual(sorted(ev["check"]), ["cmd", "code", "tail", "where"])
        self.assertEqual(self.execs(), [])
        notes = (lab.root / ".stip/state/alpha/notes.md").read_text()
        self.assertNotIn("sandbox", notes)
        p = lab.stip("check", "alpha", check=False)
        self.assertEqual(p.returncode, 2)
        self.assertIn("(exit 1)", p.stdout)
        self.assertNotIn("sandbox", p.stdout)


READS_ONLY = ["--setting-sources=", "--tools=Read,Grep,Glob"]


class ReviewerOnTheHostTest(SandboxLab):
    """With `builder_sandbox` the reviewer still runs here, in a worktree a builder wrote: it loads no
    settings from it (a hook there is a command) and has no tool that runs one."""

    def reviewer_command(self, lab: Lab, *command: str, name: str = "claude") -> list[str]:
        """The command line of the review step, with a fake reviewer called `name`."""
        fake = self.bin_dir / name
        fake.write_text("#!/bin/sh\ncat >/dev/null\necho '{\"verdict\": \"ok\", \"findings\": []}'\n")
        fake.chmod(0o755)
        path = lab.root / ".stip/config.json"
        cfg = json.loads(path.read_text())
        cfg["agents"]["reviewer"] = [name, *command]
        path.write_text(json.dumps(cfg))
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        return shlex.split((self.step(lab, "review") / "command.txt").read_text())

    def test_the_default_reviewer_loads_no_repository_settings_and_only_reads(self):
        cmd = self.reviewer_command(self.lab(), *stip.DEFAULT_CONFIG["agents"]["reviewer"][1:])
        self.assertEqual([c for c in cmd if c.startswith("--tools")], READS_ONLY[1:])
        self.assertNotIn("project,local", cmd)
        self.assertEqual([c for c in cmd if c.startswith("--setting-sources")], READS_ONLY[:1])
        self.assertIn("--strict-mcp-config", cmd)
        self.assertEqual(cmd[cmd.index("--model") + 1], "sonnet")
        self.assertIn("Bash(*stip.py approve*)", json.loads(cmd[cmd.index("--settings") + 1])["permissions"]["deny"])

    def test_tools_and_sources_of_its_own_do_not_come_back(self):
        # claude adds up repeated --tools, so what the config gives must go
        cmd = self.reviewer_command(self.lab(), "-p", "--tools", "Bash", "Read", "--setting-sources=project",
                                    "--allowedTools", "Bash(git *)", "--model", "opus")
        self.assertEqual([c for c in cmd if c.startswith(("--tools", "--setting-sources"))], READS_ONLY)
        self.assertNotIn("Bash", cmd)
        self.assertEqual(cmd[cmd.index("--model") + 1], "opus")

    def test_its_settings_file_is_the_tech_leads_not_the_builders(self):
        lab = self.lab()
        (lab.root / "reviewer.json").write_text(json.dumps({"model": "from-the-checkout"}))  # not in the worktree
        cmd = self.reviewer_command(lab, "-p", "--settings", "reviewer.json")
        self.assertEqual(json.loads(cmd[cmd.index("--settings") + 1])["model"], "from-the-checkout")

    def test_without_the_sandbox_the_command_is_untouched(self):
        cmd = self.reviewer_command(self.lab(builder_sandbox=""), "-p", "--setting-sources", "project,local")
        self.assertIn("project,local", cmd)
        self.assertFalse([c for c in cmd if c in READS_ONLY])

    def test_another_cli_keeps_its_own_flags(self):
        cmd = self.reviewer_command(self.lab(), "--flag", name="my-reviewer")
        self.assertEqual(cmd[1:], ["--flag", "<", "prompt.md"])


if __name__ == "__main__":
    unittest.main()
