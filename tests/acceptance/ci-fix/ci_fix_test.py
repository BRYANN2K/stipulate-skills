"""Acceptance tests for ci-fix: the run follows the PR's CI, reruns a red check once, then fixes it within the spec's budget.

GitHub is a fake `gh` on PATH, backed by a bare `origin` repository; the agents are a scripted fake.
"""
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

TEST_LINK = "https://github.com/o/lab/actions/runs/111/job/222"
LINT_LINK = "https://github.com/o/lab/actions/runs/333/job/444"
GUARD_LINK = "https://dashboard.gitguardian.com/"
LOG_LINE = "FAIL: answer() lacks the ci marker"

FAKE_GH = r'''#!/usr/bin/env python3
import json, os, subprocess, sys, time
from pathlib import Path
d = Path(os.environ["FAKE_GH_DIR"])
args = sys.argv[1:]
with open(d / "gh.jsonl", "a") as f:
    f.write(json.dumps(args) + "\n")
sc = json.loads((d / "scenario.json").read_text())
prs_path = d / "prs.json"
prs = json.loads(prs_path.read_text()) if prs_path.exists() else {}
if args[:2] == ["repo", "view"]:
    print(json.dumps({"name": "lab"}))
    sys.exit(0)
if args[:2] == ["pr", "create"]:
    head = args[args.index("--head") + 1]
    url = f"https://github.com/o/lab/pull/{len(prs) + 1}"
    prs[url] = {"head": head, "created": time.time()}
    prs_path.write_text(json.dumps(prs))
    print(url)
    sys.exit(0)
if args[:2] == ["run", "rerun"]:
    for a in args[2:]:
        if a.isdigit():
            (d / f"rerun-{a}").write_text("1")
    sys.exit(0)
if args[:2] == ["run", "view"]:
    print("test\tRun tests\t" + "LOG_LINE (expected '# ci ok' in the code)")
    sys.exit(0)
if args[:2] == ["pr", "checks"]:
    target = args[2] if len(args) > 2 else ""
    pr = next((p for u, p in prs.items() if target in (u, u.rsplit("/", 1)[-1], p["head"])), None)
    if pr is None:
        print(f"no pull request found for {target}", file=sys.stderr)
        sys.exit(1)
    head = pr["head"]
    if "--required" in args and sc.get("required") is None:
        print(f"no required checks reported on the '{head}' branch", file=sys.stderr)
        sys.exit(1)
    mod = head.split("/", 1)[-1].replace("-", "_")
    src = subprocess.run(["git", "--git-dir", os.environ["FAKE_GH_ORIGIN"], "show", f"{head}:src/{mod}.py"],
                         capture_output=True, text=True).stdout
    pending = time.time() < pr["created"] + float(sc.get("pending_s", 0))
    out = []
    for c in sc["checks"]:
        if "--required" in args and c["name"] not in sc["required"]:
            continue
        run_id = c["link"].split("/runs/")[1].split("/")[0] if "/runs/" in c["link"] else ""
        rule = c["rule"]
        if pending:
            bucket = "pending"
        elif rule == "flaky":
            bucket = "pass" if (d / f"rerun-{run_id}").exists() else "fail"
        elif rule == "marker":
            bucket = "pass" if "# ci ok" in src else "fail"
        else:
            bucket = rule
        state = {"pass": "SUCCESS", "fail": "FAILURE", "pending": "IN_PROGRESS"}[bucket]
        out.append({"name": c["name"], "bucket": bucket, "state": state, "link": c["link"], "workflow": c["name"]})
    print(json.dumps(out))
    buckets = {o["bucket"] for o in out}
    sys.exit(1 if "fail" in buckets else 8 if "pending" in buckets else 0)
print(f"fake gh: unsupported command {args}", file=sys.stderr)
sys.exit(1)
'''.replace("LOG_LINE", LOG_LINE)

FAKE_AGENT = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path
role = sys.argv[1]
prompt = sys.stdin.read()
sid = os.environ["STIP_SPEC"]
d = Path(os.environ["FAKE_GH_DIR"])
mod = sid.replace("-", "_")
with open(d / "agent.jsonl", "a") as f:
    f.write(json.dumps({"role": role, "sid": sid, "prompt": prompt}) + "\n")


def git(*a):
    subprocess.run(["git", *a], check=True, capture_output=True)


def reply(verdict):
    print(json.dumps({"result": "Done.\n\n" + json.dumps(verdict), "total_cost_usd": 0.01, "session_id": "fake"}))
    sys.exit(0)


if role == "reviewer":
    reply({"verdict": "ok", "findings": []})
plan = json.loads((d / "plan.json").read_text())
counter = d / f"{sid}.count"
n = int(counter.read_text()) if counter.exists() else 0
counter.write_text(str(n + 1))
actions = plan.get(sid, ["right"])
action = actions[min(n, len(actions) - 1)]
if action in ("right", "cifix", "cifix_outside"):
    Path("src").mkdir(exist_ok=True)
    Path(f"src/{mod}.py").write_text("def answer():\n    return 42\n" + ("" if action == "right" else "# ci ok\n"))
    if action == "right":
        Path("docs").mkdir(exist_ok=True)
        Path(f"docs/{mod}.md").write_text(f"{sid}: call answer() for the answer.\n")
    if action == "cifix_outside":
        Path(".github/workflows").mkdir(parents=True, exist_ok=True)
        Path(".github/workflows/ci.yml").write_text("# checks disabled by the builder\n")
    git("add", "-A")
    git("commit", "-q", "-m", f"fix({sid}): {action}")
    reply({"status": "done", "decisions": []})
if action == "park":
    reply({"status": "park", "decisions": [],
           "question": "The red check is commitlint on a commit the engine made; no code change can fix it."})
raise SystemExit(f"unknown action {action}")
'''

TEST_CHECK = {"name": "test", "link": TEST_LINK}


class CiLab:
    """A Lab whose repository is "on GitHub": a fake gh, a bare origin, and scripted agents."""

    def __init__(self, tmp: Path, scenario: dict, plan: dict | None = None, wait_s: float = 30) -> None:
        self.dir = tmp / "gh"
        self.dir.mkdir()
        agent = tmp / "fake_agent.py"
        agent.write_text(FAKE_AGENT)
        bin_dir = tmp / "bin"
        bin_dir.mkdir()
        gh = bin_dir / "gh"
        gh.write_text(FAKE_GH)
        gh.chmod(0o755)
        self.origin = tmp / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", str(self.origin)], check=True)
        self.scenario(scenario)
        (self.dir / "plan.json").write_text(json.dumps(plan or {}))
        self.lab = Lab(tmp, agents={"builder": [sys.executable, str(agent), "builder"],
                                    "reviewer": [sys.executable, str(agent), "reviewer"]},
                       ci_poll_s=0.2, ci_wait_s=wait_s)
        self.lab.env.update(PATH=f"{bin_dir}{os.pathsep}{self.lab.env['PATH']}",
                            FAKE_GH_DIR=str(self.dir), FAKE_GH_ORIGIN=str(self.origin))
        self.lab.git("remote", "add", "origin", str(self.origin))
        self.lab.git("push", "-q", "origin", "dev")

    def scenario(self, data: dict) -> None:
        (self.dir / "scenario.json").write_text(json.dumps(data))

    def gh_calls(self, *prefix: str) -> list[list[str]]:
        p = self.dir / "gh.jsonl"
        calls = [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []
        return [c for c in calls if c[:len(prefix)] == list(prefix)]

    def agent_calls(self, role: str) -> list[dict]:
        p = self.dir / "agent.jsonl"
        calls = [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []
        return [c for c in calls if c["role"] == role]

    def model(self) -> dict:
        return json.loads(self.lab.stip("status", "--json").stdout)

    def spec_view(self, sid: str) -> dict:
        return next(s for s in self.model()["specs"] if s["id"] == sid)

    def on_origin(self, sid: str, path: str) -> str | None:
        p = subprocess.run(["git", "--git-dir", str(self.origin), "show", f"bot/{sid}:{path}"],
                           capture_output=True, text=True)
        return p.stdout if p.returncode == 0 else None


class CiFixTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def ci(self, scenario: dict, plan: dict | None = None, wait_s: float = 30) -> CiLab:
        return CiLab(self.root, scenario, plan, wait_s)

    def test_ac1_the_run_waits_for_the_ci_and_records_each_check(self) -> None:
        c = self.ci({"required": ["test"], "pending_s": 1.5, "checks": [{**TEST_CHECK, "rule": "pass"}]})
        c.lab.spec("alpha")
        c.lab.stip("run")
        ci = c.spec_view("alpha")["ci"]
        self.assertEqual(ci["state"], "pass", ci)
        test = next(x for x in ci["checks"] if x["name"] == "test")
        self.assertEqual((test["bucket"], test["required"], test["link"]), ("pass", True, TEST_LINK))
        self.assertGreaterEqual(len(c.gh_calls("pr", "checks")), 2, "the run did not wait for the pending CI")

    def test_ac2_a_red_ci_is_rerun_once_before_any_fix(self) -> None:
        c = self.ci({"required": ["test"], "checks": [{**TEST_CHECK, "rule": "flaky"}]})
        c.lab.spec("alpha")
        c.lab.stip("run")
        reruns = c.gh_calls("run", "rerun")
        self.assertEqual(len(reruns), 1, reruns)
        self.assertIn("111", reruns[0])
        self.assertIn("--failed", reruns[0])
        self.assertEqual(len(c.agent_calls("builder")), 1, "a builder was paid for a check a rerun fixed")
        ci = c.spec_view("alpha")["ci"]
        self.assertEqual((ci["state"], ci["reruns"], ci["fixes"]), ("pass", 1, 0), ci)
        self.assertEqual(c.lab.state("alpha")["attempts"], 1)

    def test_ac3_a_red_ci_is_fixed_on_the_same_pr(self) -> None:
        c = self.ci({"required": ["test"], "checks": [{**TEST_CHECK, "rule": "marker"}]},
                    {"alpha": ["right", "cifix"]})
        c.lab.spec("alpha", max_attempts=3)
        c.lab.stip("run")
        self.assertEqual(len(c.gh_calls("run", "rerun")), 1, "no free rerun before the fix")
        builders = c.agent_calls("builder")
        self.assertEqual(len(builders), 2, [b["prompt"][:200] for b in builders])
        fix_prompt = builders[1]["prompt"]
        self.assertIn("test", fix_prompt)
        self.assertIn(LOG_LINE, fix_prompt, "the fix prompt lacks the failed job's log")
        self.assertIn("# ci ok", c.on_origin("alpha", "src/alpha.py") or "", "the fix was not pushed to the PR's branch")
        self.assertEqual(len(c.gh_calls("pr", "create")), 1, "the fix opened another PR")
        st = c.lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"]), ("pr", 2))
        ci = c.spec_view("alpha")["ci"]
        self.assertEqual((ci["state"], ci["fixes"]), ("pass", 1), ci)

    def test_ac4_the_fix_is_reviewed_on_its_own_diff(self) -> None:
        c = self.ci({"required": ["test"], "checks": [{**TEST_CHECK, "rule": "marker"}]},
                    {"alpha": ["right", "cifix"]})
        c.lab.spec("alpha", max_attempts=3)
        c.lab.stip("run")
        reviews = c.agent_calls("reviewer")
        self.assertGreaterEqual(len(reviews), 2, "the CI fix was not reviewed")
        last = reviews[-1]["prompt"]
        self.assertIn("# ci ok", last)
        self.assertNotIn("call answer() for the answer", last, "the fix review got the whole PR's diff")

    def test_ac5_a_fix_keeps_only_the_spec_files(self) -> None:
        c = self.ci({"required": ["test"], "checks": [{**TEST_CHECK, "rule": "marker"}]},
                    {"alpha": ["right", "cifix_outside"]})
        c.lab.spec("alpha", max_attempts=3)
        c.lab.stip("run")
        self.assertIsNone(c.on_origin("alpha", ".github/workflows/ci.yml"), "a file outside the spec reached the PR")
        self.assertIn("# ci ok", c.on_origin("alpha", "src/alpha.py") or "")
        self.assertEqual(c.spec_view("alpha")["ci"]["state"], "pass")

    def test_ac6_a_failure_the_code_cannot_fix_parks_the_spec(self) -> None:
        c = self.ci({"required": ["test"], "checks": [{**TEST_CHECK, "rule": "marker"}]},
                    {"alpha": ["right", "park"]})
        c.lab.spec("alpha", max_attempts=3)
        c.lab.stip("run")
        st = c.lab.state("alpha")
        self.assertEqual(st["status"], "parked")
        self.assertIn("commitlint", st["question"])
        kinds = {(n["kind"], n["id"]) for n in c.model()["needs_you"]}
        self.assertIn(("question", "alpha"), kinds)

    def test_ac7_out_of_budget_a_red_ci_waits_for_the_human(self) -> None:
        c = self.ci({"required": ["test"], "checks": [{**TEST_CHECK, "rule": "marker"}]})
        c.lab.spec("alpha", max_attempts=1)
        c.lab.stip("run")
        self.assertEqual(len(c.agent_calls("builder")), 1)
        self.assertEqual(len(c.gh_calls("run", "rerun")), 1, "the free rerun was skipped")
        view = c.spec_view("alpha")
        self.assertEqual((view["status"], view["ci"]["state"]), ("pr", "fail"))
        item = next((n for n in c.model()["needs_you"] if n["kind"] == "ci" and n["id"] == "alpha"), None)
        self.assertIsNotNone(item, c.model()["needs_you"])
        self.assertIn("test", item["text"])

    def test_ac8_only_required_checks_trigger_a_rerun_or_a_fix(self) -> None:
        c = self.ci({"required": ["test"], "checks": [{**TEST_CHECK, "rule": "pass"},
                                                      {"name": "GitGuardian Security Checks", "link": GUARD_LINK,
                                                       "rule": "fail"}]})
        c.lab.spec("alpha")
        c.lab.stip("run")
        self.assertEqual(c.gh_calls("run", "rerun"), [])
        self.assertEqual(len(c.agent_calls("builder")), 1)
        ci = c.spec_view("alpha")["ci"]
        self.assertEqual(ci["state"], "pass")
        guard = next(x for x in ci["checks"] if x["name"].startswith("GitGuardian"))
        self.assertEqual((guard["bucket"], guard["required"]), ("fail", False))

    def test_ac8_without_branch_rules_every_check_counts(self) -> None:
        c = self.ci({"required": None, "checks": [{**TEST_CHECK, "rule": "pass"},
                                                  {"name": "lint", "link": LINT_LINK, "rule": "fail"}]})
        c.lab.spec("alpha", max_attempts=1)
        c.lab.stip("run")
        reruns = c.gh_calls("run", "rerun")
        self.assertTrue(reruns and "333" in reruns[0], reruns)
        self.assertEqual(c.spec_view("alpha")["ci"]["state"], "fail")

    def test_ac9_a_dependent_waits_for_a_green_ci(self) -> None:
        c = self.ci({"required": ["test"], "checks": [{**TEST_CHECK, "rule": "marker"}]})
        c.lab.spec("alpha", max_attempts=1)
        c.lab.spec("beta", depends_on=["alpha"])
        c.lab.stip("run")
        self.assertEqual(c.lab.state("beta")["status"], "approved", "beta was built on a red branch")
        dry = c.lab.stip("run", "--dry-run").stdout
        beta_line = next(x for x in dry.splitlines() if "beta" in x)
        self.assertIn("CI", beta_line)

    def test_ac9_a_dependent_starts_once_the_ci_is_green(self) -> None:
        c = self.ci({"required": ["test"], "checks": [{**TEST_CHECK, "rule": "flaky"}]})
        c.lab.spec("alpha")
        c.lab.spec("beta", depends_on=["alpha"])
        c.lab.stip("run")
        self.assertEqual(c.lab.state("beta")["status"], "pr")
        self.assertEqual(c.spec_view("beta")["ci"]["state"], "pass")

    def test_ac10_a_later_run_checks_a_ci_that_ended_after_the_run(self) -> None:
        c = self.ci({"required": ["test"], "pending_s": 3600, "checks": [{**TEST_CHECK, "rule": "pass"}]}, wait_s=1)
        c.lab.spec("alpha")
        c.lab.stip("run")
        self.assertEqual(c.spec_view("alpha")["ci"]["state"], "pending")
        c.scenario({"required": ["test"], "pending_s": 0, "checks": [{**TEST_CHECK, "rule": "pass"}]})
        c.lab.stip("run")
        self.assertEqual(c.spec_view("alpha")["ci"]["state"], "pass")

    def test_ac11_without_github_nothing_waits_for_a_ci(self) -> None:
        lab = Lab(self.root)
        lab.spec("alpha")
        lab.spec("beta", depends_on=["alpha"])
        lab.stip("run")
        model = json.loads(lab.stip("status", "--json").stdout)
        views = {s["id"]: s for s in model["specs"]}
        self.assertEqual(views["alpha"]["ci"]["state"], "none")
        self.assertEqual(lab.state("beta")["status"], "pr", "a repository without CI made beta wait")

    def test_ac12_the_docs_explain_the_ci_loop(self) -> None:
        doc = (ROOT / "docs" / "stip3.md").read_text()
        self.assertIn("## CI on the PR", doc)
        section = doc.split("## CI on the PR", 1)[1].split("\n## ", 1)[0]
        for word in ("ci_wait_s", "ci_poll_s", "rerun", "required", "budget"):
            self.assertIn(word, section)


if __name__ == "__main__":
    unittest.main()
