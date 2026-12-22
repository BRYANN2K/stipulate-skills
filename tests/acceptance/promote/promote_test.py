"""Acceptance tests for promote: `stip.py promote staging|main`."""
import json
import os
import subprocess
import sys
import tempfile
import time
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

PR_URL = "https://github.com/acme/lab/pull/7"
FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
reads = any(a in ("--body-file", "--input") and i + 1 < len(args) and args[i + 1] == "-" for i, a in enumerate(args))
stdin = sys.stdin.read() if reads else ""
with open(os.environ["FAKE_GH_LOG"], "a") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "stdin": stdin}) + "\\n")
args = sys.argv[1:]
if args[:2] == ["pr", "list"]:
    print(os.environ.get("FAKE_GH_PRS", "[]"))
elif args[:2] == ["pr", "create"]:
    print("%s")
""" % PR_URL


def with_try(lab: Lab, sid: str) -> None:
    lab.spec(sid, approve=False)
    p = lab.root / ".stip/drafts" / sid / "spec.json"
    data = json.loads(p.read_text())
    data["try"] = {"command": "python3 -c pass", "scenarios": ["it runs"]}
    p.write_text(json.dumps(data))
    lab.stip("approve", sid)
    time.sleep(1.1)


class PromoteTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        lab = self.lab = Lab(self.tmp)
        lab.git("branch", "staging", "main")
        with_try(lab, "alpha")
        lab.spec("beta")
        lab.spec("gamma")
        lab.plan(alpha=["right"], beta=["right"], gamma=["right"])
        lab.stip("run")
        lab.stip("try", "alpha", "--run")
        lab.stip("try", "alpha", "--ok", "1")
        lab.stip("accept", "alpha")
        lab.stip("accept", "beta", "--untried", "a one-line change")
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "gh").write_text(FAKE_GH)
        (bin_dir / "gh").chmod(0o755)
        self.gh_log = self.tmp / "gh.jsonl"
        self.env = {**lab.env, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "FAKE_GH_LOG": str(self.gh_log)}

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def promote(self, *args: str, check: bool = True, env: dict | None = None) -> subprocess.CompletedProcess:
        return self.lab.stip("promote", *args, check=check, env=env or self.env)

    def gh_calls(self) -> list[dict]:
        return [json.loads(x) for x in self.gh_log.read_text().splitlines()] if self.gh_log.exists() else []

    def add_origin(self) -> None:
        bare = self.tmp / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        self.lab.git("remote", "add", "origin", str(bare))
        self.lab.git("push", "-q", "origin", "dev", "staging", "main")

    def test_ac1_dry_run_lists_the_carried_specs(self):
        out = self.promote("staging", "--dry-run").stdout
        self.assertIn("promote: dev → staging", out)
        self.assertIn("alpha", out)
        self.assertIn("answer alpha", out)
        self.assertIn("beta", out)
        self.assertNotIn("gamma", out, "gamma is not merged on dev")
        self.assertLess(out.index("alpha"), out.index("beta"))
        self.assertIn("stip-verify", out)
        commits = self.lab.git("rev-list", "--count", "staging..dev")
        self.assertIn(commits, out)
        self.assertEqual(self.gh_calls(), [])

    def test_ac2_nothing_to_promote(self):
        self.lab.git("branch", "-f", "staging", "dev")
        p = self.promote("staging", "--dry-run")
        self.assertEqual(p.returncode, 0)
        self.assertIn("nothing to promote", p.stdout.lower())
        self.add_origin()
        p = self.promote("staging")
        self.assertIn("nothing to promote", p.stdout.lower())
        self.assertFalse([c for c in self.gh_calls() if c["argv"][:2] == ["pr", "create"]])

    def test_ac3_main_is_promoted_from_staging(self):
        lab = self.lab
        lab.git("branch", "-f", "staging", "dev")
        lab.stip("accept", "gamma")
        out = self.promote("main", "--dry-run").stdout
        self.assertIn("promote: staging → main", out)
        self.assertIn("alpha", out)
        self.assertNotIn("gamma", out)
        out = self.promote("staging", "--dry-run").stdout
        self.assertIn("gamma", out)
        self.assertNotIn("alpha", out)

    def test_ac4_the_body_shows_each_try_record(self):
        self.lab.stip("accept", "gamma")
        out = self.promote("staging", "--dry-run").stdout
        lines = {sid: next(x for x in out.splitlines() if sid in x and "answer" in x) for sid in ("alpha", "beta", "gamma")}
        self.assertIn("tried by the human", lines["alpha"])
        self.assertIn("merged without a try: a one-line change", lines["beta"])
        self.assertIn("no try record", lines["gamma"])

    def test_ac5_a_new_promotion_pr_is_created(self):
        self.add_origin()
        p = self.promote("staging")
        self.assertIn(PR_URL, p.stdout)
        creates = [c for c in self.gh_calls() if c["argv"][:2] == ["pr", "create"]]
        self.assertEqual(len(creates), 1)
        argv = creates[0]["argv"]
        self.assertEqual(argv[argv.index("--base") + 1], "staging")
        self.assertEqual(argv[argv.index("--head") + 1], "dev")
        self.assertEqual(argv[argv.index("--body-file") + 1], "-")
        self.assertIn("alpha", creates[0]["stdin"])
        events = (self.lab.root / ".stip/state/events.ndjson").read_text().splitlines()
        last = [json.loads(x) for x in events if PR_URL in x]
        self.assertTrue(last, "no event for the promotion PR")
        self.assertEqual((last[-1]["type"], last[-1]["url"], last[-1]["source"], last[-1]["target"]),
                         ("promotion", PR_URL, "dev", "staging"))
        self.assertIsNone(last[-1]["run_id"])

    def test_ac6_an_open_promotion_pr_is_updated(self):
        self.add_origin()
        env = {**self.env, "FAKE_GH_PRS": json.dumps([{"url": PR_URL}])}
        p = self.promote("staging", env=env)
        self.assertIn(PR_URL, p.stdout)
        calls = self.gh_calls()
        self.assertFalse([c for c in calls if c["argv"][:2] == ["pr", "create"]])
        edits = [c for c in calls if c["argv"][:2] == ["pr", "edit"]]
        self.assertEqual(len(edits), 1)
        self.assertIn(PR_URL, edits[0]["argv"])
        self.assertIn("beta", edits[0]["stdin"])

    def test_ac7_bad_targets_and_missing_branches_are_refused(self):
        p = self.promote("prod", "--dry-run", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("staging", p.stderr)
        self.assertIn("main", p.stderr)
        self.lab.git("branch", "-D", "staging")
        p = self.promote("staging", "--dry-run", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("staging", p.stderr)
        self.lab.git("branch", "staging", "main")
        p = self.promote("staging", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("--dry-run", p.stderr)
        self.assertEqual(self.gh_calls(), [])

    def test_ac8_json_is_versioned(self):
        out = json.loads(self.promote("staging", "--dry-run", "--json").stdout)
        self.assertEqual(out["schema_version"], 1)
        self.assertEqual((out["source"], out["target"], out["pr"]), ("dev", "staging", None))
        self.assertEqual([s["id"] for s in out["specs"]], ["alpha", "beta"])
        self.assertEqual(out["specs"][0]["criteria"], 1)
        self.assertEqual(out["specs"][0]["title"], "answer alpha")
        self.assertIn("tried by the human", out["specs"][0]["try"])
        self.assertEqual(out["commits"], int(self.lab.git("rev-list", "--count", "staging..dev")))
        self.assertGreater(out["commits"], 0)


class PromoteDocsTest(unittest.TestCase):
    def test_ac9_promotion_is_documented(self):
        text = (ROOT / "docs" / "stip3.md").read_text()
        self.assertIn("## Promotion", text)
        section = text.split("## Promotion", 1)[1].split("\n## ", 1)[0]
        for needle in ("stip.py promote", "staging", "main", "--dry-run"):
            self.assertIn(needle, section, needle)
        self.assertIn("human", section.lower())


if __name__ == "__main__":
    unittest.main()
