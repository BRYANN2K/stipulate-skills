"""Acceptance tests of ci-no-machine: a CI job GitHub never started is rerun until it runs; it is not a red check.

They use the fake GitHub, the bare origin and the scripted agents of ci-fix, with checks that wait for a machine.
"""
import json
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
sys.path[:0] = [str(ROOT / "tests" / "acceptance" / "ci-fix"), str(ROOT / "tests")]
import ci_fix_test  # noqa: E402

# Laid over the fake gh of ci-fix. A check with `no_machine: N` never starts until its run was rerun N times; its rule counts
# from there on. `gh api …/actions/jobs/<id>` answers what GitHub said of such a job on 2026-12-22, or of a job that ran.
WAITING = r'''
rounds = lambda c: len(list(d.glob(f"round-{c['link'].split('/runs/')[1].split('/')[0]}-*"))) if "/runs/" in c["link"] else 0
if args[:2] == ["run", "rerun"]:
    for a in args[2:]:
        if a.isdigit():
            (d / f"round-{a}-{time.time_ns()}").write_text("1")
            waiting = [c for c in sc["checks"] if f"/runs/{a}/" in c["link"] and rounds(c) <= c.get("no_machine", 0)]
            if waiting:  # it only got the job a machine, or not even that: the job has not run again
                sys.exit(0)
if args[:1] == ["api"]:
    if sc.get("api") == "down":
        print("gh: HTTP 502", file=sys.stderr)
        sys.exit(1)
    path = next((a for a in args[1:] if "/actions/jobs/" in a), "")
    for c in sc["checks"]:
        if path.strip("/") == "repos/o/lab/actions/jobs/" + c["link"].rsplit("/", 1)[-1]:
            never = rounds(c) < c.get("no_machine", 0)
            print(json.dumps({"name": c["name"], "status": "completed", "conclusion": "cancelled" if never else "failure",
                              "runner_id": 0 if never else 7, "runner_name": "" if never else "GitHub Actions 7",
                              "steps": [] if never else [{"name": "Run tests", "conclusion": "failure"}]}))
            sys.exit(0)
    print("gh: Not Found (HTTP 404)", file=sys.stderr)
    sys.exit(1)
'''
AFTER = 'prs = json.loads(prs_path.read_text()) if prs_path.exists() else {}\n'
BUCKET = '        if pending:\n            bucket = "pending"\n'
FAKE_GH = (ci_fix_test.FAKE_GH
           .replace(AFTER, AFTER + WAITING, 1)
           .replace(BUCKET, BUCKET + '        elif rounds(c) < c.get("no_machine", 0):\n            bucket = "cancel"\n', 1)
           .replace('"pending": "IN_PROGRESS"}', '"pending": "IN_PROGRESS", "cancel": "CANCELLED"}', 1)
           .replace('sys.exit(1 if "fail" in buckets else', 'sys.exit(1 if buckets & {"fail", "cancel"} else', 1))
for needle in ("rounds(c) < c.get", '"cancel": "CANCELLED"', 'buckets & {"fail", "cancel"}', 'path.strip("/")'):
    assert needle in FAKE_GH, needle

TEST = {"name": "test", "link": "https://github.com/o/lab/actions/runs/111/job/222"}
LINT = {"name": "lint", "link": "https://github.com/o/lab/actions/runs/333/job/444"}


class NoMachineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        real = ci_fix_test.FAKE_GH
        ci_fix_test.FAKE_GH = FAKE_GH
        self.addCleanup(setattr, ci_fix_test, "FAKE_GH", real)

    def ci(self, *checks: dict, plan: dict | None = None, config: dict | None = None, **scenario) -> "ci_fix_test.CiLab":
        c = ci_fix_test.CiLab(Path(self.tmp.name), {"required": [x["name"] for x in checks], "checks": list(checks), **scenario}, plan)
        if config:
            path = c.lab.root / ".stip" / "config.json"
            path.write_text(json.dumps({**json.loads(path.read_text()), **config}, indent=2))
            c.lab.git("commit", "-q", "-am", "chore: configure stip")
        c.lab.spec("alpha")
        return c

    def reruns(self, c) -> list[str]:
        calls = c.gh_calls("run", "rerun")
        for call in calls:
            self.assertIn("--failed", call)
        return [a for call in calls for a in call if a.isdigit()]

    def test_ac1_a_job_without_a_machine_is_rerun_until_it_runs(self) -> None:
        c = self.ci({**TEST, "rule": "pass", "no_machine": 2})
        out = c.lab.stip("run").stdout
        self.assertEqual(self.reruns(c), ["111", "111"])
        self.assertEqual(len(c.agent_calls("builder")), 1, "a builder was paid for a job GitHub never started")
        ci = c.spec_view("alpha")["ci"]
        self.assertEqual((ci["state"], ci["reruns"], ci["fixes"]), ("pass", 0, 0), ci)
        self.assertEqual(ci["no_machine"], [], ci)
        self.assertEqual(c.lab.state("alpha")["attempts"], 1)
        self.assertIn("alpha: GitHub had no machine for test: rerun 1", out)
        self.assertIn("alpha: GitHub had no machine for test: rerun 2", out)

    def test_ac2_the_free_rerun_is_still_there_for_a_real_failure(self) -> None:
        c = self.ci({**TEST, "rule": "flaky", "no_machine": 1})
        c.lab.stip("run")
        self.assertEqual(self.reruns(c), ["111", "111"])
        self.assertEqual(len(c.agent_calls("builder")), 1, "the free rerun was spent on a job without a machine")
        ci = c.spec_view("alpha")["ci"]
        self.assertEqual((ci["state"], ci["reruns"], ci["fixes"]), ("pass", 1, 0), ci)

    def test_ac3_a_real_failure_beside_it_is_fixed_alone(self) -> None:
        c = self.ci({**TEST, "rule": "marker"}, {**LINT, "rule": "pass", "no_machine": 3}, plan={"alpha": ["right", "cifix"]})
        c.lab.stip("run")
        prompts = [x["prompt"] for x in c.agent_calls("builder")]
        self.assertEqual(len(prompts), 2, "the real failure was not fixed")
        listed = [line for line in prompts[1].splitlines() if line.startswith("- ") and "/actions/runs/" in line]
        self.assertEqual(listed, [f"- test ({TEST['link']})"])
        self.assertEqual(c.spec_view("alpha")["ci"]["state"], "pass")

    def test_ac4_no_machine_at_all_ends_the_run_without_a_builder(self) -> None:
        c = self.ci({**TEST, "rule": "pass", "no_machine": 99}, config={"ci_no_machine_reruns": 2})
        out = c.lab.stip("run").stdout
        self.assertEqual(self.reruns(c), ["111", "111"])
        self.assertIn("alpha: GitHub still has no machine for test", out)
        view = c.spec_view("alpha")
        self.assertEqual((view["status"], view["ci"]["state"], view["ci"]["no_machine"]), ("pr", "pending", ["test"]))
        self.assertEqual([c["bucket"] for c in view["ci"]["checks"]], ["pending"])
        c.lab.stip("run")
        self.assertEqual(self.reruns(c), ["111"] * 4, "a later run did not ask GitHub again")
        self.assertEqual(len(c.agent_calls("builder")), 1)

    def test_ac5_a_job_that_cannot_be_read_stays_red(self) -> None:
        c = self.ci({**TEST, "rule": "marker", "no_machine": 1}, plan={"alpha": ["right", "cifix"]}, api="down")
        c.lab.stip("run")
        self.assertEqual(self.reruns(c), ["111"], "only the free rerun")
        self.assertEqual(len(c.agent_calls("builder")), 2)
        self.assertEqual(c.spec_view("alpha")["ci"]["state"], "pass")

    def test_ac6_the_docs(self) -> None:
        text = (ROOT / "docs" / "stip3.md").read_text()
        self.assertIn("ci_no_machine_reruns", text)
        self.assertIn("no machine", text)


if __name__ == "__main__":
    unittest.main()
