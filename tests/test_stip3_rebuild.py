"""Unit tests for the rejected build that is set aside: the paths the acceptance tests do not take."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import FAKE, Lab, stip  # noqa: E402

# Logs its calls. FAKE_CLOSE_FAILS makes `pr close` fail, as an outage in the middle would; FAKE_ON_CLOSE is
# a shell command it runs first, as somebody else at that moment, and FAKE_ON_CREATE the same for the first
# `pr create`. FAKE_STACKED is the URL of a PR on the branch.
# The CI is what the file <log>.ci says, green without it: a test changes it while a run reads it.
FAKE_GH = r"""#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path
a = sys.argv[1:]
log = Path(os.environ["FAKE_GH_LOG"])
seen = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
closed = Path(str(log) + ".closed")
is_closed = lambda url: closed.exists() and url in closed.read_text().split()
with log.open("a") as f:
    f.write(json.dumps(a) + "\n")
if a[:2] == ["repo", "view"]:
    print(json.dumps({"name": "lab"}))
elif a[:2] == ["pr", "create"]:
    if os.environ.get("FAKE_ON_CREATE") and not any(x[:2] == ["pr", "create"] for x in seen):
        subprocess.run(os.environ["FAKE_ON_CREATE"], shell=True, check=True, stdout=2)
    print(f"https://github.com/o/lab/pull/{1 + sum(1 for x in seen if x[:2] == ['pr', 'create'])}")
elif a[:2] == ["pr", "list"]:
    created = [x for x in seen if x[:2] == ["pr", "create"]]
    urls = [f"https://github.com/o/lab/pull/{n}" for n, x in enumerate(created, 1)
            if x[x.index("--base") + 1] == a[a.index("--base") + 1]]
    urls += [os.environ["FAKE_STACKED"]] if os.environ.get("FAKE_STACKED") else []
    print(json.dumps([{"url": u} for u in urls if not is_closed(u)]))
elif a[:2] == ["pr", "view"]:
    print(json.dumps({"state": "CLOSED" if is_closed(a[2]) else "OPEN", "mergedAt": None}))
elif a[:2] == ["pr", "close"]:
    if os.environ.get("FAKE_CLOSE_FAILS"):
        sys.stderr.write("HTTP 502\n")
        sys.exit(1)
    if os.environ.get("FAKE_ON_CLOSE"):
        subprocess.run(os.environ["FAKE_ON_CLOSE"], shell=True, check=True)
    with closed.open("a") as f:
        f.write(a[2] + "\n")
elif a[:2] == ["pr", "checks"]:
    ci = Path(str(log) + ".ci")
    print(json.dumps([{"name": "test", "state": "", "bucket": ci.read_text() if ci.exists() else "pass", "link": "", "workflow": "ci"}]))
"""

# The fake builder, once the file go.<id> exists beside the plan. It writes at.<id> when it starts to wait.
HELD_BUILDER = """
import os, subprocess, sys, time
from pathlib import Path
beside, sid = Path(os.environ["FAKE_PLAN"]).parent, os.environ["STIP_SPEC"]
(beside / f"at.{sid}").write_text("")
deadline = time.time() + 90
while not (beside / f"go.{sid}").exists() and time.time() < deadline:
    time.sleep(0.05)
sys.exit(subprocess.run([sys.executable, sys.argv[1], "builder"]).returncode)
"""

# The engine, stopped as a kill would in the middle of the first folder it deletes.
STOPPED_IN_RMTREE = """
import os, runpy, shutil, sys
def rmtree(path, **kwargs):
    os.unlink(os.path.join(path, "src", "alpha.py"))
    os._exit(9)
shutil.rmtree = rmtree
sys.argv = [sys.argv[1], "run"]
runpy.run_path(sys.argv[0], run_name="__main__")
"""

REASON = "wrong unit 9913"


class RebuildUnitTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.gh_log = self.tmp / "gh.jsonl"
        self.bin = self.tmp / "bin"
        self.bin.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def set_gh(self, works: bool) -> None:
        gh = self.bin / "gh"
        gh.write_text(FAKE_GH if works else "#!/bin/sh\nexit 1\n")
        gh.chmod(0o755)

    def lab(self, github: bool = False, **cfg) -> Lab:
        lab = Lab(self.tmp, ci_poll_s=0.1, ci_wait_s=20, **cfg)
        self.set_gh(github)
        lab.env.update(PATH=f"{self.bin}{os.pathsep}{lab.env['PATH']}", FAKE_GH_LOG=str(self.gh_log))
        if github:
            self.origin = self.tmp / "origin.git"
            subprocess.run(["git", "init", "-q", "--bare", str(self.origin)], check=True)
            lab.git("remote", "add", "origin", str(self.origin))
            lab.git("push", "-q", "origin", "dev")
        lab.plan(alpha=["right"] * 6, beta=["right"] * 6)
        return lab

    def gh(self, *head: str) -> list[list[str]]:
        calls = [json.loads(x) for x in self.gh_log.read_text().splitlines()] if self.gh_log.exists() else []
        return [c for c in calls if c[:len(head)] == list(head)]

    def remote_tip(self) -> str:
        return subprocess.run(["git", "--git-dir", str(self.origin), "rev-parse", "-q", "--verify", "refs/heads/bot/alpha"],
                              capture_output=True, text=True).stdout.strip()

    def built(self, lab: Lab) -> dict:
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True), st.get("history"))
        return st

    def again(self, lab: Lab, reason: str = REASON) -> None:
        lab.stip("reject", "alpha", reason)
        lab.stip("approve", "alpha")

    def refused(self, lab: Lab, *needles: str) -> str:
        """The run says why it does not start alpha, and moves nothing."""
        old = lab.git("rev-parse", "bot/alpha")
        p = lab.stip("run", check=False)
        for needle in ("alpha: not started", *needles):
            self.assertIn(needle, p.stdout + p.stderr)
        self.assertEqual(lab.git("rev-parse", "bot/alpha"), old)
        self.assertEqual(lab.git("branch", "--list", "rejected/*"), "")
        self.assertEqual(lab.state("alpha")["status"], "approved")
        return p.stdout + p.stderr

    def rebuilt(self, lab: Lab, builds: int = 1) -> dict:
        """The run builds alpha again, up to its pull request."""
        p = lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True), p.stdout)
        self.assertEqual([b["branch"] for b in st["previous_builds"]], [f"rejected/alpha-{n + 1}" for n in range(builds)])
        return {**st, "output": p.stdout}

    def set_budget(self, lab: Lab, value) -> None:
        path = lab.root / ".stip/config.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "daily_budget_usd": value}, indent=2))

    def wait_for(self, what, message: str) -> None:
        deadline = time.time() + 60
        while not what():
            self.assertLess(time.time(), deadline, message)
            time.sleep(0.05)

    def push_by_hand(self, lab: Lab, text: str | None = None) -> str:
        """A commit on top of the remote branch, which the local branch does not have; `text` goes in src/alpha.py."""
        clone = self.tmp / "clone"
        subprocess.run(["git", "clone", "-q", "-b", "bot/alpha", str(self.origin), str(clone)], check=True, env=lab.env)
        if text is not None:
            (clone / "src/alpha.py").write_text(text)
        for args in (["commit", "-q", "-a", "--allow-empty", "-m", "by hand"], ["push", "-q", "origin", "bot/alpha"]):
            subprocess.run(["git", "-C", str(clone), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                           check=True, env=lab.env)
        return self.remote_tip()

    def test_the_remote_commits_the_local_branch_lacks_are_kept(self):
        lab = self.lab(github=True)
        first = self.built(lab)
        (Path(first["worktree"]) / "left.txt").write_text("not committed\n")
        by_hand = self.push_by_hand(lab)
        self.again(lab)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True), st.get("history"))
        lab.git("merge-base", "--is-ancestor", by_hand, "rejected/alpha-1")
        self.assertIn("left.txt", lab.git("ls-tree", "-r", "--name-only", "rejected/alpha-1"))
        self.assertEqual(self.remote_tip(), lab.git("rev-parse", "bot/alpha"))

    def test_a_run_stopped_in_the_middle_loses_nothing_and_the_next_one_finishes(self):
        lab = self.lab(github=True)
        first = self.built(lab)
        old, old_remote = lab.git("rev-parse", "bot/alpha"), self.remote_tip()
        self.again(lab)
        lab.env["FAKE_CLOSE_FAILS"] = "1"
        p = lab.stip("run", check=False)
        self.assertIn("gh pr close", p.stdout + p.stderr)
        st = lab.state("alpha")
        self.assertEqual(st["status"], "approved")
        self.assertEqual(st["pr"], first["pr"])
        self.assertNotIn("previous_builds", st)
        self.assertEqual(lab.git("rev-parse", "rejected/alpha-1"), old)  # kept before anything on GitHub
        self.assertEqual(self.remote_tip(), old_remote)  # and the remote is not deleted while the PR is open
        del lab.env["FAKE_CLOSE_FAILS"]
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True), st.get("history"))
        self.assertEqual([b["branch"] for b in st["previous_builds"]], ["rejected/alpha-1"])
        self.assertEqual(lab.git("branch", "--list", "rejected/*").split(), ["rejected/alpha-1"])
        self.assertEqual(lab.git("rev-parse", "rejected/alpha-1"), old)
        self.assertEqual(len([c for c in self.gh("pr", "close") if c[2] == first["pr"]]), 2)  # the failed one, then the real one
        self.assertTrue(st["pr"].endswith("/pull/2"), st["pr"])

    def test_a_build_on_github_is_left_alone_while_gh_is_down(self):
        lab = self.lab(github=True)
        self.built(lab)
        old, old_remote = lab.git("rev-parse", "bot/alpha"), self.remote_tip()
        self.again(lab)
        self.set_gh(False)
        p = lab.stip("run", check=False)
        self.assertIn("gh cannot reach GitHub", p.stdout + p.stderr)
        self.assertEqual((lab.git("rev-parse", "bot/alpha"), self.remote_tip()), (old, old_remote))
        self.assertEqual(lab.git("branch", "--list", "rejected/*"), "")
        self.assertEqual(lab.state("alpha")["status"], "approved")

    def test_a_spec_built_on_the_rejected_branch_stops_it(self):
        lab = self.lab()
        self.built(lab)
        lab.spec("beta", depends_on=["alpha"])
        lab.stip("run")
        self.assertEqual(lab.state("beta")["base"], "bot/alpha")
        old = lab.git("rev-parse", "bot/alpha")
        self.again(lab)
        p = lab.stip("run", check=False)
        self.assertIn("beta is built on it", p.stdout + p.stderr)
        self.assertEqual(lab.git("rev-parse", "bot/alpha"), old)
        self.assertEqual(lab.git("branch", "--list", "rejected/*"), "")

    def test_the_records_of_the_rejected_build_move_aside(self):
        lab = self.lab()
        self.built(lab)
        records = lab.root / ".stip/state/alpha"
        before = sorted(p.name for p in (records / "steps").iterdir())
        self.again(lab)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(sorted(p.name for p in (records / "steps").iterdir()), before)  # numbered from 01 again
        self.assertEqual(sorted(p.name for p in (records / "previous/1/steps").iterdir()), before)
        self.assertEqual(st["previous_builds"][0]["pr"], ".stip/state/alpha/previous/1/PR.md")
        self.assertTrue((lab.root / st["previous_builds"][0]["pr"]).is_file())
        self.assertTrue((lab.root / st["pr"]).is_file())
        self.assertNotIn("rejection", st)
        self.assertFalse(lab.git("worktree", "list").count("rejected/"))

    def test_a_taken_name_is_skipped(self):
        lab = self.lab()
        self.built(lab)
        lab.git("branch", "rejected/alpha-1", "dev")
        self.again(lab)
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["previous_builds"][0]["branch"], "rejected/alpha-2")
        self.assertEqual(lab.git("rev-parse", "rejected/alpha-1"), lab.git("rev-parse", "dev"))

    def test_a_rejection_before_any_build_does_not_explain_a_branch(self):
        lab = self.lab()
        lab.spec("alpha")
        self.again(lab)
        lab.git("branch", "bot/alpha")
        p = lab.stip("run", check=False)
        self.assertIn("already exists", p.stdout + p.stderr)
        self.assertEqual(lab.git("branch", "--list", "rejected/*"), "")

    def rejected_pair(self, lab: Lab) -> None:
        """alpha and beta own the same files; each was built, then rejected."""
        for sid in ("alpha", "beta"):
            lab.spec(sid, files=["src/"])
            lab.stip("run")
            self.assertEqual(lab.state(sid)["status"], "pr", lab.state(sid).get("history"))
            lab.stip("reject", sid, REASON)

    def test_two_rejected_specs_that_share_files_do_not_wait_for_each_other(self):
        lab = self.lab()
        self.rejected_pair(lab)
        lab.stip("approve", "alpha")
        time.sleep(1.1)  # approval order is by timestamp
        lab.stip("approve", "beta")
        lab.stip("run")
        alpha, beta = lab.state("alpha"), lab.state("beta")
        self.assertEqual((alpha["status"], alpha["proven"]), ("pr", True), alpha.get("history"))
        self.assertEqual([b["branch"] for b in alpha["previous_builds"]], ["rejected/alpha-1"])
        # on the new build of alpha, not behind its own old one
        self.assertEqual((beta["status"], beta["proven"], beta["base"]), ("pr", True, "bot/alpha"), beta.get("history"))

    def test_a_refused_spec_does_not_hold_the_files_of_the_others(self):
        lab = self.lab()
        self.rejected_pair(lab)
        lab.git("-C", lab.state("alpha")["worktree"], "checkout", "-q", "--detach")
        lab.stip("approve", "alpha")
        time.sleep(1.1)
        lab.stip("approve", "beta")
        p = lab.stip("run", check=False)
        self.assertIn("alpha: not started", p.stdout + p.stderr)
        self.assertEqual(lab.state("alpha")["status"], "approved")
        beta = lab.state("beta")
        self.assertEqual((beta["status"], beta["proven"]), ("pr", True), beta.get("history"))

    def test_a_worktree_with_a_detached_head_is_left_alone(self):
        lab = self.lab()
        wt = Path(self.built(lab)["worktree"])
        old = lab.git("rev-parse", "bot/alpha")
        lab.git("-C", str(wt), "checkout", "-q", "--detach")
        (wt / "left.txt").write_text("not committed\n")
        self.again(lab)
        p = lab.stip("run", check=False)
        self.assertIn("detached HEAD", p.stdout + p.stderr)
        self.assertEqual(lab.git("rev-parse", "bot/alpha"), old)
        self.assertEqual(lab.git("-C", str(wt), "rev-parse", "HEAD"), old)  # nothing committed off the branch
        self.assertTrue((wt / "left.txt").is_file())
        self.assertEqual(lab.git("branch", "--list", "rejected/*"), "")
        self.assertEqual(lab.state("alpha")["status"], "approved")
        lab.git("-C", str(wt), "switch", "-q", "bot/alpha")  # put right by hand: the next run finishes
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True), st.get("history"))
        self.assertIn("left.txt", lab.git("ls-tree", "-r", "--name-only", "rejected/alpha-1"))

    def test_a_worktree_whose_branch_was_deleted_by_hand_is_left_alone(self):
        lab = self.lab(github=True)
        wt = Path(self.built(lab)["worktree"])
        lab.git("-C", str(wt), "switch", "-q", "--detach")
        (wt / "mine.txt").write_text("on no branch\n")
        lab.git("-C", str(wt), "add", "-A")
        lab.git("-C", str(wt), "commit", "-q", "-m", "mine")
        lab.git("branch", "-D", "bot/alpha")
        self.again(lab)
        remote = self.remote_tip()
        out = lab.stip("run", check=False).stdout
        self.assertIn("the branch was deleted by hand", out)
        self.assertEqual((self.gh("pr", "close"), self.remote_tip()), ([], remote))
        self.assertEqual(lab.state("alpha")["status"], "approved")
        lab.git("-C", str(wt), "switch", "-q", "-c", "bot/alpha")  # as the message says
        self.rebuilt(lab)
        self.assertEqual(lab.git("show", "rejected/alpha-1:mine.txt"), "on no branch")

    def test_the_files_of_a_rejected_build_stay_taken_while_its_worker_runs(self):
        lab = self.lab()
        self.built(lab)
        self.again(lab)
        lab.spec("beta", files=["src/alpha.py"])
        s = stip.Stip(lab.root)
        ready, waiting = stip.schedule(s, {"alpha"})
        self.assertEqual((ready, waiting["beta"]), (
            [], "shares files with alpha (approved): starts on top of its pull request, once that is proven"))

    def test_the_heartbeat_of_another_run_holds_nothing(self):
        lab = self.lab()
        s = stip.Stip(lab.root)
        beat = {"pid": os.getpid(), "running": ["alpha"], "ended": None}
        (lab.root / ".stip/run.lock").write_text(str(os.getpid()))
        for changes, held in (({}, {"alpha"}), ({"pid": 1}, set()), ({"ended": "2026-12-22T04:00:00"}, set())):
            (lab.root / ".stip/state/run.beat").write_text(json.dumps({**beat, **changes}))
            self.assertEqual(stip.held_specs(s), held, changes)
        (lab.root / ".stip/state/run.beat").write_text(json.dumps(beat))
        (lab.root / ".stip/run.lock").unlink()
        self.assertEqual(stip.held_specs(s), set())  # the run was killed

    def test_a_worktree_on_another_branch_is_left_alone(self):
        lab = self.lab(github=True)
        wt = Path(self.built(lab)["worktree"])
        old, old_remote = lab.git("rev-parse", "bot/alpha"), self.remote_tip()
        lab.git("-C", str(wt), "switch", "-q", "-c", "side")
        (wt / "left.txt").write_text("not committed\n")
        self.again(lab)
        p = lab.stip("run", check=False)
        self.assertIn("is on side, not on bot/alpha", p.stdout + p.stderr)
        self.assertEqual((lab.git("rev-parse", "bot/alpha"), lab.git("rev-parse", "side")), (old, old))
        self.assertEqual(self.remote_tip(), old_remote)
        self.assertEqual(self.gh("pr", "close"), [])
        self.assertEqual(lab.git("branch", "--list", "rejected/*"), "")
        self.assertEqual(lab.state("alpha")["status"], "approved")

    def test_a_spec_rejected_under_its_own_worker_is_not_built_twice_at_once(self):
        held = self.tmp / "held.py"
        held.write_text(HELD_BUILDER)
        lab = self.lab(agents={"builder": [sys.executable, str(held), str(FAKE)], "reviewer": [sys.executable, str(FAKE), "reviewer"]})
        lab.spec("alpha")
        lab.spec("beta")
        p = subprocess.Popen([sys.executable, str(lab.root / ".stip/stip.py"), "run"], cwd=lab.root, env=lab.env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            beat = lab.root / ".stip/state/run.beat"
            self.wait_for(beat.exists, "no heartbeat")
            self.wait_for(lambda: (self.tmp / "at.alpha").exists() and (self.tmp / "at.beta").exists(), "no builder started")
            self.wait_for(lambda: json.loads(beat.read_text())["running"] == ["alpha", "beta"], "no heartbeat")
            self.again(lab)
            self.assertIn("alpha: its rejected build is still running", lab.stip("run", "--dry-run").stdout)
            (self.tmp / "go.beta").write_text("")
            self.wait_for(lambda: json.loads(beat.read_text())["running"] == ["alpha"], "beta did not end")
        finally:
            (self.tmp / "go.beta").write_text("")
            (self.tmp / "go.alpha").write_text("")
            out = p.communicate(timeout=90)[0]
        self.assertEqual(p.returncode, 0, out)
        self.assertLess(out.index("alpha: approved by the tech lead: this run lets it go"), out.rindex("alpha: started"), out)
        self.assertEqual(out.count("alpha: started"), 2, out)
        self.assertEqual(len([c for c in lab.calls() if (c["sid"], c["role"]) == ("alpha", "builder")]), 2)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 1))
        self.assertEqual([b["rejection"] for b in st["previous_builds"]], [REASON])
        self.assertEqual(lab.git("show", "rejected/alpha-1:src/alpha.py"), "def answer():\n    return 42")

    def test_an_old_reason_in_the_state_does_not_free_the_files_of_an_open_pull_request(self):
        lab = self.lab()  # an engine before this one never removed `rejection`
        st = {**self.built(lab), "rejection": "of a build long replaced"}
        (lab.root / ".stip/state/alpha.json").write_text(json.dumps(st))
        lab.spec("beta", files=["src/"])
        lab.stip("run")
        self.assertEqual(lab.state("beta")["base"], "bot/alpha")

    def test_a_commit_pushed_just_before_the_deletion_is_kept(self):
        lab = self.lab(github=True)
        self.built(lab)
        self.again(lab)
        clone = self.tmp / "clone"
        subprocess.run(["git", "clone", "-q", "-b", "bot/alpha", str(self.origin), str(clone)], check=True, env=lab.env)
        lab.env["FAKE_ON_CLOSE"] = f"cd '{clone}' && git commit -q --allow-empty -m late && git push -q origin bot/alpha"
        p = lab.stip("run", check=False)
        del lab.env["FAKE_ON_CLOSE"]
        self.assertIn("origin/bot/alpha changed in the meantime", p.stdout + p.stderr)
        late = lab.git("-C", str(clone), "rev-parse", "HEAD")
        self.assertEqual(self.remote_tip(), late)
        self.assertEqual(lab.state("alpha")["status"], "approved")
        self.assertNotIn("previous_builds", lab.state("alpha"))
        self.rebuilt(lab)
        self.assertEqual(lab.git("rev-parse", "rejected/alpha-1"), late)

    def test_a_stop_while_the_old_worktree_is_deleted(self):
        lab = self.lab()
        self.built(lab)
        old = lab.git("rev-parse", "bot/alpha")
        self.again(lab)
        p = subprocess.run([sys.executable, "-c", STOPPED_IN_RMTREE, str(lab.root / ".stip/stip.py")], cwd=lab.root,
                           env=lab.env, capture_output=True, text=True)
        self.assertEqual(p.returncode, 9, p.stdout + p.stderr)
        self.rebuilt(lab)
        self.assertEqual(lab.git("rev-parse", "rejected/alpha-1"), old)  # no commit that deletes the missing files
        self.assertEqual(sorted(x.name for x in (lab.root / ".stip/worktrees").iterdir()), ["alpha"])

    @unittest.skipIf(not hasattr(os, "geteuid") or os.geteuid() == 0, "needs a folder this user cannot delete")
    def test_a_worktree_that_cannot_be_deleted_does_not_block_the_build(self):
        lab = self.lab()
        cache = Path(self.built(lab)["worktree"]) / "cache"
        cache.mkdir()
        (cache / "x").write_text("x")
        cache.chmod(0o555)
        away = lab.root / ".stip/worktrees/.old-alpha-1"
        self.again(lab)
        try:
            out = self.rebuilt(lab)["output"]
            self.assertIn(".old-alpha-1 could not be deleted", out)
            self.assertTrue((away / "cache/x").is_file())
        finally:
            for folder in (cache, away / "cache"):
                if folder.exists():
                    folder.chmod(0o755)

    def test_a_folder_that_is_no_worktree_any_more_is_kept(self):
        lab = self.lab()
        wt = Path(self.built(lab)["worktree"])
        old = lab.git("rev-parse", "bot/alpha")
        (wt / "left.txt").write_text("not committed\n")
        (wt / ".git").unlink()
        self.again(lab)
        self.assertIn(".left-alpha-1", self.rebuilt(lab)["output"])
        self.assertTrue((lab.root / ".stip/worktrees/.left-alpha-1/left.txt").is_file())
        self.assertEqual(lab.git("rev-parse", "rejected/alpha-1"), old)

    def test_a_locked_worktree_is_left_alone(self):
        lab = self.lab()
        wt = self.built(lab)["worktree"]
        lab.git("worktree", "lock", wt)
        self.again(lab)
        self.refused(lab, f"git worktree unlock {wt}")
        lab.git("worktree", "unlock", wt)
        self.rebuilt(lab)

    def test_a_git_repository_inside_the_worktree_is_not_lost(self):
        for committed in (False, True):
            with self.subTest(committed=committed), tempfile.TemporaryDirectory() as tmp:
                self.tmp = Path(tmp)
                (self.tmp / "bin").mkdir()
                self.bin = self.tmp / "bin"
                lab = self.lab()
                wt = Path(self.built(lab)["worktree"])
                app = wt / "tools/app"
                app.mkdir(parents=True)
                lab.git("-C", str(app), "init", "-q")
                (app / "work.txt").write_text("work\n")
                lab.git("-C", str(app), "add", "-A")
                lab.git("-C", str(app), "commit", "-q", "-m", "nested")
                if committed:  # as the engine itself does after an attempt: only a link reaches the branch
                    lab.git("-C", str(wt), "add", "-A")
                    lab.git("-C", str(wt), "commit", "-q", "-m", "a link")
                self.again(lab)
                self.refused(lab, "holds another git repository (tools/app")
                self.assertTrue((app / "work.txt").is_file())
                app.rename(self.tmp / "app")
                self.rebuilt(lab)

    def test_a_stacked_pull_request_says_what_unblocks_it(self):
        lab = self.lab(github=True)
        self.built(lab)
        self.again(lab)
        lab.env["FAKE_STACKED"] = "https://github.com/o/lab/pull/9"
        out = self.refused(lab, "Rejecting its spec does not close it", "gh pr close https://github.com/o/lab/pull/9")
        self.assertNotIn("Merge", out)
        del lab.env["FAKE_STACKED"]
        self.rebuilt(lab)

    def test_a_paused_spec_on_a_build_that_was_sent_back_is_not_built(self):
        lab = self.lab(daily_budget_usd=0.025)  # alpha costs $0.02, the first attempt of beta $0.01
        self.built(lab)
        lab.spec("beta", depends_on=["alpha"])
        lab.plan(beta=["wrong", "right"])
        lab.stip("run")
        first = lab.state("beta")
        self.assertEqual((first["status"], first["base"], first["attempts"]), ("resume", "bot/alpha", 1))
        self.again(lab)
        self.set_budget(lab, 10)
        self.refused(lab, "beta is built on it. Reject it first")
        self.assertEqual(lab.state("beta")["attempts"], 1, "an attempt was paid on a rejected base")
        self.assertEqual(lab.state("beta")["status"], "resume")
        why = "built on the rejected build of alpha: reject beta too, then approve it again"
        self.assertIn(why, lab.stip("status").stdout)
        self.assertIn(f"beta: {why}", lab.stip("run", "--dry-run").stdout)
        lab.stip("reject", "beta", "its base was sent back")
        lab.stip("approve", "beta")
        self.rebuilt(lab)
        beta = lab.state("beta")
        self.assertEqual((beta["status"], beta["proven"], beta["base"]), ("pr", True, "bot/alpha"), beta["history"])
        lab.git("merge-base", "--is-ancestor", lab.git("rev-parse", "bot/alpha"), "bot/beta")
        self.assertIn("return 0", lab.git("show", "rejected/beta-1:src/beta.py"))

    def test_two_stacked_specs_sent_back_are_built_again_once_the_upper_pull_request_is_closed(self):
        lab = self.lab(github=True)
        self.built(lab)
        lab.spec("beta", depends_on=["alpha"])
        lab.stip("run")
        first = lab.state("beta")
        self.assertEqual((first["base"], first["pr"]), ("bot/alpha", "https://github.com/o/lab/pull/2"))
        old = {sid: lab.git("rev-parse", f"bot/{sid}") for sid in ("alpha", "beta")}
        self.again(lab)
        lab.stip("reject", "beta", "wrong base")
        lab.stip("approve", "beta")
        self.refused(lab, "Rejecting its spec does not close it", f"gh pr close {first['pr']}")
        self.assertEqual(self.gh("pr", "close"), [])  # an open pull request on the branch: the contract stops there
        with Path(lab.env["FAKE_GH_LOG"] + ".closed").open("a") as f:  # by hand, as the message said
            f.write(first["pr"] + "\n")
        self.rebuilt(lab)
        beta = lab.state("beta")
        self.assertEqual((beta["status"], beta["proven"], beta["base"]), ("pr", True, "bot/alpha"), beta["history"])
        self.assertEqual({sid: lab.git("rev-parse", f"rejected/{sid}-1") for sid in old}, old)

    def test_a_rejected_build_stays_while_a_worker_is_on_a_spec_above_it(self):
        lab = self.lab()
        self.built(lab)
        lab.spec("beta", depends_on=["alpha"])
        lab.stip("run")
        self.again(lab)
        lab.stip("reject", "beta", "wrong base")
        s = stip.Stip(lab.root)
        ready, waiting = stip.schedule(s, {"beta"})  # rejected under its worker, which still writes to it
        self.assertEqual((ready, waiting["alpha"]), ([], "beta is still running on its rejected build: starts once it has ended"))
        self.assertEqual(stip.schedule(s, set())[0], ["alpha"])

    def test_a_hook_that_refuses_the_left_work_does_not_block_the_build(self):
        lab = self.lab()
        (Path(self.built(lab)["worktree"]) / "left.txt").write_text("not committed\n")
        hook = lab.root / ".git/hooks/pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\n! git diff --cached --name-only | grep -q left.txt\n")
        hook.chmod(0o755)
        self.again(lab)
        self.rebuilt(lab)
        self.assertIn("left.txt", lab.git("ls-tree", "-r", "--name-only", "rejected/alpha-1"))

    def test_a_rejection_without_a_reason_is_built_again(self):
        lab = self.lab()
        self.built(lab)
        self.again(lab, reason="")
        self.assertEqual(self.rebuilt(lab)["previous_builds"][0]["rejection"], "")

    def test_the_kept_branch_has_no_upstream(self):
        lab = self.lab(github=True)
        self.built(lab)
        self.assertEqual(lab.git("for-each-ref", "--format=%(upstream:short)", "refs/heads/bot/alpha"), "origin/bot/alpha")
        self.again(lab)
        self.rebuilt(lab)
        self.assertEqual(lab.git("for-each-ref", "--format=%(upstream:short)", "refs/heads/rejected/alpha-1"), "")

    def test_the_comment_names_the_base_of_the_new_build(self):
        lab = self.lab(github=True)
        self.built(lab)
        lab.spec("beta", depends_on=["alpha"])
        lab.stip("run")
        self.assertEqual(lab.state("beta")["base"], "bot/alpha")
        lab.git("merge", "-q", "bot/alpha")  # alpha is merged since
        (lab.root / ".stip/state/alpha.json").write_text(json.dumps({**lab.state("alpha"), "status": "merged"}))
        lab.stip("reject", "beta", REASON)
        lab.stip("approve", "beta")
        lab.stip("run")
        self.assertEqual(lab.state("beta")["base"], "dev")
        self.assertIn("`beta` is built again from `dev`", self.gh("pr", "close")[0][-1])

    def test_work_in_the_way_of_the_remote_commits_goes_to_the_stash(self):
        lab = self.lab(github=True)
        wt = Path(self.built(lab)["worktree"])
        by_hand = self.push_by_hand(lab, "# by hand\n")
        (wt / "src/alpha.py").write_text("# not committed\n")
        self.again(lab)
        self.refused(lab, "is in their way", f"git -C {wt} stash -u", "a commit would make the two diverge")
        lab.git("-C", str(wt), "stash", "-q", "-u")  # as the message says
        self.rebuilt(lab)
        self.assertEqual(lab.git("rev-parse", "rejected/alpha-1"), by_hand)
        self.assertIn("# not committed", lab.git("show", "stash@{0}:src/alpha.py"))

    def test_the_reruns_for_the_closed_pull_request_do_not_count_for_the_next_one(self):
        lab = self.lab()
        self.built(lab)
        self.again(lab)
        s = stip.Stip(lab.root)
        s.no_machine_reruns.update(alpha=8, beta=3)
        with mock.patch.dict(os.environ, lab.env), contextlib.redirect_stdout(io.StringIO()):
            stip.set_aside(s, "alpha", s.load("alpha"), "dev")
        self.assertEqual(s.no_machine_reruns, {"beta": 3})

    def test_the_heartbeat_ends_before_the_last_write_of_the_run(self):
        lab = self.lab()
        real, last, order = stip.write_json, threading.Event(), []

        def write_json(path: Path, data: dict) -> None:
            if path.name == "run.beat":
                if threading.current_thread() is threading.main_thread():
                    last.set()
                    order.append("run")
                else:
                    last.wait(1)  # a slow disk: the run must not write meanwhile
                    order.append("heartbeat")
            real(path, data)

        with mock.patch.object(stip, "write_json", write_json), contextlib.redirect_stdout(io.StringIO()):
            stip.cmd_run(stip.Stip(lab.root), types.SimpleNamespace(dry_run=False, only=None))
        self.assertEqual(order, ["heartbeat", "run"])


if __name__ == "__main__":
    unittest.main()
