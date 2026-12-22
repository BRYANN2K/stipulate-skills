"""The tech lead's commands typed while a run works on the same spec: what they wrote stays."""
import contextlib
import io
import json
import shlex
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import FAKE, Lab, stip  # noqa: E402
from test_stip3_rebuild import FAKE_GH, HELD_BUILDER  # noqa: E402

SCENARIO = "Open / and read hi."

# A `burner preview` that takes its time: it writes burner.at, then waits for burner.go.
FAKE_BURNER = """#!/usr/bin/env python3
import json, os, time
from pathlib import Path
beside, deadline = Path(os.environ["FAKE_PLAN"]).parent, time.time() + 90
(beside / "burner.at").write_text("")
while not (beside / "burner.go").exists() and time.time() < deadline:
    time.sleep(0.05)
print(json.dumps({"url": "http://localhost:1", "sandbox": "sb", "stop": ["burner", "stop"]}))
"""


class TakenOverTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.gh_log = self.tmp / "gh.jsonl"
        self.run_process: subprocess.Popen | None = None

    def tearDown(self) -> None:
        if self.run_process and self.run_process.poll() is None:
            self.run_process.kill()
            self.run_process.communicate()
        self._tmp.cleanup()

    def lab(self, **cfg) -> Lab:
        held = self.tmp / "held.py"
        held.write_text(HELD_BUILDER)
        lab = Lab(self.tmp, ci_poll_s=0.1, ci_wait_s=60, agents={
            "builder": [sys.executable, str(held), str(FAKE)], "reviewer": [sys.executable, str(FAKE), "reviewer"]}, **cfg)
        bin_dir, origin = self.tmp / "bin", self.tmp / "origin.git"
        bin_dir.mkdir()
        (bin_dir / "gh").write_text(FAKE_GH)
        (bin_dir / "gh").chmod(0o755)
        lab.env.update(PATH=f"{bin_dir}:{lab.env['PATH']}", FAKE_GH_LOG=str(self.gh_log))
        subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
        lab.git("remote", "add", "origin", str(origin))
        lab.git("push", "-q", "origin", "dev")
        lab.plan(alpha=["right"] * 4, beta=["right"] * 4)
        self.ci("pending")
        return lab

    def ci(self, bucket: str) -> None:
        Path(f"{self.gh_log}.ci").write_text(bucket)

    def let(self, sid: str) -> None:
        """The builder of the spec goes on; before that, it waits."""
        (self.tmp / f"go.{sid}").write_text("")

    def gh(self, *head: str) -> list[list[str]]:
        calls = [json.loads(x) for x in self.gh_log.read_text().splitlines()] if self.gh_log.exists() else []
        return [c for c in calls if c[:len(head)] == list(head)]

    def start(self, lab: Lab) -> None:
        self.run_process = subprocess.Popen([sys.executable, str(lab.root / ".stip/stip.py"), "run"], cwd=lab.root, env=lab.env,
                                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def end(self) -> str:
        out = self.run_process.communicate(timeout=90)[0]
        self.assertEqual(self.run_process.returncode, 0, out)
        return out

    def wait_for(self, what, message: str) -> None:
        deadline = time.time() + 60
        while not what():
            self.assertLess(time.time(), deadline, message)
            time.sleep(0.05)

    def typed(self, lab: Lab, *args: str) -> str:
        """The shell command of the tech lead, for a hook of the fake gh or of git."""
        return shlex.join([sys.executable, str(lab.root / ".stip/stip.py"), *args])

    def once(self, lab: Lab, hook: str, command: str) -> None:
        """A git hook of the lab that types a command of the tech lead, the first time only."""
        path = lab.root / ".git/hooks" / hook
        path.write_text(f"#!/bin/sh\nrm -f {shlex.quote(str(path))}\ncd {shlex.quote(str(lab.root))}\n"
                        f"unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE\n{{ {command}\n}} >&2\n")
        path.chmod(0o755)

    def sandbox_try(self, lab: Lab) -> subprocess.Popen:
        """`try --run --sandbox` of alpha, which has read its state and waits for burner."""
        p = subprocess.Popen([sys.executable, str(lab.root / ".stip/stip.py"), "try", "alpha", "--run", "--sandbox"],
                             cwd=lab.root, env=lab.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(lambda: (p.kill(), p.communicate()) if p.poll() is None else None)
        self.wait_for((self.tmp / "burner.at").exists, "burner was not called")
        return p

    def with_a_web_try(self, lab: Lab) -> None:
        (self.tmp / "bin/burner").write_text(FAKE_BURNER)
        (self.tmp / "bin/burner").chmod(0o755)
        lab.spec("alpha", approve=False)
        p = lab.root / ".stip/drafts/alpha/spec.json"
        p.write_text(json.dumps({**json.loads(p.read_text()),
                                 "try": {"command": "true", "port": 8000, "scenarios": [SCENARIO]}}))
        lab.stip("approve", "alpha")

    def followed(self, lab: Lab, scenarios: bool = False) -> None:
        """A run follows the CI of alpha's pull request, which is pending."""
        lab.spec("alpha", approve=not scenarios)
        if scenarios:
            p = lab.root / ".stip/drafts/alpha/spec.json"
            p.write_text(json.dumps({**json.loads(p.read_text()), "try": {"command": "true", "scenarios": [SCENARIO]}}))
            lab.stip("approve", "alpha")
        self.let("alpha")
        self.start(lab)
        self.wait_for(lambda: (lab.state("alpha").get("ci") or {}).get("checks"), "the CI was not read")

    def events(self, lab: Lab) -> list[str]:
        return [h["event"] for h in lab.state("alpha")["history"]]

    def test_a_spec_rejected_while_its_ci_is_followed_stays_rejected(self):
        lab = self.lab()
        self.followed(lab)
        lab.stip("reject", "alpha", "wrong unit")
        self.ci("fail")  # red checks of a rejected pull request: no paid fix
        out = self.end()
        self.assertIn("alpha: rejected by the tech lead: this run lets it go", out)
        self.assertEqual((lab.state("alpha")["status"], self.events(lab)[-1]), ("rejected", "rejected"))
        self.assertEqual(lab.state("alpha")["attempts"], 1)

    def test_rejected_and_approved_while_its_ci_is_followed_it_is_built_again_in_the_same_run(self):
        lab = self.lab()
        lab.spec("beta")
        self.followed(lab)
        lab.stip("reject", "alpha", "wrong unit")
        lab.stip("approve", "alpha")
        self.ci("pass")
        self.let("beta")
        out = self.end()
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["ci"]["state"]), ("pr", True, "pass"), out)
        self.assertEqual([b["branch"] for b in st["previous_builds"]], ["rejected/alpha-1"])
        self.assertEqual(len(self.gh("pr", "close")), 1)
        self.assertEqual(out.count("alpha: started"), 2, out)

    def test_a_spec_merged_while_its_ci_is_followed_stays_merged(self):
        lab = self.lab()
        self.followed(lab)
        lab.stip("accept", "alpha")
        out = self.end()
        self.assertIn("alpha: merged by the tech lead: this run lets it go", out)
        self.assertEqual((lab.state("alpha")["status"], self.events(lab)[-1]), ("merged", "merged by the human"))

    def test_a_scenario_ticked_while_the_ci_is_followed_stays_ticked(self):
        lab = self.lab()
        self.followed(lab, scenarios=True)
        lab.stip("try", "alpha", "--run", "--local")
        lab.stip("try", "alpha", "--ok", "1")
        self.ci("pass")
        self.end()
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["ci"]["state"]), ("pr", "pass"))
        self.assertEqual((st["try_checks"]["1"]["state"], st["last_try"]["where"]), ("ok", "local"))
        self.assertEqual(self.events(lab)[-3:], ["tried by the human", "try check 1 ok", "CI pass"])
        lab.stip("accept", "alpha")  # nothing left to tick

    def test_a_spec_rejected_while_it_is_built_stays_rejected_and_opens_no_pull_request(self):
        lab = self.lab()
        lab.spec("alpha")
        self.start(lab)
        self.wait_for((self.tmp / "at.alpha").exists, "no builder started")
        lab.stip("reject", "alpha", "wrong unit")
        self.let("alpha")
        out = self.end()
        self.assertIn("alpha: rejected by the tech lead: this run lets it go", out)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["rejection"]), ("rejected", "wrong unit"))
        self.assertEqual(self.gh("pr", "create"), [])
        self.assertEqual(st["cost_usd"], 0.01)  # the step under way was paid
        self.assertEqual(self.events(lab)[-2:], ["rejected", "attempt 1: ended after the spec was rejected"])

    def test_a_spec_rejected_during_its_last_check_is_not_pushed(self):
        lab = self.lab()
        count, check = self.tmp / "checks", self.tmp / "check.py"
        check.write_text(f"""import subprocess
from pathlib import Path
count = Path({str(count)!r})
n = int(count.read_text()) + 1 if count.exists() else 1
count.write_text(str(n))
if n == 3:  # after the attempt, after the review's fix, and on the final commit
    subprocess.run({self.typed(lab, "reject", "alpha", "wrong unit")!r}, shell=True, check=True)
""")
        config = lab.root / ".stip/config.json"
        config.write_text(json.dumps({**json.loads(config.read_text()), "check": f"{sys.executable} {check}"}))
        lab.plan(alpha=["right", "right"], **{"review:alpha": "changes"})
        lab.spec("alpha")
        self.let("alpha")
        out = lab.stip("run").stdout
        self.assertEqual((count.read_text(), lab.state("alpha")["status"]), ("3", "rejected"), out)
        self.assertEqual(self.gh("pr", "create"), [])
        self.assertEqual(lab.git("ls-remote", "origin", "refs/heads/bot/alpha"), "")

    def test_a_pull_request_opened_while_its_spec_is_rejected_is_known_and_closed(self):
        lab = self.lab()
        self.ci("pass")
        lab.env["FAKE_ON_CREATE"] = self.typed(lab, "reject", "alpha", "wrong unit 4471")
        lab.spec("alpha")
        self.let("alpha")
        self.assertIn("alpha: rejected by the tech lead: this run lets it go", lab.stip("run").stdout)
        first, st = "https://github.com/o/lab/pull/1", lab.state("alpha")
        self.assertEqual((st["status"], st["pr"]), ("rejected", first))
        lab.stip("approve", "alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], [b["pr"] for b in st["previous_builds"]]), ("pr", [first]))
        closed = self.gh("pr", "close")
        self.assertEqual([c[2] for c in closed], [first])
        self.assertIn("wrong unit 4471", closed[0][closed[0].index("--comment") + 1])

    def test_a_spec_rejected_while_its_old_build_is_set_aside_is_not_built(self):
        lab = self.lab()
        self.ci("pass")
        lab.spec("alpha")
        self.let("alpha")
        lab.stip("run")
        lab.stip("reject", "alpha", "wrong unit")
        lab.stip("approve", "alpha")
        paid = len(lab.calls())
        lab.env["FAKE_ON_CLOSE"] = self.typed(lab, "reject", "alpha", "not now")
        self.assertIn("alpha: rejected by the tech lead: this run lets it go", lab.stip("run").stdout)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["rejection"], len(lab.calls())), ("rejected", "not now", paid))
        del lab.env["FAKE_ON_CLOSE"]
        lab.stip("approve", "alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True), st["history"])
        self.assertEqual([(b["branch"], b["rejection"]) for b in st["previous_builds"]], [("rejected/alpha-1", "wrong unit")])

    def test_a_spec_rejected_while_its_worktree_is_made_leaves_no_branch(self):
        lab = self.lab()
        self.ci("pass")
        lab.spec("alpha")
        self.let("alpha")
        self.once(lab, "post-checkout", self.typed(lab, "reject", "alpha", "not now"))
        self.assertIn("alpha: rejected by the tech lead: this run lets it go", lab.stip("run").stdout)
        self.assertEqual((lab.state("alpha")["status"], lab.calls()), ("rejected", []))
        self.assertEqual(lab.git("branch", "--list", "bot/*"), "")
        lab.stip("approve", "alpha")
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["status"], "pr")

    def test_a_spec_rejected_while_the_one_before_it_starts_is_not_built(self):
        lab = self.lab()
        self.ci("pass")
        for sid in ("alpha", "beta"):
            lab.spec(sid)
            self.let(sid)
        self.once(lab, "post-checkout", self.typed(lab, "reject", "beta", "not now"))  # alpha's worktree is being made
        self.assertIn("beta: rejected by the tech lead: this run lets it go", lab.stip("run").stdout)
        st = lab.state("beta")
        self.assertEqual((st["status"], st["rejection"], st["cost_usd"], st.get("pr")), ("rejected", "not now", 0.0, None))
        self.assertEqual((lab.state("alpha")["status"], lab.git("branch", "--list", "bot/beta")), ("pr", ""))

    def test_a_spec_refused_then_approved_again_starts_in_the_same_run(self):
        lab = self.lab()
        for sid in ("alpha", "beta"):
            lab.spec(sid)
            self.let(sid)
        contract = lab.root / ".stip/drafts/beta/contract.md"
        contract.write_text(contract.read_text() + "- Decide alone: names.\n")
        self.start(lab)
        self.wait_for(lambda: (lab.state("alpha").get("ci") or {}).get("checks"), "the CI was not read")
        self.assertEqual(lab.state("beta")["status"], "changed")
        lab.stip("approve", "beta")  # the run still follows the CI of alpha
        self.wait_for(lambda: lab.state("beta")["status"] == "pr", "beta was not built by the run that refused it")
        self.ci("pass")
        self.assertEqual(self.end().count("beta: the draft changed since approval"), 1)

    def test_a_refusal_that_lasts_is_told_once(self):
        lab = self.lab()
        self.ci("pass")
        lab.git("branch", "bot/beta")  # made by hand: beta is refused each time it is tried
        for sid in ("beta", "alpha"):
            lab.spec(sid)
            self.let(sid)
        out = lab.stip("run").stdout
        self.assertEqual((lab.state("alpha")["status"], lab.state("beta")["status"]), ("pr", "approved"))
        self.assertEqual(out.count("beta: branch bot/beta already exists"), 1, out)

    def test_a_spec_whose_dependency_is_rejected_before_it_starts_is_not_built(self):
        lab = self.lab()
        self.ci("pass")
        lab.spec("alpha")
        for sid in ("alpha", "beta", "gamma"):
            self.let(sid)
        lab.stip("run")
        lab.spec("gamma")
        lab.spec("beta", depends_on=["alpha"])
        lab.plan(gamma=["right"])
        self.once(lab, "post-checkout", self.typed(lab, "reject", "alpha", "wrong unit"))  # gamma's worktree is being made
        self.assertIn("beta: not started, it waits for alpha (rejected)", lab.stip("run").stdout)
        beta = lab.state("beta")
        self.assertEqual((beta["status"], beta["cost_usd"], lab.git("branch", "--list", "bot/beta")), ("approved", 0.0, ""))
        self.assertEqual(lab.state("gamma")["status"], "pr")

    def test_a_dependency_rejected_while_the_worktree_is_made_leaves_no_branch(self):
        lab = self.lab()
        self.ci("pass")
        lab.spec("alpha")
        for sid in ("alpha", "beta"):
            self.let(sid)
        lab.stip("run")
        lab.spec("beta", depends_on=["alpha"])
        self.once(lab, "post-checkout", self.typed(lab, "reject", "alpha", "wrong unit"))
        self.assertIn("beta: not started, it waits for alpha (rejected)", lab.stip("run").stdout)
        self.assertEqual((lab.state("beta")["status"], lab.git("branch", "--list", "bot/beta")), ("approved", ""))
        self.assertFalse((lab.root / ".stip/worktrees/beta").exists())
        lab.stip("approve", "alpha")
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["status"], lab.state("beta")["status"]), ("pr", "pr"))

    def test_a_spec_approved_again_while_it_starts_is_built_from_the_new_contract(self):
        lab = self.lab()
        self.ci("pass")
        lab.spec("alpha")
        self.let("alpha")
        contract = lab.root / ".stip/drafts/alpha/contract.md"
        self.once(lab, "post-commit", f"echo '- Decide alone: names.' >> {shlex.quote(str(contract))}\n"
                  + self.typed(lab, "approve", "alpha"))  # the old contract was just committed in the worktree
        self.assertIn("alpha: approved by the tech lead: this run lets it go", lab.stip("run").stdout)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 1), st["history"])
        self.assertIn("Decide alone: names.", lab.git("show", "bot/alpha:.stip/specs/alpha/contract.md"))

    def test_an_approval_that_takes_its_time_is_not_lost(self):
        lab = self.lab()
        self.ci("pass")
        lab.spec("alpha")
        self.let("alpha")
        test = lab.root / ".stip/drafts/alpha/tests/alpha_test.py"  # the draft is edited, and its tests are slow
        test.write_text(f"import pathlib, time\npathlib.Path({str(self.tmp / 'approve.at')!r}).write_text('')\n"
                        f"deadline = time.time() + 60\nwhile not pathlib.Path({str(self.tmp / 'approve.go')!r}).exists() "
                        f"and time.time() < deadline:\n    time.sleep(0.05)\n" + test.read_text())
        approving = subprocess.Popen([sys.executable, str(lab.root / ".stip/stip.py"), "approve", "alpha"], cwd=lab.root,
                                     env=lab.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(lambda: (approving.kill(), approving.communicate()) if approving.poll() is None else None)
        self.wait_for((self.tmp / "approve.at").exists, "the draft tests did not start")
        self.assertIn("the draft changed since approval", lab.stip("run").stdout)
        self.assertEqual(lab.state("alpha")["status"], "changed")
        (self.tmp / "approve.go").write_text("")
        self.assertIn("Contract alpha approved.", approving.communicate(timeout=60)[0])
        self.assertEqual((lab.state("alpha")["status"], self.events(lab)[-1]), ("approved", "approved"))
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["status"], "pr")

    def test_a_review_that_ends_after_a_rejection_was_paid_for(self):
        lab = self.lab()
        reviewer = self.tmp / "reviewer.py"
        reviewer.write_text(f"import os, subprocess, sys\n"
                            f"done = subprocess.run([sys.executable, {str(FAKE)!r}, 'reviewer']).returncode\n"
                            f"env = {{k: v for k, v in os.environ.items() if k != 'STIP_AGENT'}}\n"
                            f"subprocess.run({self.typed(lab, 'reject', 'alpha', 'no')!r}, shell=True, check=True, stdout=2, "
                            f"env=env, cwd={str(lab.root)!r})\nsys.exit(done)\n")
        config = lab.root / ".stip/config.json"
        cfg = json.loads(config.read_text())
        cfg["agents"]["reviewer"] = [sys.executable, str(reviewer)]
        config.write_text(json.dumps(cfg))
        lab.spec("alpha")
        self.let("alpha")
        self.assertIn("alpha: rejected by the tech lead: this run lets it go", lab.stip("run").stdout)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["cost_usd"], len(lab.calls())), ("rejected", 0.02, 2))  # the build and the review
        self.assertEqual(self.events(lab)[-1], "review: ended after the spec was rejected")

    def test_a_sandbox_try_started_during_the_build_keeps_the_pull_request(self):
        lab = self.lab()
        self.with_a_web_try(lab)
        self.start(lab)
        self.wait_for((self.tmp / "at.alpha").exists, "no builder started")
        tried = self.sandbox_try(lab)
        self.let("alpha")
        self.wait_for(lambda: (lab.state("alpha").get("ci") or {}).get("checks"), "the CI was not read")
        (self.tmp / "burner.go").write_text("")
        self.assertEqual(tried.wait(timeout=30), 0)
        self.ci("pass")
        out = self.end()
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["pr"], st["ci"]["state"]), ("pr", "https://github.com/o/lab/pull/1", "pass"), out)
        self.assertEqual(st["last_try"]["where"], "sandbox")

    def test_a_sandbox_try_started_before_a_ci_fix_does_not_stop_it(self):
        lab = self.lab()
        lab.plan(alpha=["right", "cifix"])
        self.with_a_web_try(lab)
        self.let("alpha")
        self.start(lab)
        self.wait_for(lambda: (lab.state("alpha").get("ci") or {}).get("checks"), "the CI was not read")
        for name in ("go.alpha", "at.alpha"):
            (self.tmp / name).unlink()
        tried = self.sandbox_try(lab)
        self.ci("fail")
        self.wait_for((self.tmp / "at.alpha").exists, "no CI fix started")
        (self.tmp / "burner.go").write_text("")
        self.assertEqual(tried.wait(timeout=30), 0)
        self.assertEqual((lab.state("alpha")["status"], lab.state("alpha")["attempts"]), ("building", 2))
        self.ci("pass")
        self.let("alpha")
        out = self.end()
        st = lab.state("alpha")
        self.assertNotIn("this run lets it go", out)
        self.assertEqual((st["status"], st["ci"]["fixes"], st["last_try"]["where"]), ("pr", 1, "sandbox"), out)
        self.assertEqual(lab.git("ls-remote", "origin", "refs/heads/bot/alpha").split()[0], lab.git("rev-parse", "bot/alpha"))


class CatchUpTest(unittest.TestCase):
    """The state in a worker's memory against the one on disk."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.lab = Lab(Path(self._tmp.name))
        self.s = stip.Stip(self.lab.root)
        self.st = {"id": "alpha", "status": "pr", "cost_usd": 1.0, "qa": [], "history": [{"at": "1", "event": "draft pr"}]}
        self.s.save("alpha", self.st, "CI pending")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def beside(self, **changes) -> None:
        """What a command of the tech lead, another process, writes meanwhile."""
        disk = self.lab.state("alpha")
        disk["history"].append({"at": "2", "event": "theirs"})
        (self.lab.root / ".stip/state/alpha.json").write_text(json.dumps({**disk, **changes}))

    def test_what_both_wrote_is_kept(self):
        with self.s.hold("alpha", "pr"):
            st = self.s.load("alpha")
            st["cost_usd"] += 0.5  # an agent step
            st["attempts"] = 2
            self.beside(cost_usd=1.25, qa=[{"recipe": "qa/scenarios"}], answers=[{"text": "yes"}])
            self.s.save("alpha", st, "ours")
            self.s.save("alpha", st, "ours again")
        disk = self.lab.state("alpha")
        self.assertEqual((disk["cost_usd"], disk["attempts"]), (1.75, 2))
        self.assertEqual((disk["qa"], disk["answers"]), ([{"recipe": "qa/scenarios"}], [{"text": "yes"}]))
        self.assertEqual([h["event"] for h in disk["history"]], ["draft pr", "CI pending", "theirs", "ours", "ours again"])

    def test_what_a_command_removed_stays_removed(self):
        with self.s.hold("alpha", "pr"):
            st = self.s.load("alpha")
            disk = {k: v for k, v in self.lab.state("alpha").items() if k != "qa"}
            (self.lab.root / ".stip/state/alpha.json").write_text(json.dumps(disk))
            self.s.save("alpha", st, "ours")
        self.assertNotIn("qa", self.lab.state("alpha"))

    def test_another_status_is_never_written_over(self):
        for write in (lambda st: self.s.save("alpha", st, "ours"), lambda st: self.s.write("alpha", st)):
            with self.s.hold("alpha", "pr"):
                st = self.s.load("alpha")
                self.beside(status="rejected")
                with self.assertRaises(stip.TakenOver):
                    write(st)
            self.assertEqual(self.lab.state("alpha")["status"], "rejected")
            self.beside(status="pr")
        with self.assertRaises(stip.TakenOver):  # changed before the worker started
            with self.s.hold("alpha", "building"):
                self.fail("held")

    def test_a_command_decides_and_keeps_what_the_run_wrote(self):
        with self.s.hold("alpha", "pr"):
            self.s.save("beta", {"id": "beta", "status": "approved"}, "approved")  # another spec is not held
        st = self.s.load("alpha")
        self.beside(status="building", attempts=2, cost_usd=1.5)
        st["status"] = "merged"
        self.s.save("alpha", st, "a command")
        disk = self.lab.state("alpha")
        self.assertEqual((disk["status"], disk["attempts"], disk["cost_usd"]), ("merged", 2, 1.5))
        self.assertEqual([h["event"] for h in disk["history"]][-2:], ["theirs", "a command"])

    def test_an_entry_written_after_a_bare_catch_up_is_kept(self):
        with self.s.hold("alpha", "pr"):
            st = self.s.load("alpha")
            self.beside(answers=[{"text": "yes"}])
            self.s.catch_up("alpha", st)
            self.s.save("alpha", st, "ours")
        self.assertEqual([h["event"] for h in self.lab.state("alpha")["history"]][-2:], ["theirs", "ours"])

    def test_a_state_read_again_does_not_double_the_history(self):
        with self.s.hold("alpha", "pr"):
            self.s.save("alpha", self.s.load("alpha"), "ours")
            self.beside()
            self.s.save("alpha", self.s.load("alpha"), "error")
        self.assertEqual([h["event"] for h in self.lab.state("alpha")["history"]][-3:], ["ours", "theirs", "error"])

    def test_the_last_write_of_a_worker_that_lets_go_keeps_the_decision(self):
        with self.s.hold("alpha", "pr"):
            self.beside(status="rejected", rejection="wrong unit")
            self.s.leave("alpha", "paid", lambda late: late.update(cost_usd=late["cost_usd"] + 0.5))
        disk = self.lab.state("alpha")
        self.assertEqual((disk["status"], disk["rejection"], disk["cost_usd"]), ("rejected", "wrong unit", 1.5))
        self.assertEqual([h["event"] for h in disk["history"]][-2:], ["theirs", "paid"])

    def test_a_last_write_that_fails_does_not_hide_the_decision(self):
        def disk_full(path, data):
            raise OSError("disk full")

        real = stip.write_json
        self.addCleanup(setattr, stip, "write_json", real)
        with self.assertRaises(stip.TakenOver), contextlib.redirect_stdout(io.StringIO()) as out:
            with self.s.hold("alpha", "pr"):
                st = self.s.load("alpha")
                self.beside(status="rejected")
                stip.write_json = disk_full
                stip.save_paid(self.s, "alpha", st, "a step", "a step", lambda late: None)
        self.assertIn("alpha: not written in its state: a step: ended after the spec was rejected: disk full", out.getvalue())
        self.assertEqual(self.lab.state("alpha")["status"], "rejected")

    def test_an_approval_ends_the_hold_even_with_the_same_status(self):
        self.beside(status="approved", hash="one", approved_at="1")
        for again in ({"hash": "two"}, {"approved_at": "2"}):
            with self.assertRaises(stip.TakenOver), self.s.hold("alpha", "approved"):
                st = self.s.load("alpha")
                self.beside(**again)
                self.s.save("alpha", st, "started")
        read = self.s.load("alpha")
        self.beside(approved_at="3")
        with self.assertRaises(stip.TakenOver), self.s.hold("alpha", "approved", read):
            self.fail("held on a state read before the approval")

    def test_the_results_of_two_qa_at_the_same_time_are_not_added_up(self):
        with self.s.hold("alpha", "pr"):
            st = self.s.load("alpha")
            st["qa"].append({"recipe": "qa/scenarios", "state": "passed"})
            self.beside(qa=[{"recipe": "qa/scenarios", "state": "failed"}])
            self.s.save("alpha", st, "qa qa/scenarios: passed")
        self.assertEqual(self.lab.state("alpha")["qa"], [{"recipe": "qa/scenarios", "state": "passed"}])

    def test_the_tokens_of_two_steps_at_the_same_time_are_added_up(self):
        st = self.s.load("alpha")
        self.beside(cost_usd=1.5, tokens={"in": 100, "out": 10, "cache": 0})
        stip.charge(st, {"cost": 0.25, "tokens": {"in": 50, "out": 5, "cache": 1}})
        self.s.save("alpha", st, "ours")
        disk = self.lab.state("alpha")
        self.assertEqual((disk["cost_usd"], disk["tokens"]), (1.75, {"in": 150, "out": 15, "cache": 1}))

    def test_a_changed_citation_is_not_written_over_a_decision(self):
        self.beside(status="approved", hash="one", approved_at="1")
        for decided in ({"status": "rejected", "rejection": "no"}, {"status": "approved", "approved_at": "2"}):
            def stale(st, decided=decided):
                self.beside(**decided)
                return ["docs/x.md"]

            self.s.stale_inputs = stale
            with contextlib.redirect_stdout(io.StringIO()):
                stip.hold_changed_inputs(self.s)
            self.assertEqual({k: self.lab.state("alpha")[k] for k in decided}, decided)
            self.beside(status="approved")

    def test_writes_at_the_same_time_are_all_kept(self):
        def answers(who: int) -> None:
            s = stip.Stip(self.lab.root)
            for n in range(20):
                st = s.load("alpha")
                st.setdefault("answers", []).append({"text": f"{who}.{n}"})
                st.setdefault("try_checks", {})[f"{who}.{n}"] = {"state": "ok"}
                s.save("alpha", st, f"answered {who}.{n}")

        with ThreadPoolExecutor(max_workers=6) as pool:
            for done in [pool.submit(answers, who) for who in range(6)]:
                done.result()
        disk, every = self.lab.state("alpha"), {f"{who}.{n}" for who in range(6) for n in range(20)}
        self.assertEqual((len(disk["answers"]), {a["text"] for a in disk["answers"]}), (120, every))
        self.assertEqual(set(disk["try_checks"]), every)
        self.assertEqual(len([h for h in disk["history"] if h["event"].startswith("answered")]), 120)
        self.assertEqual(sorted(p.name for p in (self.lab.root / ".stip/state").glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
