"""Unit tests for an agent that could not start: the edges the acceptance tests leave out."""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import ENGINE, FAKE, Lab  # noqa: E402

_spec = importlib.util.spec_from_file_location("stip_engine_for_cannot_start", ENGINE)
stip = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(stip)

RESULT = {"type": "result", "is_error": True, "total_cost_usd": 0, "usage": {"input_tokens": 0, "output_tokens": 0},
          "result": "Failed to authenticate: sign in\nmore"}

# `gate.py <role>`, in front of the fake agent: signed out while the file out-<role> exists and its text is in the prompt.
GATE = f"""import os, subprocess, sys
from pathlib import Path
role, prompt, here = sys.argv[1], sys.stdin.read(), Path(__file__).parent
mark = here / f"out-{{role}}"
if mark.exists() and mark.read_text() in prompt:
    with (here / "blocked.log").open("a") as f:
        f.write(role + " " + os.environ["STIP_SPEC"] + "\\n")
    print({json.dumps(RESULT)!r})
    sys.exit(1)
sys.exit(subprocess.run([sys.executable, {str(FAKE)!r}, role], input=prompt, text=True).returncode)
"""


class CouldNotStartTest(unittest.TestCase):
    def why(self, *results: dict) -> str:
        return stip.could_not_start("\n".join(["$ claude -p", '{"type": "system"}', *map(json.dumps, results), "", "--- stderr ---"]))

    def test_an_error_without_cost_nor_output_never_started(self):
        said = "Failed to authenticate: sign in"
        self.assertEqual(self.why(RESULT), said)
        self.assertEqual(self.why({"is_error": True, "result": "x"}), "x")  # no cost and no usage are reported at all
        self.assertEqual(stip.could_not_start(json.dumps(RESULT, indent=2)), said)
        self.assertEqual(stip.could_not_start(json.dumps([{"type": "system"}, RESULT])), said)
        self.assertEqual(self.why({"type": "result", "is_error": True}), "(it gave no message)")

    def test_anything_else_is_an_attempt(self):
        for other in ({"total_cost_usd": 0.02}, {"usage": {"output_tokens": 3}}, {"is_error": False}, {"is_error": "true"}):
            self.assertEqual(self.why({**RESULT, **other}), "", other)
        self.assertEqual(self.why({**RESULT, "is_error": False}, RESULT), "Failed to authenticate: sign in")  # the last one counts
        self.assertEqual(self.why(RESULT, {**RESULT, "is_error": False}), "")
        for text in ("", "Killed", '{"type": "assistant", "result": "x", "is_error": true}', '"result"', "[" * 100000 + '"result"'):
            self.assertEqual(stip.could_not_start(text), "", text[:60])

    def test_a_long_message_is_cut_and_keeps_no_control_character(self):
        said = self.why({**RESULT, "result": "\n \x1b[31mred\t" + "x" * 1000})
        self.assertEqual((len(said), said[:9], said[-1]), (stip.BLOCKED_MESSAGE, "[31mred x", "…"))

    def test_the_log_of_a_sandbox_is_read_only_when_it_is_a_file_of_the_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir, elsewhere = Path(tmp) / "run", Path(tmp) / "elsewhere"
            (run_dir / "logs").mkdir(parents=True)
            elsewhere.write_text("private")
            read = lambda: stip.sandbox_file(run_dir, stip.SANDBOX_AGENT_LOG, stip.SANDBOX_LOGS)
            self.assertEqual(read(), (None, False))
            (run_dir / "logs/agent.log").symlink_to(elsewhere)
            self.assertEqual(read(), (None, True))
            (run_dir / "logs/agent.log").unlink()
            (run_dir / "logs/agent.log").write_text("ours")
            self.assertEqual(read(), (b"ours", False))


class BlockedRunTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        gate = self.tmp / "gate.py"
        gate.write_text(GATE)
        self.lab = Lab(self.tmp, agents={r: [sys.executable, str(gate), r] for r in ("builder", "reviewer")})

    def sign_out(self, role: str, when: str = "") -> None:
        (self.tmp / f"out-{role}").write_text(when)

    def sign_in(self, role: str) -> None:
        (self.tmp / f"out-{role}").unlink()

    def blocked(self) -> list[str]:
        return (self.tmp / "blocked.log").read_text().splitlines()

    def needs(self) -> list[tuple]:
        return [(i["id"], i["kind"]) for i in json.loads(self.lab.stip("status", "--json").stdout)["needs_you"]]

    def test_the_fix_round_of_a_review_is_not_spent(self):
        self.lab.spec("alpha")
        self.lab.plan(alpha=["right"], **{"review:alpha": "changes"})
        self.sign_out("builder", "A fresh reviewer read the diff")
        self.lab.stip("run")
        st = self.lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], st["paused"]["stage"]), ("resume", 1, "fix"), st["history"])
        self.assertIn("paused before its review fix: the builder could not start: Failed to authenticate: sign in",
                      self.lab.stip("status").stdout)
        self.assertEqual(self.needs(), [("alpha", "error")])
        self.sign_in("builder")
        self.lab.stip("run")
        st = self.lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], st["review"]["fixed"]), ("pr", 1, True), st["history"])
        self.assertEqual([c["role"] for c in self.lab.calls()], ["builder", "reviewer", "builder"], "reviewed again")
        self.assertEqual(self.needs(), [("alpha", "review")])

    def test_the_other_specs_go_on_and_a_later_attempt_keeps_its_prompt(self):
        self.lab.spec("alpha")
        self.lab.spec("beta")
        self.lab.plan(alpha=["wrong", "right"], beta=["right"])
        self.sign_out("builder", "After your last attempt")  # only alpha gets a second attempt
        self.lab.stip("run")
        alpha, beta = self.lab.state("alpha"), self.lab.state("beta")
        self.assertEqual((alpha["status"], alpha["attempts"], beta["status"]), ("resume", 1, "pr"), alpha["history"])
        self.assertEqual(self.blocked(), ["builder alpha"])
        self.lab.stip("run")  # still signed out: started once more, and nothing is spent
        self.assertEqual((self.blocked(), self.lab.state("alpha")["attempts"]), (["builder alpha"] * 2, 1))
        self.sign_in("builder")
        self.lab.stip("run")
        alpha = self.lab.state("alpha")
        self.assertEqual((alpha["status"], alpha["attempts"], alpha["proven"]), ("pr", 2, True), alpha["history"])
        prompts = [p.read_text() for p in sorted((self.lab.root / ".stip/state/alpha/steps").glob("*-build-2/prompt.md"))]
        self.assertEqual((len(prompts), len(set(prompts))), (3, 1), "the attempt lost what it was told")


class WordsTest(unittest.TestCase):
    """What the tech lead reads."""

    def test_a_builder_in_the_sandbox_is_not_signed_in_on_this_machine(self):
        why = "Failed to authenticate. Run `claude auth login`"
        for recipe, role, there in (("dev/agent-dev", "builder", True), ("dev/agent-dev", "reviewer", False), (None, "builder", False)):
            with tempfile.TemporaryDirectory() as tmp:
                s = stip.Stip(Lab(Path(tmp), **({"builder_sandbox": recipe} if recipe else {})).root)
                st = {"id": "alpha", "status": "building", "history": []}
                stip.pause_blocked(s, "alpha", st, "build", role, why)
                self.assertEqual("sbx run claude" in stip.blocked_agent(st), there, (recipe, role))
                self.assertIn(stip.blocked_agent(st), stip.resume_detail(st))
                self.assertEqual(st["history"][-1]["event"], f"paused: the {role} could not start: {why}")

    def test_the_line_of_a_red_pr_says_who_could_not_start(self):
        ci = {"state": "fail", "counted": "all", "checks": [{"name": "test", "bucket": "fail", "link": ""}]}
        builder, reviewer = ({"blocked": {"role": role, "text": "sign in"}} for role in ("builder", "reviewer"))
        for more, said in (({}, ""), (builder, " (its fix waits: the builder could not start)"),
                           ({"paused_fix": {}}, ""), ({"paused_fix": {"head": "x"}}, " (a tested fix waits for its review)"),
                           ({"paused_fix": {"head": "x"}, **reviewer}, " (a tested fix waits for its review: the reviewer could not start)"),
                           ({"paused_fix": {"review": {"findings": []}}}, " (a reviewed fix waits for its push)"),
                           ({"waits": "someone works there"}, " (its fix waits: someone works there)")):
            self.assertEqual(stip.ci_label({"ci": {**ci, **more}}), "CI fail: test" + said, more)


class CiFixTest(unittest.TestCase):
    """`ci_fix` alone, on a red PR, with a builder that could not start or that changes nothing."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        lab = Lab(Path(tmp.name))
        self.s = stip.Stip(lab.root)
        self.wt = wt = lab.root / ".stip/worktrees/alpha"
        lab.git("worktree", "add", "-q", "-b", "bot/alpha", str(wt), "dev")
        (wt / ".stip/specs/alpha").mkdir(parents=True)
        (wt / ".stip/specs/alpha/spec.json").write_text('{"files": ["src/alpha.py"]}')
        (wt / ".stip/specs/alpha/contract.md").write_text("# alpha\n")
        lab.git("-C", str(wt), "add", "-A")
        lab.git("-C", str(wt), "commit", "-q", "-m", "spec")
        self.head = lab.git("-C", str(wt), "rev-parse", "HEAD")
        self.st = {"id": "alpha", "status": "pr", "pr": "https://github.com/o/r/pull/1", "branch": "bot/alpha", "worktree": str(wt),
                   "base": "dev", "base_commit": lab.git("rev-parse", "dev"), "spec_commit": self.head, "attempts": 1, "max_attempts": 4,
                   "max_cost_usd": 10, "proven": True, "hash": self.s.digest(self.s.contract_files("alpha", wt)),
                   "ci": {"state": "fail", "counted": "all", "checks": [{"name": "test", "bucket": "fail", "link": ""}]}}

    def fix(self, note: str, blocked: str) -> tuple[tuple[str, str], str]:
        """One CI fix: what it returns, and the prompt its builder got."""
        prompts = []
        self.s.agent = lambda role, prompt, *a: prompts.append(prompt) or {
            "text": "", "code": 1, "timed_out": False, "cost": 0.0, "tokens": {}, "blocked": blocked}
        return stip.ci_fix(self.s, "alpha", self.st, note), prompts[0]

    def test_what_the_next_fix_had_to_be_told_is_kept(self):
        st, ci = self.st, self.st["ci"]
        ci["unchecked"] = "burner fell"
        outcome, prompt = self.fix("it broke the tests", "sign in")
        self.assertEqual(outcome, ("stop", ""))
        self.assertIn("burner fell", prompt)
        self.assertEqual((st["status"], st["attempts"], ci["unchecked"]), ("pr", 1, "burner fell"))
        self.assertEqual((ci["blocked"], ci["note"]), ({"role": "builder", "text": "sign in"}, "it broke the tests"))
        self.assertEqual(st["history"][-1]["event"], "paused: the builder could not start: sign in")
        self.assertIn("(its fix waits: the builder could not start)", stip.ci_label(st))
        self.assertEqual(stip.git(self.wt, "rev-parse", "HEAD"), self.head)

    def test_an_undone_fix_leaves_its_reason_until_a_builder_reads_it(self):
        (outcome, why), _ = self.fix("", "")  # it changed nothing, so it is undone
        self.assertEqual((outcome, self.st["ci"]["note"]), ("undone", why))  # a run that stops here has kept it
        _, prompt = self.fix(self.st["ci"]["note"], "sign in")
        self.assertIn(f"Your last CI fix was undone: {why}", prompt)
        self.assertEqual(self.st["ci"]["note"], why, "nobody read it: that builder could not start")
        _, prompt = self.fix(self.st["ci"]["note"], "")
        self.assertIn(f"Your last CI fix was undone: {why}", prompt)


if __name__ == "__main__":
    unittest.main()
