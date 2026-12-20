"""Behaviour of the Stip 3 engine (scripts/stip.py), driven by a scripted fake agent."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "scripts" / "stip.py"
FAKE = ROOT / "tests" / "fixtures" / "stip3_fake_agent.py"

spec = importlib.util.spec_from_file_location("stip_engine", ENGINE)
stip = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stip)

GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_NOSYSTEM": "1"}

CONTRACT = """# {sid}: answer

## Why
Callers need the answer to everything, computed in one place.

## Acceptance criteria (EARS)
- AC-1: When a caller asks for the answer, the system shall return 42.

## Builders' latitude
- Decide alone: internal structure.
"""


class Lab:
    """A throwaway repository with a dev branch, Stip set up, and a fake agent."""

    def __init__(self, tmp: Path, **cfg) -> None:
        self.root = tmp / "repo"
        self.root.mkdir()
        self.plan_path = tmp / "plan.json"
        self.plan_path.write_text("{}")
        self.env = {**os.environ, **GIT_ENV, "FAKE_PLAN": str(self.plan_path)}
        self.env.pop("STIP_AGENT", None)
        self.git("init", "-q", "-b", "main")
        self.git("config", "commit.gpgsign", "false")
        (self.root / "README.md").write_text("# lab\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "init")
        self.git("switch", "-q", "-c", "dev")
        subprocess.run([sys.executable, str(ENGINE), "init", "--no-claude"], cwd=self.root, env=self.env,
                       check=True, capture_output=True)
        config = json.loads((self.root / ".stip/config.json").read_text())
        config.update({"acceptance": "python3 {tests}", "check": "", "max_parallel": 3,
                       "agents": {"builder": [sys.executable, str(FAKE), "builder"],
                                  "reviewer": [sys.executable, str(FAKE), "reviewer"]}}, **cfg)
        (self.root / ".stip/config.json").write_text(json.dumps(config, indent=2))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "chore: set up stip")

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.root, env=getattr(self, "env", {**os.environ, **GIT_ENV}),
                              check=True, capture_output=True, text=True).stdout.strip()

    def stip(self, *args: str, check: bool = True, env: dict | None = None) -> subprocess.CompletedProcess:
        p = subprocess.run([sys.executable, str(self.root / ".stip/stip.py"), *args], cwd=self.root,
                           env=env or self.env, capture_output=True, text=True, timeout=120)
        if check and p.returncode != 0:
            raise AssertionError(f"stip {' '.join(args)} failed ({p.returncode}):\n{p.stdout}\n{p.stderr}")
        return p

    def plan(self, **entries) -> None:
        data = json.loads(self.plan_path.read_text())
        data.update(entries)
        self.plan_path.write_text(json.dumps(data))

    def spec(self, sid: str, files=None, depends_on=(), max_attempts=4, approve=True) -> None:
        self.stip("new", sid, "--title", f"answer {sid}")
        d = self.root / ".stip/drafts" / sid
        (d / "contract.md").write_text(CONTRACT.format(sid=sid))
        mod = sid.replace("-", "_")
        (d / "tests" / f"{mod}_test.py").write_text(
            f"import sys\nsys.path.insert(0, 'src')\nimport {mod}\n"
            f"assert {mod}.answer() == 42, {mod}.answer()\nprint('AC-1 ok')\n")
        data = json.loads((d / "spec.json").read_text())
        data.update(files=list(files if files is not None else [f"src/{mod}.py"]),
                    depends_on=list(depends_on), docs=[f"docs/{mod}.md"], max_attempts=max_attempts)
        (d / "spec.json").write_text(json.dumps(data, indent=2))
        if approve:
            self.stip("approve", sid)
            time.sleep(1.1)  # approval order is by timestamp

    def state(self, sid: str) -> dict:
        return json.loads((self.root / ".stip/state" / f"{sid}.json").read_text())

    def calls(self) -> list[dict]:
        p = self.plan_path.with_name("calls.jsonl")
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


class EngineTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def lab(self, **cfg) -> Lab:
        return Lab(self.tmp, **cfg)

    def test_red_then_green_counts_attempts_and_opens_a_local_pr(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.plan(alpha=["wrong", "right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["status"], "pr")
        self.assertTrue(st["proven"])
        self.assertEqual(st["attempts"], 2)
        self.assertEqual([e["acceptance"]["code"] == 0 for e in st["evidence"]], [False, True, True])
        self.assertEqual(st["decisions"][0]["decision"], "answer() returns 42")
        self.assertAlmostEqual(st["cost_usd"], 0.03)
        steps = sorted(p.name for p in (lab.root / ".stip/state/alpha/steps").iterdir())
        self.assertEqual(steps, ["01-build-1", "02-build-2", "03-review"])
        body = (lab.root / st["pr"]).read_text()
        self.assertIn("| answer() returns 42 | the contract asks for it |", body)
        self.assertNotIn("NOT PROVEN", body)
        self.assertIn("2 attempt(s)", body)

    def test_changed_acceptance_tests_are_restored_and_cost_an_attempt(self):
        lab = self.lab()
        lab.spec("alpha")
        original = (lab.root / ".stip/drafts/alpha/tests/alpha_test.py").read_text()
        lab.plan(alpha=["tamper", "right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 2))
        wt = Path(st["worktree"])
        self.assertEqual((wt / "tests/acceptance/alpha/alpha_test.py").read_text(), original)
        self.assertFalse((wt / "tests/acceptance/alpha/extra_test.py").exists())
        log = subprocess.run(["git", "log", "--format=%s"], cwd=wt, capture_output=True, text=True).stdout
        self.assertIn("revert(alpha): restore the approved contract and acceptance tests", log)
        # every commit the engine makes uses a Conventional Commits type, so commitlint passes on the PR
        self.assertIn("chore(alpha): approved contract and acceptance tests", log)
        second_prompt = (lab.root / ".stip/state/alpha/steps/02-build-2/prompt.md").read_text()
        self.assertIn("changed the locked contract", second_prompt)

    def test_exhausted_attempts_open_a_not_proven_pr(self):
        lab = self.lab()
        lab.spec("alpha", max_attempts=2)
        lab.plan(alpha=["wrong"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", False, 2))
        self.assertIn("NOT PROVEN", (lab.root / st["pr"]).read_text())
        self.assertIn("PR NOT PROVEN", lab.stip("status").stdout)

    def test_a_parked_spec_resumes_with_the_answer(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.plan(alpha=["park", "right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["status"], "parked")
        self.assertIn("Recommended: 42", st["question"])
        self.assertIn("question: Return 42 or 43?", lab.stip("status").stdout)
        lab.stip("answer", "alpha", "42, as recommended")
        self.assertEqual(lab.state("alpha")["status"], "resume")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True))
        self.assertTrue(lab.calls()[1]["prompt_has_answer"])

    def test_missing_docs_keep_the_spec_red(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.plan(alpha=["nodocs", "right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["attempts"], 2)
        self.assertEqual(st["evidence"][0]["docs_missing"], ["docs/alpha.md"])
        self.assertIn("These docs were not updated: docs/alpha.md",
                      (lab.root / ".stip/state/alpha/steps/02-build-2/prompt.md").read_text())

    def test_uncommitted_work_and_a_reply_without_json_still_count(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.spec("beta")
        lab.plan(alpha=["dirty"], beta=["nojson"])
        lab.stip("run")
        self.assertTrue(lab.state("alpha")["proven"])
        self.assertTrue(lab.state("beta")["proven"])
        self.assertEqual(lab.state("beta").get("decisions", []), [])

    def test_a_review_fix_that_breaks_the_tests_is_undone(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.plan(alpha=["right", "fixbreak"], **{"review:alpha": "changes"})
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True))
        self.assertFalse(st["review"]["fixed"])
        self.assertIn("undid it", st["review"]["note"])
        events = [h["event"] for h in st["history"]]
        self.assertIn("review changes: 1 medium", events)
        self.assertIn("review fix undone: it broke the checks", events)
        self.assertIn("return 42", (Path(st["worktree"]) / "src/alpha.py").read_text())
        self.assertIn("magic number", (lab.root / st["pr"]).read_text())

    def test_a_good_review_fix_is_kept(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.plan(alpha=["right", "right"], **{"review:alpha": "changes"})
        lab.stip("run")
        self.assertTrue(lab.state("alpha")["review"]["fixed"])

    def test_a_medium_finding_gets_the_fix_round_even_under_an_ok_verdict(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.spec("beta")
        lab.plan(alpha=["right", "right"], beta=["right", "right"],
                 **{"review:alpha": "ok-medium", "review:beta": "ok-low"})
        lab.stip("run")
        self.assertTrue(lab.state("alpha")["review"]["fixed"])
        self.assertFalse(lab.state("beta")["review"]["fixed"])
        self.assertIn("review fix kept", [h["event"] for h in lab.state("alpha")["history"]])
        self.assertIn("review ok: 1 low", [h["event"] for h in lab.state("beta")["history"]])
        self.assertEqual([c["sid"] for c in lab.calls() if c["role"] == "builder"].count("beta"), 1)

    def test_disjoint_specs_run_in_parallel_and_overlapping_ones_wait(self):
        lab = self.lab()
        lab.spec("alpha", files=["src/alpha.py"])
        lab.spec("beta", files=["src/beta.py"])
        lab.spec("gamma", files=["src/alpha.py", "src/gamma.py"])
        lab.plan(delay=1.5)
        dry = lab.stip("run", "--dry-run").stdout
        self.assertIn("Ready now: alpha, beta", dry)
        self.assertIn("gamma: shares files with alpha", dry)
        lab.stip("run")
        builds = {c["sid"]: c for c in lab.calls() if c["role"] == "builder"}
        self.assertLess(builds["beta"]["start"], builds["alpha"]["end"])
        self.assertLess(builds["alpha"]["start"], builds["beta"]["end"])
        self.assertEqual(lab.state("gamma")["status"], "approved")
        self.assertIn("shares files with alpha", lab.stip("status").stdout)

    def test_a_spec_listing_no_files_runs_alone(self):
        lab = self.lab()
        lab.spec("alpha", files=["src/alpha.py"])
        lab.spec("beta", files=[])
        self.assertIn("Ready now: alpha\n", lab.stip("run", "--dry-run").stdout)

    def test_a_dependent_spec_stacks_and_merges_in_order(self):
        lab = self.lab()
        lab.spec("alpha", files=["src/alpha.py"])
        lab.spec("beta", files=["src/beta.py"], depends_on=["alpha"])
        self.assertIn("beta: waits for alpha (approved)", lab.stip("run", "--dry-run").stdout)
        lab.stip("run")
        self.assertEqual(lab.state("beta")["base"], "bot/alpha")
        self.assertTrue(lab.state("beta")["proven"])
        refused = lab.stip("accept", "beta", check=False)
        self.assertEqual(refused.returncode, 1)
        self.assertIn("Merge alpha first", refused.stderr)
        lab.stip("accept", "alpha")
        lab.stip("accept", "beta")
        log = lab.git("log", "--format=%s", "dev")
        self.assertIn("merge(alpha)", log)
        self.assertIn("merge(beta)", log)
        self.assertEqual(lab.state("beta")["base"], "dev")

    def test_a_chain_of_stacked_specs_sharing_files_builds_in_one_run(self):
        lab = self.lab()
        lab.spec("alpha", files=["src/*.py"])
        lab.spec("beta", files=["src/*.py"], depends_on=["alpha"])
        lab.spec("gamma", files=["src/*.py"], depends_on=["beta"])
        lab.stip("run")
        self.assertEqual(lab.state("gamma")["status"], "pr", lab.stip("run", "--dry-run").stdout)
        self.assertEqual(lab.state("gamma")["base"], "bot/beta")

    def test_accept_on_github_uses_the_merge_method_the_repository_allows(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        st["pr"] = "https://github.com/o/lab/pull/1"
        (lab.root / ".stip/state/alpha.json").write_text(json.dumps(st))
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        log = self.tmp / "gh.jsonl"
        gh = bin_dir / "gh"
        gh.write_text(  # a repository like sbx-burner: no merge commits, and a PR already ready for review
            "#!/usr/bin/env python3\nimport json, os, sys\n"
            "open(os.environ['GH_LOG'], 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
            "if sys.argv[1:3] == ['repo', 'view']:\n"
            "    print(json.dumps({'mergeCommitAllowed': False, 'squashMergeAllowed': True, 'rebaseMergeAllowed': True}))\n"
            "if sys.argv[1:3] == ['pr', 'view']:\n"
            "    print(json.dumps({'isDraft': False}))\n")
        gh.chmod(0o755)
        lab.stip("accept", "alpha", env={**lab.env, "PATH": f"{bin_dir}{os.pathsep}{lab.env['PATH']}", "GH_LOG": str(log)})
        calls = [json.loads(x) for x in log.read_text().splitlines()]
        merge = next(c for c in calls if c[:2] == ["pr", "merge"])
        self.assertIn("--squash", merge)
        self.assertNotIn("--merge", merge)
        self.assertEqual([c for c in calls if c[:2] == ["pr", "ready"]], [], "a PR already ready was marked again")
        self.assertEqual(lab.state("alpha")["status"], "merged")

    def fake_gh(self, prs_on=None) -> tuple[dict, Path]:
        """A gh that logs its calls and answers like GitHub. prs_on maps a base branch to its open PR URLs."""
        bin_dir, log = self.tmp / "bin", self.tmp / "gh.jsonl"
        bin_dir.mkdir()
        gh = bin_dir / "gh"
        gh.write_text(
            "#!/usr/bin/env python3\nimport json, os, sys\n"
            "a = sys.argv[1:]\n"
            "open(os.environ['GH_LOG'], 'a').write(json.dumps(a) + '\\n')\n"
            f"prs_on = {json.dumps(prs_on or {})}\n"
            "if a[:2] == ['repo', 'view']:\n"
            "    print(json.dumps({'name': 'lab', 'mergeCommitAllowed': True}))\n"
            "if a[:2] == ['pr', 'view']:\n"
            "    print(json.dumps({'isDraft': True}))\n"
            "if a[:2] == ['pr', 'list']:\n"
            "    print(json.dumps([{'url': u} for u in prs_on.get(a[a.index('--base') + 1], [])]))\n"
            "if a[:2] == ['pr', 'create']:\n"
            "    print('https://github.com/o/lab/pull/' + a[a.index('--head') + 1].split('/')[-1])\n")
        gh.chmod(0o755)
        return {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "GH_LOG": str(log)}, log

    def test_accept_moves_the_prs_stacked_on_a_spec_before_gh_deletes_its_branch(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        st["pr"] = "https://github.com/o/lab/pull/1"
        (lab.root / ".stip/state/alpha.json").write_text(json.dumps(st))
        env, log = self.fake_gh({"bot/alpha": ["https://github.com/o/lab/pull/2"]})
        lab.stip("accept", "alpha", env={**lab.env, **env})
        calls = [json.loads(x) for x in log.read_text().splitlines()]
        moved = ["pr", "edit", "https://github.com/o/lab/pull/2", "--base", st["base"]]
        self.assertIn(moved, calls, "the PR stacked on alpha was left on a branch gh deletes")
        merge = next(i for i, c in enumerate(calls) if c[:2] == ["pr", "merge"])
        self.assertLess(calls.index(moved), merge)
        self.assertEqual(lab.state("alpha")["status"], "merged")

    def test_a_stacked_spec_whose_base_was_merged_opens_its_pr_on_the_base(self):
        lab = self.lab()
        origin = self.tmp / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
        lab.git("remote", "add", "origin", str(origin))
        lab.git("push", "-q", "origin", "main", "dev")
        lab.spec("alpha")
        lab.spec("beta", depends_on=["alpha"])
        lab.plan(alpha=["right"], beta=["merged-below:alpha"])
        env, log = self.fake_gh()
        lab.stip("run", env={**lab.env, **env})
        calls = [json.loads(x) for x in log.read_text().splitlines()]
        create = next(c for c in calls if c[:2] == ["pr", "create"] and "bot/beta" in c)
        self.assertEqual(create[create.index("--base") + 1], "dev", "beta's PR targets the deleted bot/alpha")
        self.assertEqual(lab.state("beta")["base"], "dev")

    def test_a_step_timeout_stops_the_agent_and_its_children(self):
        lab = self.lab(step_timeout_s=3)
        lab.spec("alpha")
        lab.plan(alpha=["hang", "right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["attempts"], st["proven"]), (2, True))
        child = int(lab.plan_path.with_name("alpha.child").read_text())
        with self.assertRaises(ProcessLookupError):
            os.kill(child, 0)
        meta = json.loads((lab.root / ".stip/state/alpha/steps/01-build-1/meta.json").read_text())
        self.assertTrue(meta["timed_out"])

    def test_an_agent_started_by_stip_cannot_run_human_commands(self):
        lab = self.lab()
        lab.spec("alpha", approve=False)
        p = lab.stip("approve", "alpha", check=False, env={**lab.env, "STIP_AGENT": "builder"})
        self.assertEqual(p.returncode, 1)
        self.assertIn("human's command", p.stderr)

    def test_the_human_words_behind_a_decision_are_kept_in_the_history(self):
        lab = self.lab()
        lab.spec("alpha", approve=False)
        lab.stip("approve", "alpha", "--said", "je valide alpha")
        lab.stip("reject", "alpha", "too wide", "--said", "non, trop large")
        hist = lab.state("alpha")["history"]
        self.assertEqual([(h["event"], h.get("said")) for h in hist],
                         [("approved", "je valide alpha"), ("rejected", "non, trop large")])
        lab.spec("beta")
        self.assertNotIn("said", lab.state("beta")["history"][-1])

    def test_init_lets_the_chat_approve_and_keeps_the_other_deny_rules(self):
        lab = self.lab()
        sp = lab.root / ".claude" / "settings.json"
        sp.parent.mkdir(exist_ok=True)
        mine = "Bash(rm -rf /*)"
        sp.write_text(json.dumps({"model": "opus", "permissions": {"allow": ["Bash(ls*)"], "deny": [
            "Bash(*stip.py approve*)", mine, "Bash(*stip.py reject*)", "Bash(*stip.py answer*)"]}}))
        subprocess.run([sys.executable, str(ENGINE), "init"], cwd=lab.root, env=lab.env, check=True,
                       capture_output=True)
        settings = json.loads(sp.read_text())
        deny = settings["permissions"]["deny"]
        self.assertEqual([r for r in deny if "approve" in r or "reject" in r], [])
        self.assertEqual(deny[:2], [mine, "Bash(*stip.py answer*)"])
        for rule in ("Bash(*stip.py accept*)", "Bash(gh pr merge*)", "Edit(**/tests/acceptance/**)"):
            self.assertIn(rule, deny)
        self.assertEqual((settings["model"], settings["permissions"]["allow"]), ("opus", ["Bash(ls*)"]))

    def test_a_claude_agent_is_denied_the_human_commands(self):
        self.claude_agent_settings(isolate=True)

    def test_a_claude_agent_is_denied_the_human_commands_without_isolation(self):
        self.claude_agent_settings(isolate=False)

    OWN_SETTINGS = {"model": "opus", "permissions": {"allow": ["Bash(ls*)"], "deny": ["Bash(rm*)"]}}

    def test_a_claude_agent_with_its_own_settings_is_still_denied_the_human_commands(self):
        self.own_agent_settings(["--settings", json.dumps(self.OWN_SETTINGS)])

    def test_a_claude_agent_with_settings_after_an_equals_sign_is_still_denied(self):
        self.own_agent_settings(["--settings=" + json.dumps(self.OWN_SETTINGS)])

    def test_a_claude_agent_with_a_settings_file_is_still_denied(self):
        self.own_agent_settings(["--settings", "own-settings.json"])

    def own_agent_settings(self, args: list[str]) -> None:
        settings = self.claude_agent_settings(isolate=True, extra=args, own=self.OWN_SETTINGS)
        self.assertEqual((settings["model"], settings["permissions"]["allow"]), ("opus", ["Bash(ls*)"]))
        self.assertIn("Bash(rm*)", settings["permissions"]["deny"])

    def test_a_claude_agent_whose_settings_cannot_be_read_stops_before_it_starts(self):
        lab = self.lab()
        cfg_path = lab.root / ".stip" / "config.json"
        cfg = json.loads(cfg_path.read_text())
        cfg.update(agents={r: ["claude", "-p", "--settings", "missing.json"] for r in ("builder", "reviewer")})
        cfg_path.write_text(json.dumps(cfg, indent=2))
        lab.git("add", "-A")
        lab.git("commit", "-q", "-m", "chore: agents with unreadable settings")
        lab.spec("alpha", max_attempts=1)
        p = lab.stip("run", check=False)
        self.assertIn("missing.json", p.stdout + p.stderr)
        self.assertIn("deny rules", p.stdout + p.stderr)

    def claude_agent_settings(self, isolate: bool, extra: list[str] | None = None, own: dict | None = None) -> dict:
        lab = self.lab()
        bin_dir = lab.root.parent / f"bin-{isolate}"
        bin_dir.mkdir()
        log = bin_dir / "argv.jsonl"
        fake = bin_dir / "claude"
        fake.write_text("#!/usr/bin/env python3\nimport json, os, sys\n"
                        "open(os.environ['FAKE_CLAUDE_LOG'], 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
                        "sys.stdin.read()\n")
        fake.chmod(0o755)
        lab.env.update(PATH=f"{bin_dir}{os.pathsep}{lab.env['PATH']}", FAKE_CLAUDE_LOG=str(log))
        cfg_path = lab.root / ".stip" / "config.json"
        cfg = json.loads(cfg_path.read_text())
        command = ["claude", "-p", *(extra or [])]
        cfg.update(agents={"builder": command, "reviewer": command}, isolate=isolate)
        cfg_path.write_text(json.dumps(cfg, indent=2))
        if own is not None:
            (lab.root / "own-settings.json").write_text(json.dumps(own))
        lab.git("add", "-A")
        lab.git("commit", "-q", "-m", "chore: fake claude agents")
        lab.spec("alpha", max_attempts=1)
        lab.stip("run", check=False)
        argv = json.loads(log.read_text().splitlines()[0])
        self.assertEqual(len([a for a in argv if a.startswith("--settings")]), 1, argv)
        settings = json.loads(argv[argv.index("--settings") + 1])
        self.assertEqual("claudeMdExcludes" in settings, isolate and own is None)
        deny = settings["permissions"]["deny"]
        for word in ("stip.py approve", "stip.py answer", "stip.py reject", "stip.py accept", "gh pr merge"):
            self.assertTrue([r for r in deny if word in r], f"{word}: {deny}")
        return settings

    def test_approval_refuses_template_open_questions_and_tests_that_already_pass(self):
        lab = self.lab()
        lab.stip("new", "raw", "--title", "raw")
        self.assertIn("still holds the template", lab.stip("approve", "raw", check=False).stderr)
        lab.spec("asked", approve=False)
        path = lab.root / ".stip/drafts/asked/spec.json"
        data = json.loads(path.read_text())
        path.write_text(json.dumps({**data, "questions": ["42 or 43?"]}))
        self.assertIn("open questions", lab.stip("approve", "asked", check=False).stderr)
        lab.spec("done", approve=False)
        (lab.root / ".stip/drafts/done/tests/done_test.py").write_text("print('already green')\n")
        self.assertIn("already pass", lab.stip("approve", "done", check=False).stderr)

    def test_a_draft_changed_after_approval_needs_a_new_approval(self):
        lab = self.lab()
        lab.spec("alpha")
        with (lab.root / ".stip/drafts/alpha/contract.md").open("a") as f:
            f.write("\n- AC-2: sneaked in.\n")
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["status"], "changed")
        self.assertIn("approve it again", lab.stip("status").stdout)


class MonitorTest(unittest.TestCase):
    """What the engine records for the monitor, and what the monitor shows."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_a_streaming_agent_leaves_its_live_activity_and_its_cost(self):
        lab = Lab(self.tmp)
        config = json.loads((lab.root / ".stip/config.json").read_text())
        config["agents"]["builder"] = [sys.executable, str(FAKE), "builder", "--stream"]
        (lab.root / ".stip/config.json").write_text(json.dumps(config))
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True))
        self.assertEqual(st["decisions"][0]["decision"], "answer() returns 42")
        self.assertAlmostEqual(st["cost_usd"], 0.02)
        live = json.loads((lab.root / ".stip/state/alpha/live.json").read_text())
        self.assertIsNotNone(live["ended"])
        build = json.loads((lab.root / ".stip/state/alpha/steps/01-build-1/meta.json").read_text())
        self.assertEqual(build["cost_usd"], 0.01)
        beat = json.loads((lab.root / ".stip/state/run.beat").read_text())
        self.assertIsNotNone(beat["ended"])
        self.assertEqual(st["evidence"][-1]["criteria"], {"AC-1": True})
        self.assertEqual(st["criteria"][0]["id"], "AC-1")

    def test_the_snapshot_shows_progress_specs_and_events(self):
        lab = Lab(self.tmp)
        lab.spec("alpha")
        lab.spec("beta", files=["src/beta.py"])
        lab.spec("gamma", files=["src/gamma.py"], depends_on=["beta"])
        lab.plan(beta=["park"])
        lab.stip("run")
        out = lab.stip("tui", "--once", env={**lab.env, "COLUMNS": "160"}).stdout
        self.assertIn("33 % proven", out)
        self.assertIn("criteria 1/3", out)
        for text in ("alpha", "PR", "beta", "parked", "Return 42 or 43?", "gamma", "blocked", "blocked by beta (parked)",
                     "draft pr", "last run ended"):
            self.assertIn(text, out)

    @unittest.skipUnless(os.name == "posix", "needs a pseudo-terminal")
    def test_the_full_screen_monitor_starts_draws_and_quits(self):
        import pty
        import select
        lab = Lab(self.tmp)
        lab.spec("alpha")
        lab.stip("run")
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(lab.root)
            os.environ.update(TERM="xterm-256color", LC_ALL="en_US.UTF-8", LANG="en_US.UTF-8")
            os.execv(sys.executable, [sys.executable, ".stip/stip.py", "tui"])
        import fcntl
        import struct
        import termios
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 110, 0, 0))
        seen, end = b"", time.time() + 3
        while time.time() < end and b"step log" not in seen:
            if select.select([fd], [], [], 0.2)[0]:
                seen += os.read(fd, 65536)
        os.write(fd, b"jq")
        end = time.time() + 5
        while time.time() < end:
            if select.select([fd], [], [], 0.2)[0]:
                try:
                    seen += os.read(fd, 65536)
                except OSError:
                    break
        _, status = os.waitpid(pid, 0)
        self.assertEqual(os.waitstatus_to_exitcode(status), 0)
        text = seen.decode("utf-8", "replace")
        for fragment in ("Project", "alpha", "Events", "step log"):
            self.assertIn(fragment, text)


class DocsTest(unittest.TestCase):
    def test_every_command_is_documented(self):
        doc = (ROOT / "docs" / "stip3.md").read_text()
        source = ENGINE.read_text()
        import re
        commands = re.findall(r'sub\.add_parser\("([a-z-]+)"', source)
        self.assertGreater(len(commands), 8)
        missing = [c for c in commands if not re.search(rf"`[^`]*\b{re.escape(c)}\b[^`]*`", doc)]
        self.assertEqual(missing, [], f"commands missing from docs/stip3.md: {missing}")


class HelpersTest(unittest.TestCase):
    def test_criteria_are_read_from_the_contract_and_the_runner(self):
        text = "## Acceptance criteria\n- AC-1: When x, y.\n- **AC-2** : Si z, alors w.\n- not a criterion\n"
        self.assertEqual([c["id"] for c in stip.contract_criteria(text)], ["AC-1", "AC-2"])
        tap = "ok 1 - AC-1 prints\n    not ok 1 - sub\nnot ok 2 - AC-2 fails\n"
        self.assertEqual(stip.criteria_results(tap, 1, ["AC-1", "AC-2"]), {"AC-1": True, "AC-2": False})
        pytest_out = "tests/a_test.py::test_AC_1_x PASSED\ntests/a_test.py::test_ac_2_y FAILED\n"
        self.assertEqual(stip.criteria_results(pytest_out, 1, []), {"AC-1": True, "AC-2": False})
        self.assertEqual(stip.criteria_results("--- PASS: TestAC3Thing (0.00s)", 0, []), {"AC-3": True})
        self.assertEqual(stip.criteria_results("all good", 0, ["AC-1", "AC-2"]), {"AC-1": True, "AC-2": True})
        self.assertEqual(stip.criteria_results("boom", 1, ["AC-1"]), {})

    def test_activity_names_the_tool_and_its_target(self):
        event = {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Edit", "input": {"file_path": "/w/src/a.js"}}]}}
        self.assertEqual(stip.activity_of(event, Path("/w")), "Edit src/a.js")
        said = {"type": "assistant", "message": {"content": [{"type": "text", "text": "Running the tests now.\nmore"}]}}
        self.assertEqual(stip.activity_of(said, Path("/w")), "says: Running the tests now.")
        self.assertIsNone(stip.activity_of({"type": "user"}, Path("/w")))

    def test_outside_instructions_lists_only_files_above_the_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            top = Path(tmp).resolve()
            repo = top / "work" / "repo"
            (repo / ".claude").mkdir(parents=True)
            (repo / "CLAUDE.md").write_text("repo rules")
            (top / "work" / ".claude").mkdir()
            (top / "work" / ".claude" / "CLAUDE.md").write_text("personal rules")
            (top / "AGENTS.md").write_text("more personal rules")
            found = stip.outside_instructions(repo)
            self.assertIn(str(top / "work" / ".claude" / "CLAUDE.md"), found)
            self.assertIn(str(top / "AGENTS.md"), found)
            self.assertNotIn(str(repo / "CLAUDE.md"), found)


    def test_finding_counts_put_the_most_severe_first(self):
        fs = [{"severity": "low"}, {"severity": "high"}, {"severity": "low"}, {"severity": "nit"}]
        self.assertEqual(stip.finding_counts(fs), "1 high, 2 low, 1 nit")
        self.assertEqual(stip.finding_counts([]), "no finding")

    def test_overlaps(self):
        cases = [(["src/**"], ["src/cli.js"], True), (["src/*.js"], ["src/a/b.js"], True),
                 (["bin/short.js", "src/cli/"], ["src/app.js", "README.md"], False), (["*.md"], ["src/x.js"], True),
                 (["./src/a.js"], ["src/a.js"], True), (["src/cli/"], ["src/client.js"], False), ([], ["a"], True)]
        for a, b, expected in cases:
            self.assertEqual(stip.overlaps(a, b), expected, (a, b))

    def test_last_json_finds_the_closing_object(self):
        text = 'Done.\n```json\n{"status": "done", "decisions": [{"decision": "x", "why": "y"}]}\n```'
        self.assertEqual(stip.last_json(text, "status")["decisions"][0]["why"], "y")
        self.assertIsNone(stip.last_json("no json {here", "status"))
        self.assertEqual(stip.last_json('{"verdict": "ok"} then {"other": 1}', "verdict"), {"verdict": "ok"})


if __name__ == "__main__":
    unittest.main()
