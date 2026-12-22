"""Acceptance tests for rebuild-after-reject: a rejected spec that is approved again is built again, and the old build is kept."""
import json
import os
import subprocess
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
from test_stip3_engine import Lab  # noqa: E402

# Logs its calls. PRs are numbered from 1; FAKE_PR_STATE is the state of each one, FAKE_STACKED the URL of a PR based on the branch.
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
    url = os.environ.get("FAKE_STACKED")
    print(json.dumps([{"url": url, "number": 9, "state": "OPEN"}] if url and "--base" in a else []))
elif a[:2] == ["pr", "view"]:
    state = os.environ.get("FAKE_PR_STATE", "OPEN")
    print(json.dumps({"state": state, "mergedAt": "2026-12-20T10:00:00Z" if state == "MERGED" else None, "url": a[2]}))
elif a[:2] == ["pr", "checks"]:
    print(json.dumps([{"name": "test", "state": "SUCCESS", "bucket": "pass", "link": "", "workflow": "ci"}]))
"""

REASON = "the answer must come with a unit 4471"


class RebuildTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.gh_log = self.tmp / "gh.jsonl"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def lab(self, github: bool = False) -> Lab:
        lab = Lab(self.tmp, ci_poll_s=0.1, ci_wait_s=20)
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        gh = bin_dir / "gh"
        gh.write_text(FAKE_GH if github else "#!/bin/sh\nexit 1\n")
        gh.chmod(0o755)
        lab.env.update(PATH=f"{bin_dir}{os.pathsep}{lab.env['PATH']}", FAKE_GH_LOG=str(self.gh_log))
        if github:
            self.origin = self.tmp / "origin.git"
            subprocess.run(["git", "init", "-q", "--bare", str(self.origin)], check=True)
            lab.git("remote", "add", "origin", str(self.origin))
            lab.git("push", "-q", "origin", "dev")
        lab.plan(alpha=["right"] * 6)
        return lab

    def gh(self, *head: str) -> list[list[str]]:
        calls = [json.loads(x) for x in self.gh_log.read_text().splitlines()] if self.gh_log.exists() else []
        return [c for c in calls if c[:len(head)] == list(head)]

    def tip(self, lab: Lab, ref: str) -> str:
        return lab.git("rev-parse", "--verify", ref)

    def remote_tip(self) -> str:
        return subprocess.run(["git", "--git-dir", str(self.origin), "rev-parse", "refs/heads/bot/alpha"],
                              capture_output=True, text=True).stdout.strip()

    def build(self, lab: Lab) -> dict:
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True), st.get("history"))
        return st

    def reject_and_approve(self, lab: Lab) -> None:
        lab.stip("reject", "alpha", REASON)
        lab.stip("approve", "alpha")

    def test_ac1_ac2_ac5_a_second_and_a_third_build(self):
        lab = self.lab()
        first = self.build(lab)
        old = self.tip(lab, "bot/alpha")
        (Path(first["worktree"]) / "left.txt").write_text("not committed\n")
        self.reject_and_approve(lab)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True), st.get("history"))
        self.assertIn("left.txt", lab.git("ls-tree", "-r", "--name-only", "rejected/alpha-1"))
        lab.git("merge-base", "--is-ancestor", old, "rejected/alpha-1")
        self.assertNotIn("left.txt", lab.git("ls-tree", "-r", "--name-only", "bot/alpha"))
        self.assertEqual(lab.git("merge-base", "bot/alpha", "rejected/alpha-1"), self.tip(lab, "dev"))
        self.assertEqual(len(st["evidence"]), 1)
        self.assertEqual(len(st["decisions"]), len(first["decisions"]))
        self.assertEqual([p["branch"] for p in st["previous_builds"]], ["rejected/alpha-1"])
        self.assertIn(REASON, st["previous_builds"][0]["rejection"])
        self.reject_and_approve(lab)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True), st.get("history"))
        self.assertEqual([p["branch"] for p in st["previous_builds"]], ["rejected/alpha-1", "rejected/alpha-2"])
        shown = {x["id"]: x for x in json.loads(lab.stip("status", "--json").stdout)["specs"]}["alpha"]
        self.assertEqual(len(shown["previous_builds"]), 2)

    def test_ac5_status_json_without_a_previous_build(self):
        lab = self.lab()
        lab.spec("alpha")
        shown = {x["id"]: x for x in json.loads(lab.stip("status", "--json").stdout)["specs"]}["alpha"]
        self.assertEqual(shown["previous_builds"], [])

    def test_ac3_the_old_pull_request_is_closed_and_a_new_one_opened(self):
        lab = self.lab(github=True)
        first = self.build(lab)
        self.assertTrue(first["pr"].endswith("/pull/1"), first["pr"])
        old = self.remote_tip()
        self.reject_and_approve(lab)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True), st.get("history"))
        self.assertTrue(st["pr"].endswith("/pull/2"), st["pr"])
        closed = self.gh("pr", "close")
        self.assertEqual(len(closed), 1, closed)
        self.assertTrue(any(x in ("1", first["pr"]) for x in closed[0]), closed)
        self.assertIn(REASON, json.dumps(self.gh("pr")))
        self.assertEqual(self.remote_tip(), self.tip(lab, "bot/alpha"))
        lab.git("merge-base", "--is-ancestor", old, "rejected/alpha-1")
        self.assertEqual(st["previous_builds"][0]["pr"], first["pr"])

    def refused(self, lab: Lab, needle: str) -> None:
        local, remote, creates = self.tip(lab, "bot/alpha"), self.remote_tip(), len(self.gh("pr", "create"))
        p = lab.stip("run", check=False)
        self.assertIn(needle, p.stdout + p.stderr)
        self.assertEqual((self.tip(lab, "bot/alpha"), self.remote_tip()), (local, remote))
        self.assertEqual(self.gh("pr", "close"), [])
        self.assertEqual(len(self.gh("pr", "create")), creates)
        self.assertNotEqual(lab.state("alpha")["status"], "pr")
        self.assertEqual(lab.git("branch", "--list", "rejected/*"), "")

    def test_ac4_a_diverged_remote_branch(self):
        lab = self.lab(github=True)
        self.build(lab)
        clone = self.tmp / "clone"
        env = lab.env
        subprocess.run(["git", "clone", "-q", "-b", "bot/alpha", str(self.origin), str(clone)], check=True, env=env)
        for args in (["reset", "-q", "--hard", "HEAD^"], ["commit", "-q", "--allow-empty", "-m", "by hand"], ["push", "-q", "-f", "origin", "bot/alpha"]):
            subprocess.run(["git", "-C", str(clone), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], check=True, env=env)
        self.reject_and_approve(lab)
        self.refused(lab, "diverged")

    def test_ac4_a_merged_pull_request(self):
        lab = self.lab(github=True)
        self.build(lab)
        self.reject_and_approve(lab)
        lab.env["FAKE_PR_STATE"] = "MERGED"
        self.refused(lab, "merged")

    def test_ac4_a_stacked_pull_request(self):
        lab = self.lab(github=True)
        self.build(lab)
        self.reject_and_approve(lab)
        lab.env["FAKE_STACKED"] = "https://github.com/o/lab/pull/9"
        self.refused(lab, "https://github.com/o/lab/pull/9")

    def test_ac6_a_branch_without_a_rejected_build_is_refused(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.git("branch", "bot/alpha")
        p = lab.stip("run", check=False)
        self.assertIn("already exists", p.stdout + p.stderr)
        self.assertEqual(lab.git("branch", "--list", "rejected/*"), "")

    def test_ac7_the_docs(self):
        docs = (ROOT / "docs" / "stip3.md").read_text()
        for needle in ("rejected/<id>-", "previous_builds"):
            self.assertIn(needle, docs)


if __name__ == "__main__":
    unittest.main()
