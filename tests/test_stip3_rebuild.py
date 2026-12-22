"""Unit tests for the rejected build that is set aside: the paths the acceptance tests do not take."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import Lab  # noqa: E402

# Logs its calls. FAKE_CLOSE_FAILS makes `pr close` fail, as an outage in the middle would.
FAKE_GH = r"""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
a = sys.argv[1:]
log = Path(os.environ["FAKE_GH_LOG"])
seen = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
with log.open("a") as f:
    f.write(json.dumps(a) + "\n")
if a[:2] == ["repo", "view"]:
    print(json.dumps({"name": "lab"}))
elif a[:2] == ["pr", "create"]:
    print(f"https://github.com/o/lab/pull/{1 + sum(1 for x in seen if x[:2] == ['pr', 'create'])}")
elif a[:2] == ["pr", "list"]:
    print("[]")
elif a[:2] == ["pr", "view"]:
    closed = Path(str(log) + ".closed")
    done = closed.exists() and a[2] in closed.read_text().split()
    print(json.dumps({"state": "CLOSED" if done else "OPEN", "mergedAt": None}))
elif a[:2] == ["pr", "close"]:
    if os.environ.get("FAKE_CLOSE_FAILS"):
        sys.stderr.write("HTTP 502\n")
        sys.exit(1)
    with Path(str(log) + ".closed").open("a") as f:
        f.write(a[2] + "\n")
elif a[:2] == ["pr", "checks"]:
    print(json.dumps([{"name": "test", "state": "SUCCESS", "bucket": "pass", "link": "", "workflow": "ci"}]))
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

    def lab(self, github: bool = False) -> Lab:
        lab = Lab(self.tmp, ci_poll_s=0.1, ci_wait_s=20)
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

    def again(self, lab: Lab) -> None:
        lab.stip("reject", "alpha", REASON)
        lab.stip("approve", "alpha")

    def push_by_hand(self, lab: Lab) -> str:
        """A commit on top of the remote branch, which the local branch does not have."""
        clone = self.tmp / "clone"
        subprocess.run(["git", "clone", "-q", "-b", "bot/alpha", str(self.origin), str(clone)], check=True, env=lab.env)
        for args in (["commit", "-q", "--allow-empty", "-m", "by hand"], ["push", "-q", "origin", "bot/alpha"]):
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
        first = self.built(lab)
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
        self.assertNotEqual(st["spec_commit"], first["spec_commit"])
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
        self.assertEqual(beta["status"], "approved")  # behind the new build of alpha, not behind its own old one
        self.assertIn("beta: shares files with alpha", lab.stip("run", "--dry-run").stdout)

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


if __name__ == "__main__":
    unittest.main()
