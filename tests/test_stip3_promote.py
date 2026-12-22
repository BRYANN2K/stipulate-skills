"""`stip.py promote`: the paths the acceptance tests leave out."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import Lab, stip  # noqa: E402

PR_URL = "https://github.com/acme/lab/pull/9"
FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
stdin = sys.stdin.read() if "--body-file" in args else ""
with open(os.environ["FAKE_GH_LOG"], "a") as f:
    f.write(json.dumps({"argv": args, "stdin": stdin}) + "\\n")
if args[:2] == ["pr", "list"]:
    print(os.environ.get("FAKE_GH_PRS", "[]"))
elif args[:2] == ["pr", os.environ.get("FAKE_GH_FAIL", "")]:
    sys.stderr.write("gh: boom\\n")
    sys.exit(1)
elif args[:2] == ["pr", "create"]:
    print("%s")
""" % PR_URL

CONTRACT = "# {sid}\n\n## Acceptance criteria (EARS)\n- AC-1: When asked, the system shall answer.\n- AC-2: If not, it shall say so.\n"


def land(lab: Lab, *sids: str, title: str | None = None) -> None:
    """Specs as a merge leaves them on the current branch: one commit for all of them."""
    for sid in sids:
        d = lab.root / ".stip/specs" / sid
        d.mkdir(parents=True)
        (d / "spec.json").write_text(json.dumps({"id": sid, "title": title or f"title of {sid}"}))
        (d / "contract.md").write_text(CONTRACT.format(sid=sid))
    lab.git("add", "-A")
    lab.git("commit", "-qm", f"land {' '.join(sids)}")


class PromoteUnitTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        lab = self.lab = Lab(self.tmp)
        lab.git("branch", "staging", "main")
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "gh").write_text(FAKE_GH)
        (bin_dir / "gh").chmod(0o755)
        self.gh_log = self.tmp / "gh.jsonl"
        self.env = {**lab.env, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "FAKE_GH_LOG": str(self.gh_log)}
        self.state = lab.root / ".stip/state"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def promote(self, *args: str, check: bool = True, **env: str) -> subprocess.CompletedProcess:
        return self.lab.stip("promote", *args, check=check, env={**self.env, **env})

    def gh_calls(self) -> list[list[str]]:
        return [json.loads(x)["argv"] for x in self.gh_log.read_text().splitlines()] if self.gh_log.exists() else []

    def add_origin(self) -> None:
        bare = self.tmp / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        self.lab.git("remote", "add", "origin", str(bare))
        self.lab.git("push", "-q", "origin", "dev", "staging", "main")

    def events(self) -> list[dict]:
        p = self.state / "events.ndjson"
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    def test_a_dry_run_reads_committed_files_and_creates_no_state(self):
        land(self.lab, "zeta")
        land(self.lab, "alpha", title="pipes | and\nlines")
        self.assertFalse(self.state.exists())
        out = json.loads(self.promote("staging", "--dry-run", "--json").stdout)
        self.assertEqual([(x["id"], x["criteria"], x["try"]) for x in out["specs"]],
                         [("zeta", 2, "no try record"), ("alpha", 2, "no try record")])
        body = self.promote("staging", "--dry-run").stdout
        self.assertIn("| alpha | pipes \\| and lines | 2 | no try record |", body)
        self.assertFalse(self.state.exists())

    def test_the_latest_try_event_wins(self):
        land(self.lab, "alpha")
        self.state.mkdir()
        history = [{"event": "tried by the human"}, {"event": "rejected"},
                   {"event": "merged without a try: hotfix"}, {"event": "merged by the human"}]
        (self.state / "alpha.json").write_text(json.dumps({"id": "alpha", "history": history}))
        out = json.loads(self.promote("staging", "--dry-run", "--json").stdout)
        self.assertEqual(out["specs"][0]["try"], "merged without a try: hotfix")

    def test_the_try_of_a_rejected_build_is_not_the_try_of_the_next_one(self):
        lab = self.lab
        history = ["approved", "started on dev", "draft pr", "tried by the human", "rejected", "approved",
                   "rejected build kept as rejected/alpha-1", "started on dev", "draft pr", "merged by the human"]
        s = stip.Stip(lab.root)
        s.save("alpha", {"id": "alpha", "status": "merged", "history": [{"at": "1", "event": e} for e in history[:-1]]}, history[-1])
        self.assertEqual(stip.try_record(s, "alpha"), "no try record")

    def test_specs_that_arrive_in_one_merge_commit_are_all_listed(self):
        lab = self.lab
        land(lab, "beta")
        land(lab, "alpha")
        lab.git("switch", "-q", "staging")
        lab.git("merge", "-q", "--no-ff", "dev", "-m", "promote dev")
        lab.git("switch", "-q", "dev")
        out = json.loads(self.promote("main", "--dry-run", "--json").stdout)
        self.assertEqual((out["source"], [x["id"] for x in out["specs"]]), ("staging", ["alpha", "beta"]))

    def test_the_chain_follows_the_config(self):
        cfg = self.lab.root / ".stip/config.json"
        cfg.write_text(json.dumps({**json.loads(cfg.read_text()), "promotion": ["preprod"]}))
        self.lab.git("branch", "preprod", "main")
        out = json.loads(self.promote("preprod", "--dry-run", "--json").stdout)
        self.assertEqual((out["source"], out["target"]), ("dev", "preprod"))
        p = self.promote("staging", "--dry-run", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("preprod", p.stderr)
        p = self.promote("dev", "--dry-run", check=False)
        self.assertEqual(p.returncode, 1, "the base is not a promotion target")

    def test_commits_without_a_spec_are_still_promoted(self):
        out = self.promote("staging", "--dry-run").stdout
        self.assertIn("No spec is new", out)
        self.assertNotIn("nothing to promote", out.lower())

    def test_with_a_remote_the_origin_branches_are_compared_after_a_fetch(self):
        lab = self.lab
        land(lab, "alpha")
        self.add_origin()
        land(lab, "local-only")  # committed here, never pushed
        other = self.tmp / "other"
        subprocess.run(["git", "clone", "-q", "-b", "dev", str(self.tmp / "origin.git"), str(other)], check=True)
        d = other / ".stip/specs/pushed-elsewhere"
        d.mkdir(parents=True)
        (d / "spec.json").write_text(json.dumps({"title": "from another clone"}))
        for args in (["add", "-A"], ["commit", "-qm", "land pushed-elsewhere"], ["push", "-q", "origin", "dev"]):
            subprocess.run(["git", *args], cwd=other, env=lab.env, check=True, capture_output=True)
        out = json.loads(self.promote("staging", "--dry-run", "--json").stdout)
        self.assertEqual([x["id"] for x in out["specs"]], ["alpha", "pushed-elsewhere"])
        self.assertEqual(self.gh_calls(), [])

    def test_a_branch_missing_on_origin_is_refused(self):
        self.add_origin()
        self.lab.git("push", "-q", "origin", "--delete", "staging")
        p = self.promote("staging", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("staging", p.stderr)
        self.assertIn("origin", p.stderr)
        self.assertEqual(self.gh_calls(), [])

    def test_a_branch_deleted_on_origin_from_elsewhere_is_refused(self):
        land(self.lab, "alpha")
        self.add_origin()
        self.lab.git("fetch", "-q", "origin")  # this clone still tracks origin/staging
        other = self.tmp / "other"
        subprocess.run(["git", "clone", "-q", str(self.tmp / "origin.git"), str(other)], check=True)
        subprocess.run(["git", "push", "-q", "origin", "--delete", "staging"], cwd=other, env=self.lab.env,
                       check=True, capture_output=True)
        p = self.promote("staging", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("Branch staging does not exist on origin", p.stderr)
        self.assertEqual(self.gh_calls(), [])

    def test_an_unwritable_state_dir_still_prints_the_url(self):
        land(self.lab, "alpha")
        self.add_origin()
        self.state.write_text("a file where the state directory goes")
        p = self.promote("staging", check=False)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(PR_URL, p.stdout)
        self.assertIn("event not written", p.stderr)
        self.assertNotIn("Traceback", p.stderr)

    def test_a_failed_gh_exits_1_and_writes_no_event(self):
        land(self.lab, "alpha")
        self.add_origin()
        p = self.promote("staging", check=False, FAKE_GH_FAIL="create")
        self.assertEqual(p.returncode, 1)
        self.assertIn("boom", p.stderr)
        self.assertEqual([e for e in self.events() if e["type"] == "promotion"], [])

    def test_json_carries_the_pr_and_an_update_writes_an_event_too(self):
        land(self.lab, "alpha")
        self.add_origin()
        out = json.loads(self.promote("staging", "--json", FAKE_GH_PRS=json.dumps([{"url": PR_URL}])).stdout)
        self.assertEqual(out["pr"], PR_URL)
        self.assertEqual([c[:2] for c in self.gh_calls()], [["pr", "list"], ["pr", "edit"]])
        last = self.events()[-1]
        self.assertEqual((last["type"], last["url"], last["run_id"]), ("promotion", PR_URL, None))

    def test_nothing_to_promote_keeps_json_parseable(self):
        self.lab.git("branch", "-f", "staging", "dev")
        p = self.promote("staging", "--dry-run", "--json")
        out = json.loads(p.stdout)
        self.assertEqual((out["commits"], out["specs"], out["pr"]), (0, [], None))
        self.assertIn("Nothing to promote", p.stderr)

    def test_promote_neither_moves_a_branch_nor_pushes(self):
        lab = self.lab
        land(lab, "alpha")
        self.add_origin()
        refs = lambda cwd: subprocess.run(["git", "for-each-ref", "refs/heads"], cwd=cwd, check=True,
                                          capture_output=True, text=True).stdout
        before = refs(lab.root), refs(self.tmp / "origin.git")
        self.promote("staging")
        self.assertEqual((refs(lab.root), refs(self.tmp / "origin.git")), before)

    def test_the_body_names_the_check_and_the_humans_merge(self):
        body = stip.promotion_body("dev", "staging", 1, [{"id": "a", "title": "t", "criteria": 1, "try": stip.NO_TRY}])
        self.assertIn("1 spec, 1 commit.", body)
        self.assertIn("## Before you merge", body)
        self.assertIn("`stip-verify`", body)
        self.assertIn("never merges", body)


if __name__ == "__main__":
    unittest.main()
