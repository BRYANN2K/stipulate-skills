"""Behaviour of the Stip 3 engine (scripts/stip.py), driven by a scripted fake agent."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import types
import unittest
from unittest import mock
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
        if args[0] == "reject":
            # The fake agent builds in less than a second, and git gives two equal commits of the same second the same id:
            # the next build starts in another second, so that it never shares a commit with the one it replaces.
            time.sleep(1 - time.time() % 1)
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
        self.assertEqual([e["acceptance"]["code"] == 0 for e in st["evidence"]], [False, True])
        self.assertEqual(st["decisions"][0]["decision"], "answer() returns 42")
        self.assertAlmostEqual(st["cost_usd"], 0.03)
        steps = sorted(p.name for p in (lab.root / ".stip/state/alpha/steps").iterdir())
        self.assertEqual(steps, ["01-build-1", "02-build-2", "03-review"])
        body = (lab.root / st["pr"]).read_text()
        self.assertNotIn("NOT PROVEN", body)
        self.assertNotIn("the contract asks for it", body)  # the engine's notes are not the PR's description
        notes = (lab.root / ".stip/state/alpha/notes.md").read_text()
        self.assertIn("| answer() returns 42 | the contract asks for it |", notes)
        self.assertIn("2 attempt(s)", notes)
        self.assertEqual(st["pr_title"], "feat(alpha): answer alpha")

    def test_notes_that_cannot_be_written_are_kept_as_an_error_in_the_state(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        (lab.root / ".stip/state/alpha/notes.md").mkdir(parents=True)  # a directory: the notes cannot be written
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["status"], "pr", "the notes are a record, never a gate")
        self.assertIn("notes.md", st["notes_error"])
        self.assertTrue(any(h["event"].startswith("notes not written") for h in st["history"]), st["history"])

    def test_the_pr_title_defaults_and_marks_a_breaking_change(self):
        e = stip
        self.assertEqual(e.pr_title({"title": "add  the\nanswer"}, "alpha"), "feat(alpha): add the answer")
        self.assertEqual(e.pr_title({"type": "fix", "scope": "api", "breaking": "x", "title": "t"}, "alpha"), "fix(api)!: t")
        self.assertEqual(e.pr_title({"scope": "", "breaking": " "}, "alpha", "from the state"), "feat(alpha): from the state")
        self.assertEqual(e.pr_title_problems({"title": "t"}, "alpha"), [])  # the fields are optional
        self.assertEqual(len(e.pr_title_problems({"type": "feature", "scope": "a b", "title": "t" * 80}, "alpha")), 3)
        self.assertEqual(len(e.pr_title_problems({"scope": "api\n", "title": "t"}, "alpha")), 1)
        self.assertEqual(e.pr_number("https://github.com/o/r/pull/12"), "12")
        self.assertEqual(e.pr_number(".stip/state/alpha/PR.md"), "")

    def test_evidence_from_before_the_docs_were_listed_shows_the_missing_ones(self):
        ev = stip.monitor().evidence_view({"head": "abc", "acceptance": {"cmd": "t", "code": 1, "tail": "x"},
                                     "check": {"cmd": "c", "code": 0, "tail": "y"}, "docs_missing": ["docs/a.md"]})
        self.assertEqual(ev, {"head": "abc", "acceptance": {"cmd": "t", "code": 1},
                              "check": {"cmd": "c", "code": 0}, "docs": [{"path": "docs/a.md", "ok": False}]})

    def test_a_contract_section_is_read_up_to_the_next_heading_and_not_from_a_fence(self):
        e = stip
        text = "# t\n\n```\n## Why\nan example\n```\n\n## Why\nthe reason\n\n### detail\nmore\n\n## Scope\n- one\n"
        self.assertEqual(e.contract_section(text, "Why"), "the reason\n\n### detail\nmore")
        self.assertEqual(e.contract_section(text, "scope"), "- one")
        self.assertEqual(e.contract_section(text, "Risks and rollback"), "")

    def test_a_contract_without_sections_gives_a_body_without_them_and_a_local_stack_names_the_branch(self):
        lab = self.lab()
        lab.spec("alpha", files=["src/alpha.py"])
        lab.spec("beta", files=["src/beta.py"], depends_on=["alpha"])
        lab.stip("run")
        body = (lab.root / lab.state("beta")["pr"]).read_text()
        self.assertIn("## How to test", body)
        self.assertNotIn("## What changes", body)
        self.assertNotIn("## Breaking change", body)
        self.assertIn("Stacked on `bot/alpha`", body)

    def test_a_pr_opened_before_titles_were_kept_merges_under_its_spec_title(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        del st["pr_title"]
        (lab.root / ".stip/state/alpha.json").write_text(json.dumps(st))
        lab.stip("accept", "alpha")
        self.assertEqual(lab.git("log", "-1", "--format=%s", "dev"), "feat(alpha): answer alpha")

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
        self.assertIn("magic number", (lab.root / ".stip/state/alpha/notes.md").read_text())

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
        lab.plan(meet=["alpha", "beta"])
        dry = lab.stip("run", "--dry-run").stdout
        self.assertIn("Ready now: alpha, beta", dry)
        self.assertIn("gamma: shares files with alpha", dry)
        lab.stip("run")
        builds = {c["sid"]: c for c in lab.calls() if c["role"] == "builder"}
        self.assertIs(builds["alpha"].get("met"), True, builds)  # each waited until the other was running too
        self.assertIs(builds["beta"].get("met"), True, builds)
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
        self.assertIn("feat(alpha): answer alpha", log)
        self.assertIn("feat(beta): answer beta", log)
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
            "    print('https://github.com/o/lab/pull/' + a[a.index('--head') + 1].split('/')[-1])\n"
            "if a[:2] == ['pr', 'checks']:\n"
            "    sys.exit('no checks reported on this branch')\n")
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
        lab = self.lab(ci_poll_s=0.1, ci_wait_s=0.3)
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

    def test_init_sets_up_a_new_repository_before_its_first_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q", "-b", "trunk", tmp], check=True)
            p = subprocess.run([sys.executable, str(ENGINE), "init"], cwd=tmp, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertEqual(json.loads((Path(tmp) / ".stip" / "config.json").read_text())["base"], "trunk")
            self.assertTrue((Path(tmp) / ".claude" / "settings.json").is_file())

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
        for word in ("stip.py approve", "stip.py answer", "stip.py reject", "stip.py accept", "gh pr merge",
                     "stip.py comment", "stip.py revise"):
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


class ReviseTest(unittest.TestCase):
    """Comments on a draft and its revision by the define agent (here the builder: no agents.define)."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.lab = Lab(Path(self._tmp.name))
        self.lab.spec("alpha", approve=False)
        self.draft = self.lab.root / ".stip/drafts/alpha"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def view(self) -> dict:
        model = json.loads(self.lab.stip("status", "--json").stdout)
        return next(x for x in model["drafts"] + model["specs"] if x["id"] == "alpha")

    def states(self) -> list[tuple[str, str]]:
        return [(c["id"], c["state"]) for c in self.view()["comments"]]

    def test_delete_removes_an_open_comment_and_ids_are_never_reused(self):
        lab = self.lab
        lab.stip("comment", "alpha", "--line", "4", "one")
        lab.stip("comment", "alpha", "--line", "7", "two")
        lab.stip("comment", "alpha", "--delete", "c1")
        lab.stip("comment", "alpha", "--line", "1", "three")
        self.assertEqual(self.states(), [("c2", "open"), ("c3", "open")])
        self.assertEqual(lab.stip("comment", "alpha", "--delete", "c1", check=False).returncode, 1)
        self.assertEqual(lab.stip("comment", "alpha", "--line", "4", check=False).returncode, 1)
        self.assertEqual(lab.stip("comment", "alpha", "--line", "4", "  ", check=False).returncode, 1)
        self.assertEqual(lab.stip("comment", "nope", "--line", "1", "x", check=False).returncode, 1)
        lab.stip("revise", "alpha")
        p = lab.stip("comment", "alpha", "--delete", "c2", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertEqual(self.states(), [("c2", "applied"), ("c3", "applied")])

    def test_without_agents_define_the_builder_revises(self):
        self.lab.stip("comment", "alpha", "--line", "7", "one")
        self.lab.stip("revise", "alpha")
        self.assertIn("AC-9", (self.draft / "contract.md").read_text())
        v = self.view()
        self.assertEqual(v["comments"][0]["outcome"], "did c1")
        self.assertEqual((v["revision"]["n"], v["revision"]["comments"]), (1, ["c1"]))
        self.assertIn("tests/extra_test.py", v["revision"]["files"])
        step = self.lab.root / ".stip/state/alpha/steps/01-revise"
        self.assertIn("one", (step / "prompt.md").read_text())

    def test_an_answer_nobody_can_read_keeps_the_draft_and_the_revision_before_it(self):
        lab = self.lab
        original = (self.draft / "contract.md").read_text()
        lab.stip("comment", "alpha", "--line", "7", "one")
        lab.stip("revise", "alpha")
        revised = (self.draft / "contract.md").read_text()
        lab.stip("comment", "alpha", "--line", "4", "two")
        lab.plan(**{"define:alpha": "nojson"})
        p = lab.stip("revise", "alpha", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("no answer", p.stderr)
        self.assertEqual((self.draft / "contract.md").read_text(), revised)
        self.assertEqual(sorted(x.name for x in (self.draft / "tests").iterdir()), ["alpha_test.py", "extra_test.py"])
        self.assertEqual(self.states(), [("c1", "applied"), ("c2", "open")])
        self.assertEqual(self.view()["revision"]["n"], 1)
        lab.stip("revise", "alpha", "--undo")
        self.assertEqual((self.draft / "contract.md").read_text(), original)
        self.assertEqual(self.states(), [("c1", "open"), ("c2", "open")])

    def test_undo_goes_back_one_revision_only(self):
        lab = self.lab
        lab.stip("comment", "alpha", "--line", "7", "one")
        lab.stip("revise", "alpha")
        revised = (self.draft / "contract.md").read_text()
        lab.stip("comment", "alpha", "--line", "4", "two")
        lab.stip("revise", "alpha")
        self.assertEqual(self.view()["revision"]["n"], 2)
        self.assertEqual(self.view()["revision"]["changes"], 1)
        lab.stip("revise", "alpha", "--undo")
        self.assertEqual((self.draft / "contract.md").read_text(), revised)
        self.assertEqual(self.states(), [("c1", "applied"), ("c2", "open")])
        self.assertIsNone(self.view()["revision"])
        self.assertEqual(lab.stip("revise", "alpha", "--undo", check=False).returncode, 1)
        lab.stip("revise", "alpha")
        self.assertEqual(self.view()["revision"]["n"], 2)

    def test_outside_the_draft_clean_files_are_restored_and_the_humans_work_is_left(self):
        lab = self.lab
        (lab.root / "wip.txt").write_text("my work in progress\n")
        lab.stip("comment", "alpha", "--line", "7", "one")
        lab.plan(**{"define:alpha": "outside"})
        p = lab.stip("revise", "alpha")
        self.assertEqual((lab.root / "README.md").read_text(), "# lab\n")
        self.assertFalse((lab.root / "new.txt").exists())
        self.assertEqual(lab.git("status", "--porcelain"), "?? wip.txt")
        self.assertEqual((lab.root / "wip.txt").read_text(), "the agent's words\n")
        for name in ("README.md", "new.txt", "wip.txt"):
            self.assertIn(name, p.stdout + p.stderr)
        self.assertEqual(self.view()["revision"]["n"], 1)
        kept = lab.root / ".stip/state/alpha/steps/01-revise/outside"  # nothing the engine removes is lost
        self.assertEqual((kept / "README.md").read_text(), "# rewritten by the agent\n")
        self.assertEqual((kept / "new.txt").read_text(), "new\n")
        self.assertFalse((kept / "wip.txt").exists())
        self.assertIn(".stip/state/alpha/steps/01-revise/outside", p.stdout)
        self.assertEqual(lab.git("status", "--porcelain"), "?? wip.txt")

    def slow_revision(self) -> subprocess.Popen:
        """Start `revise alpha` with a define agent that works until define.go appears."""
        lab = self.lab
        lab.plan(**{"define:alpha": "wait"})
        p = subprocess.Popen([sys.executable, str(lab.root / ".stip/stip.py"), "revise", "alpha"], cwd=lab.root,
                             env=lab.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (p.poll() is None and p.kill(), p.wait(), p.stdout.close(), p.stderr.close()))
        started, deadline = lab.plan_path.with_name("define.started"), time.time() + 30
        while not started.exists():
            self.assertIsNone(p.poll(), "revise ended before its agent started")
            self.assertLess(time.time(), deadline, "the define agent never started")
            time.sleep(0.05)
        return p

    def end_revision(self, p: subprocess.Popen) -> str:
        self.lab.plan_path.with_name("define.go").write_text("")
        out, err = p.communicate(timeout=60)
        self.assertEqual(p.returncode, 0, out + err)
        return out

    def test_a_comment_added_while_a_revision_runs_is_kept_open(self):
        lab = self.lab
        lab.stip("comment", "alpha", "--line", "7", "one")
        p = self.slow_revision()
        lab.stip("comment", "alpha", "--line", "4", "two")
        self.end_revision(p)
        self.assertEqual(self.states(), [("c1", "applied"), ("c2", "open")])
        v = self.view()
        self.assertEqual(v["revision"]["comments"], ["c1"])
        self.assertEqual((v["comments"][1]["text"], v["comments"][1]["outcome"]), ("two", ""))
        lab.stip("comment", "alpha", "--line", "1", "three")
        self.assertEqual(self.states()[-1], ("c3", "open"))

    def test_while_a_revision_runs_a_second_one_an_undo_and_a_delete_are_refused(self):
        lab = self.lab
        lab.stip("comment", "alpha", "--line", "7", "one")
        lab.stip("revise", "alpha")
        lab.stip("comment", "alpha", "--line", "4", "two")
        p = self.slow_revision()
        for args in (("revise", "alpha"), ("revise", "alpha", "--undo"), ("comment", "alpha", "--delete", "c2")):
            r = lab.stip(*args, check=False)
            self.assertEqual(r.returncode, 1, args)
            self.assertIn("is running", r.stderr, args)
        self.end_revision(p)
        self.assertEqual(self.states(), [("c1", "applied"), ("c2", "applied")])
        self.assertEqual(self.view()["revision"]["n"], 2)
        self.assertEqual(len(list((lab.root / ".stip/state/alpha/steps").iterdir())), 2)  # the refused one started no agent
        lab.stip("revise", "alpha", "--undo")
        self.assertEqual(self.states(), [("c1", "applied"), ("c2", "open")])

    def test_undoing_the_revision_of_an_approved_spec_brings_its_approval_back(self):
        lab = self.lab
        lab.stip("approve", "alpha")
        lab.stip("comment", "alpha", "--line", "7", "one")
        self.assertIn("approve alpha again", lab.stip("revise", "alpha").stdout)
        self.assertEqual(self.view()["status"], "changed")
        lab.stip("revise", "alpha", "--undo")
        self.assertEqual(self.view()["status"], "approved")
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["status"], "pr")
        p = lab.stip("revise", "alpha", "--undo", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("locked", p.stderr)

    def test_revise_waits_for_a_run_to_end(self):
        self.lab.stip("comment", "alpha", "--line", "7", "one")
        (self.lab.root / ".stip/run.lock").write_text(str(os.getpid()))
        p = self.lab.stip("revise", "alpha", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("run", p.stderr)
        self.assertEqual(self.states(), [("c1", "open")])


# `stip.py run` where the first heartbeat and the end of the run meet: each waits, a second at most, for
# the other to be about to put its run.beat in place.
RUN_ENDING_ON_A_BEAT = """
import importlib.util, os, sys, threading
spec = importlib.util.spec_from_file_location("stip_engine", sys.argv.pop(1))
stip = importlib.util.module_from_spec(spec); spec.loader.exec_module(stip)
replace, ending, beaten = os.replace, threading.Event(), threading.Event()
def meet(src, dst):
    if not str(dst).endswith("run.beat"):
        return replace(src, dst)
    if threading.current_thread() is threading.main_thread():
        ending.set()
        beaten.wait(1)
        return replace(src, dst)
    ending.wait(1)
    try:
        return replace(src, dst)
    finally:
        beaten.set()
os.replace = meet
stip.main()
"""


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

    def test_a_run_that_ends_during_a_heartbeat_still_ends_well(self):
        lab = Lab(self.tmp)  # nothing to build: the run ends right after its first beat
        p = subprocess.run([sys.executable, "-c", RUN_ENDING_ON_A_BEAT, str(lab.root / ".stip/stip.py"), "run"],
                           cwd=lab.root, env=lab.env, capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        self.assertIsNotNone(json.loads((lab.root / ".stip/state/run.beat").read_text())["ended"])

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


CI_GH = r'''#!/usr/bin/env python3
"""A gh for the CI tests: checks come from ci.json, `marker` checks turn green once the PR's branch holds `# ci ok`."""
import json, os, subprocess, sys
from pathlib import Path
d, a = Path(os.environ["CI_GH_DIR"]), sys.argv[1:]
with open(d / "gh.jsonl", "a") as f:
    f.write(json.dumps(a) + "\n")
sc = json.loads((d / "ci.json").read_text())
if a[:2] == ["repo", "view"]:
    print(json.dumps({"name": "lab"}))
elif a[:2] == ["pr", "create"]:
    print("https://github.com/o/lab/pull/" + a[a.index("--head") + 1])
elif a[:2] == ["run", "view"] and "--json" in a:  # the commit a run tested: the old one for the first `stale_reads`
    git = lambda *x: subprocess.run(["git", "--git-dir", str(d / "origin.git"), *x], capture_output=True, text=True).stdout
    sha = git("for-each-ref", "--count=1", "--format=%(objectname)", "refs/heads/bot").strip()
    seen = d / "stale.count"
    n = int(seen.read_text()) if seen.exists() else 0
    if "# ci ok" in git("grep", "-h", "ci ok", sha, "--", "src") and n < int(sc.get("stale_reads", 0)):
        seen.write_text(str(n + 1))
        sha = git("rev-parse", sha + "^").strip()
    print(json.dumps({"headSha": sha}))
elif a[:2] == ["run", "view"]:
    print("the log of the failed job")
elif a[:2] == ["run", "rerun"]:
    sys.exit(int(sc.get("rerun_exit", 0)))
elif a[:1] == ["api"]:  # what GitHub says of a job: `jobs` maps a job id to its answer
    job = (sc.get("jobs") or {}).get(a[1].rsplit("/", 1)[-1])
    if job is None:
        sys.exit("gh: Not Found (HTTP 404)")
    print(json.dumps(job))
elif a[:2] == ["pr", "checks"]:
    if sc.get("broken"):
        sys.exit("unknown flag: --json")
    if not sc["checks"]:
        sys.exit("no checks reported on this branch")
    if "--required" in a and sc.get("required") is None:
        sys.exit("no required checks reported on this branch")
    head = a[2].split("/pull/")[1]
    mod = head.split("/")[1].replace("-", "_")
    src = subprocess.run(["git", "--git-dir", str(d / "origin.git"), "show", f"{head}:src/{mod}.py"],
                         capture_output=True, text=True).stdout
    seen = d / "stale.count"  # GitHub still lists the old commit's red result for the first `stale_reads`
    stale = (int(seen.read_text()) if seen.exists() else 0) < int(sc.get("stale_reads", 0))
    out = [{"name": c["name"], "link": c.get("link", ""), "workflow": "ci", "state": "",
            "bucket": ("pass" if "# ci ok" in src and not stale else "fail") if c["bucket"] == "marker" else c["bucket"]}
           for c in sc["checks"] if "--required" not in a or c["name"] in sc["required"]]
    print(json.dumps(out))
    sys.exit(1 if any(c["bucket"] == "fail" for c in out) else 0)
else:
    sys.exit(f"fake gh: unsupported {a}")
'''

RED = {"name": "test", "bucket": "marker", "link": "https://github.com/o/lab/actions/runs/7/job/8"}
# What GitHub answered on 2026-12-22 for a job it never gave a machine.
NEVER = {"status": "completed", "conclusion": "cancelled", "runner_id": 0, "runner_name": "", "steps": []}


class CiTest(unittest.TestCase):
    """The PR's CI, with a fake gh and a bare origin."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.gh_dir = self.tmp / "gh"
        (self.gh_dir / "bin").mkdir(parents=True)
        gh = self.gh_dir / "bin" / "gh"
        gh.write_text(CI_GH)
        gh.chmod(0o755)
        subprocess.run(["git", "init", "-q", "--bare", str(self.gh_dir / "origin.git")], check=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def lab(self, checks: list, required=("test",), wait_s: float = 20, **scenario) -> Lab:
        self.scenario(checks, required, **scenario)
        lab = Lab(self.tmp, ci_poll_s=0.1, ci_wait_s=wait_s)
        lab.env.update(PATH=f"{self.gh_dir / 'bin'}{os.pathsep}{lab.env['PATH']}", CI_GH_DIR=str(self.gh_dir))
        lab.git("remote", "add", "origin", str(self.gh_dir / "origin.git"))
        lab.git("push", "-q", "origin", "dev")
        return lab

    def scenario(self, checks: list, required=("test",), **more) -> None:
        (self.gh_dir / "ci.json").write_text(json.dumps(
            {"checks": checks, "required": None if required is None else list(required), **more}))

    def gh_calls(self, *prefix: str) -> list[list[str]]:
        calls = [json.loads(x) for x in (self.gh_dir / "gh.jsonl").read_text().splitlines()]
        return [c for c in calls if c[:len(prefix)] == list(prefix)]

    def on_origin(self, sid: str, path: str) -> str:
        return subprocess.run(["git", "--git-dir", str(self.gh_dir / "origin.git"), "show", f"bot/{sid}:{path}"],
                              capture_output=True, text=True).stdout

    def test_checks_with_the_same_name_merge_into_the_worst_result(self):
        listed = [{"name": "test", "bucket": "pass", "link": "https://github.com/o/r/actions/runs/1/job/2"},
                  {"name": "test", "bucket": "fail", "link": "https://github.com/o/r/actions/runs/3/job/4"},
                  {"name": "lint", "bucket": "fail", "link": "https://github.com/o/r/actions/runs/5/job/6"},
                  {"name": "scan", "bucket": "pending", "link": "https://scan.example.invalid/"}]
        checks, runs = stip.merge_checks(listed, {"test"})
        by_name = {c["name"]: c for c in checks}
        self.assertEqual((by_name["test"]["bucket"], by_name["test"]["required"]), ("fail", True))
        self.assertTrue(by_name["test"]["link"].endswith("/runs/3/job/4"))
        self.assertEqual(runs, ["3"], "only the red required run is rerun")
        self.assertEqual(stip.checks_state({"checks": checks, "counted": "required"}), "fail")
        self.assertEqual(stip.checks_state({"checks": checks, "counted": "all"}), "pending")
        self.assertEqual(stip.merge_checks(listed, set())[1], ["3", "5"], "without rules every red run counts")

    def test_a_green_ci_read_again_keeps_the_time_it_was_first_seen_passing(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = []
            s = types.SimpleNamespace(cfg={"ci_poll_s": 0.05, "ci_wait_s": 0.2}, state_path=lambda sid: Path(tmp) / f"{sid}.json",
                                      save=lambda sid, st, event: saved.append(event), write=lambda sid, st: None)
            st = {"id": "alpha", "pr": "https://github.com/o/lab/pull/1",
                  "ci": {"state": "pending", "checks": [], "at": None}}
            green = {"checks": [{"name": "test", "bucket": "pass", "required": True, "link": ""}], "counted": "required"}
            with mock.patch.object(stip, "read_ci", lambda s, pr: json.loads(json.dumps(green))):
                self.assertEqual(stip.wait_ci(s, "alpha", st), "pass")
                self.assertTrue(st["ci"]["at"], "the first green reading is timed")
                st["ci"]["at"] = "2026-12-20T10:40:00"
                self.assertEqual(stip.wait_ci(s, "alpha", st), "pass")
                self.assertEqual(st["ci"]["at"], "2026-12-20T10:40:00", "a later reading moved the time the CI passed")
                st["ci"]["state"] = "pending"  # a pushed fix: the next green is a new one
                self.assertEqual(stip.wait_ci(s, "alpha", st), "pass")
                self.assertNotEqual(st["ci"]["at"], "2026-12-20T10:40:00")
            self.assertEqual(len(saved), 2, "a reading that changed nothing wrote an event")

    def test_only_the_spec_files_and_docs_are_owned(self):
        owned = ["src/alpha.py", "docs/", "pkg/*.go", "./lib"]
        for path in ("src/alpha.py", "docs/a/b.md", "pkg/x.go", "lib/x.py"):
            self.assertTrue(stip.owned_by(owned, path), path)
        for path in (".github/workflows/ci.yml", "src/alpha.py.bak", "src/beta.py", "library/x.py"):
            self.assertFalse(stip.owned_by(owned, path), path)

    def test_a_pr_without_any_check_has_no_ci_and_blocks_nobody(self):
        lab = self.lab([], wait_s=0.4)
        lab.spec("alpha")
        lab.spec("beta", depends_on=["alpha"])
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["ci"]["state"], "none")
        self.assertEqual(lab.state("beta")["status"], "pr")

    def test_a_gh_that_cannot_list_checks_leaves_the_ci_pending_with_the_reason(self):
        lab = self.lab([RED], wait_s=0.4, broken=True)
        lab.spec("alpha")
        lab.spec("beta", depends_on=["alpha"])
        lab.stip("run")
        ci = lab.state("alpha")["ci"]
        self.assertEqual(ci["state"], "pending")
        self.assertIn("unknown flag", ci["error"])
        self.assertEqual(lab.state("alpha")["status"], "pr")
        self.assertEqual(lab.state("beta")["status"], "approved", "beta started on a CI nobody read")
        self.assertEqual(self.gh_calls("run"), [])

    def test_a_fix_that_breaks_the_acceptance_tests_is_undone_and_costs_an_attempt(self):
        lab = self.lab([RED])
        lab.spec("alpha", max_attempts=3)
        lab.plan(alpha=["right", "cifix-break", "cifix"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], st["ci"]["state"], st["ci"]["fixes"]), ("pr", 3, "pass", 1))
        self.assertIn("return 42", self.on_origin("alpha", "src/alpha.py"))
        fixes = [c for c in lab.calls() if c["role"] == "builder" and c["ci_fix"]]
        self.assertEqual([c["undone"] for c in fixes], [False, True], "the second fix was not told why the first was undone")
        self.assertTrue(all(e["acceptance"]["code"] == 0 for e in st["evidence"][-2:]), "red evidence of an undone fix was kept")

    def test_a_fix_with_a_medium_finding_is_undone_and_never_pushed(self):
        lab = self.lab([RED])
        lab.spec("alpha", max_attempts=2)
        lab.plan(alpha=["right", "cifix"], **{"ci-review:alpha": "changes"})
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], st["ci"]["state"], st["ci"]["fixes"]), ("pr", 2, "fail", 0))
        self.assertNotIn("# ci ok", self.on_origin("alpha", "src/alpha.py"))
        self.assertNotIn("# ci ok", (Path(st["worktree"]) / "src/alpha.py").read_text())
        self.assertEqual(st["review"]["verdict"], "ok", "the PR's own review was replaced by the fix's review")
        notes = (lab.root / ".stip/state/alpha/notes.md").read_text()
        self.assertIn("2 attempt(s)", notes, "the notes still count the attempts as the PR was opened")
        self.assertIn("## CI fix", notes)
        self.assertIn("Attempt 2: undone", notes)

    def test_a_fix_that_only_touches_other_files_changes_nothing_and_is_undone(self):
        lab = self.lab([RED])
        lab.spec("alpha", max_attempts=2)
        lab.plan(alpha=["right", "cifix-outside-only"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["attempts"], st["ci"]["state"], st["ci"]["fixes"]), (2, "fail", 0))
        self.assertEqual(self.on_origin("alpha", "lint.cfg"), "")
        self.assertIn("lint.cfg", lab.git("ls-tree", "-r", "--name-only", "refs/stip/swept/alpha"), "the undone fix is nowhere")
        self.assertFalse((Path(st["worktree"]) / "lint.cfg").exists())
        self.assertEqual(len([c for c in lab.calls() if c["role"] == "reviewer"]), 1, "an empty fix was reviewed")

    def test_an_answer_to_a_parked_ci_fix_resumes_the_fix_on_the_same_pr(self):
        lab = self.lab([RED])
        lab.spec("alpha", max_attempts=3)
        lab.plan(alpha=["right", "cipark", "cifix"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["ci"]["state"]), ("parked", "fail"))
        self.assertNotIn("half a fix", (Path(st["worktree"]) / "src/alpha.py").read_text())
        lab.stip("answer", "alpha", "The secret is set now.")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], st["ci"]["state"]), ("pr", 3, "pass"))
        self.assertTrue(st["pr"].startswith("https://"), st["pr"])
        self.assertEqual(len(self.gh_calls("pr", "create")), 1, "the resumed spec opened a second PR")
        last = [c for c in lab.calls() if c["role"] == "builder"][-1]
        self.assertTrue(last["ci_fix"])
        self.assertEqual(len(self.gh_calls("run", "rerun")), 1, "the same commit was rerun twice")

    def test_the_answer_to_a_parked_ci_fix_waits_until_a_builder_gets_it(self):
        lab = self.lab([RED], wait_s=2)
        lab.spec("alpha")
        lab.plan(alpha=["right", "cipark", "cifix"])
        lab.stip("run")
        lab.stip("answer", "alpha", "The secret is set now.")
        self.scenario([{**RED, "bucket": "pending"}])
        lab.stip("run")  # it stops before any fix: the checks still run
        self.assertEqual((lab.state("alpha")["status"], lab.state("alpha")["attempts"]), ("pr", 2))
        self.scenario([RED])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["attempts"], st["ci"]["state"]), (3, "pass"))
        fix = [c for c in lab.calls() if c["role"] == "builder"][-1]
        self.assertTrue(fix["ci_fix"] and fix["prompt_has_answer"], fix)
        self.assertNotIn("answered", st["ci"], "a later red CI has nothing to do with this answer")

    def test_a_red_ci_the_human_fixed_is_read_green_by_the_next_run(self):
        lab = self.lab([RED])
        lab.spec("alpha", max_attempts=1)
        lab.spec("beta", depends_on=["alpha"])
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["ci"]["state"], lab.state("beta")["status"]), ("fail", "approved"))
        self.assertIn("blocked by the CI of alpha (fail, budget spent)", lab.stip("run", "--dry-run").stdout)
        self.scenario([{**RED, "bucket": "pass"}])
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["ci"]["state"], lab.state("beta")["status"]), ("pass", "pr"))
        self.assertEqual(lab.state("alpha")["attempts"], 1)

    def test_a_check_without_a_run_link_goes_straight_to_the_fix(self):
        lab = self.lab([{**RED, "link": "https://ci.example.invalid/build/1"}])
        lab.spec("alpha", max_attempts=2)
        lab.plan(alpha=["right", "cifix"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(self.gh_calls("run"), [])
        self.assertEqual((st["ci"]["state"], st["ci"]["reruns"], st["ci"]["fixes"]), ("pass", 0, 1))

    def test_the_old_commits_red_result_read_after_a_push_costs_no_rerun_and_no_fix(self):
        lab = self.lab([RED], stale_reads=2)
        lab.spec("alpha", max_attempts=3)
        lab.plan(alpha=["right", "cifix"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(len(self.gh_calls("run", "rerun")), 1, "the free rerun went to the previous commit's run")
        self.assertEqual((st["attempts"], st["ci"]["state"], st["ci"]["reruns"], st["ci"]["fixes"]), (2, "pass", 1, 1))

    def test_a_result_that_stays_the_old_commits_is_left_pending_for_a_later_run(self):
        lab = self.lab([RED], wait_s=0.6, stale_reads=10 ** 6)
        lab.spec("alpha", max_attempts=3)
        lab.plan(alpha=["right", "cifix"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(len(self.gh_calls("run", "rerun")), 1)
        self.assertEqual((st["status"], st["attempts"], st["ci"]["state"], st["ci"]["fixes"]), ("pr", 2, "pending", 1))

    def test_a_job_never_started_only_when_github_says_it_had_no_runner_and_no_step(self):
        link, calls = RED["link"], []

        def gh(answer, code: int = 0):
            def fake(cmd, cwd, **kw):
                calls.append(cmd)
                return stip.Result(code, answer if isinstance(answer, str) else json.dumps(answer), "", False, 0.0)
            return mock.patch.object(stip, "run", fake)

        s = types.SimpleNamespace(root=self.tmp)
        with gh(NEVER):
            self.assertTrue(stip.never_started(s, link))
        self.assertEqual(calls, [["gh", "api", "repos/o/lab/actions/jobs/8"]])
        # The contract reads the runner and the steps, not the conclusion: narrowing it to `cancelled` is the tech lead's call.
        for conclusion in ("failure", None):
            with gh({**NEVER, "conclusion": conclusion}):
                self.assertTrue(stip.never_started(s, link), f"the conclusion {conclusion!r} was read")
        ran = [{**NEVER, "conclusion": "failure", "runner_id": 7, "runner_name": "GitHub Actions 7"},
               {**NEVER, "steps": [{"name": "Set up job", "conclusion": "failure"}]},
               {**NEVER, "status": "queued", "conclusion": None}]
        unread = [{"message": "Not Found"}, {"status": "completed"}, {"status": "completed", "runner_name": ""},
                  [NEVER], "gh: HTTP 502", ""]
        for answer in ran + unread:
            with gh(answer):
                self.assertFalse(stip.never_started(s, link), answer)
        with gh(NEVER, code=1):
            self.assertFalse(stip.never_started(s, link), "an answer gh failed on was trusted")
        calls.clear()
        with gh(NEVER):
            for no_job in ("https://github.com/o/lab/actions/runs/7", "https://ci.example.invalid/build/1", ""):
                self.assertFalse(stip.never_started(s, no_job), no_job)
        self.assertEqual(calls, [], "a link that names no job was asked to GitHub")

    def test_a_reading_sets_aside_the_counted_checks_that_never_started(self):
        job = lambda run, n: f"https://github.com/o/lab/actions/runs/{run}/job/{n}"
        listed = [{"name": "test", "bucket": "fail", "link": job(1, 10)},     # ran and failed, for the push
                  {"name": "test", "bucket": "cancel", "link": job(2, 20)},   # never started, for the pull request
                  {"name": "lint", "bucket": "cancel", "link": job(3, 30)},   # never started
                  {"name": "docs", "bucket": "pass", "link": job(3, 31)},
                  {"name": "mac", "bucket": "cancel", "link": job(4, 40)},    # never started, in a run that is not over
                  {"name": "win", "bucket": "pending", "link": job(4, 41)},
                  {"name": "scan", "bucket": "cancel", "link": job(5, 50)}]   # not required: nobody asks about it
        required, asked = {"test", "lint", "docs", "mac"}, []

        def checks(s, pr, required_only):
            return [dict(c) for c in listed if not required_only or c["name"] in required], ""

        def never(s, link):
            asked.append(link)
            return link in {job(2, 20), job(3, 30), job(4, 40)}

        with mock.patch.object(stip, "gh_checks", lambda s, pr, required: checks(s, pr, required)), \
                mock.patch.object(stip, "never_started", never):
            ci = stip.read_ci(None, "https://github.com/o/lab/pull/1")
        self.assertEqual({c["name"]: c["bucket"] for c in ci["checks"]},
                         {"test": "fail", "lint": "pending", "docs": "pass", "mac": "pending", "win": "pending",
                          "scan": "cancel"})
        self.assertEqual(ci["no_machine"], ["lint", "mac"])
        self.assertEqual(ci["red_runs"], ["1"], "a run without a machine has no failed log to show a builder")
        self.assertEqual(ci["no_machine_runs"], ["2", "3"], "run 4 still has a job running: GitHub refuses to rerun it")
        self.assertEqual(sorted(asked), [job(1, 10), job(2, 20), job(3, 30), job(4, 40)])
        self.assertEqual(stip.ci_failed(ci), ["test"])
        self.assertEqual(stip.checks_state(ci), "fail", "a real failure beside a job without a machine is still red")

    def test_a_ci_that_only_waits_for_a_machine_is_pending(self):
        check = lambda name, bucket: {"name": name, "bucket": bucket, "required": True, "link": ""}
        ci = {"counted": "required", "no_machine": ["lint"], "checks": [check("lint", "pending"), check("test", "pass")]}
        self.assertEqual(stip.checks_state(ci), "pending")
        self.assertTrue(stip.no_machine_only(ci))
        ci["checks"][1] = check("test", "pending")  # a check that runs: the engine waits for it, it reruns nothing yet
        self.assertEqual(stip.checks_state(ci), "pending")
        self.assertFalse(stip.no_machine_only(ci))
        ci["checks"][1] = check("test", "fail")
        self.assertEqual(stip.checks_state(ci), "fail")
        self.assertFalse(stip.no_machine_only(ci))
        self.assertFalse(stip.no_machine_only({"counted": "all", "checks": [check("test", "pending")]}))

    def test_a_no_machine_run_of_the_commit_before_the_fix_is_not_this_commits(self):
        ci = {"last_fix": {"kept": True, "head": "new"}, "red_runs": [], "no_machine_runs": ["9"]}
        old = lambda cmd, cwd, **kw: stip.Result(0, json.dumps({"headSha": "old"}), "", False, 0.0)
        with mock.patch.object(stip, "run", old):
            self.assertTrue(stip.ci_stale(types.SimpleNamespace(root=self.tmp), ci, "new"))

    def test_a_rerun_github_refuses_is_not_counted_and_the_ci_stays_pending(self):
        lab = self.lab([{**RED, "bucket": "cancel"}], wait_s=0.6, jobs={"8": NEVER}, rerun_exit=1)
        lab.spec("alpha")
        out = lab.stip("run").stdout
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"]), ("pr", 1), "a builder was paid for a job GitHub never started")
        self.assertEqual((st["ci"]["state"], st["ci"]["no_machine"], st["ci"]["reruns"]), ("pending", ["test"], 0))
        self.assertGreaterEqual(len(self.gh_calls("run", "rerun")), 2, "a refused rerun was not asked again")
        self.assertNotIn("GitHub had no machine for test: rerun", out, "a rerun GitHub refused was counted")
        self.assertIn("alpha: GitHub has no machine for test and did not rerun it", out)
        self.assertIn("CI pending: no machine for test", [h["event"] for h in st["history"]])
        self.scenario([{**RED, "bucket": "pass"}])
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["ci"]["state"], lab.state("alpha")["ci"]["no_machine"]), ("pass", []))


if __name__ == "__main__":
    unittest.main()
