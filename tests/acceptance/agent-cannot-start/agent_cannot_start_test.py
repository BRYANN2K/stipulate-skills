"""Acceptance tests for agent-cannot-start: a spec whose agent cannot start pauses, says why, and goes on once it can."""
import json
import os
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
ACCEPTED = ROOT / "tests" / "acceptance"
sys.path[:0] = [str(ACCEPTED / "ci-fix"), str(ACCEPTED / "builder-sandbox"), str(ROOT / "tests")]
import builder_sandbox_test  # noqa: E402
import ci_fix_test  # noqa: E402
from test_stip3_engine import FAKE, Lab  # noqa: E402

MESSAGE = ("Failed to authenticate: this login reached its time limit and cannot be renewed. Run `claude auth login` to sign in "
           "again, or use `claude setup-token` and set CLAUDE_CODE_OAUTH_TOKEN for unattended jobs")
PAUSED = "paused: the {} could not start: Failed to authenticate"
# What claude printed on 2026-12-22 with an expired login, without the fields nobody reads.
RECORDED = [
    {"type": "system", "subtype": "init", "tools": ["Bash", "Edit", "Read"], "session_id": "2a592f19"},
    {"type": "assistant", "message": {"model": "<synthetic>", "role": "assistant", "content": [{"type": "text", "text": MESSAGE}]},
     "error": "authentication_failed", "is_api_error_message": True},
    {"type": "result", "subtype": "success", "is_error": True, "terminal_reason": "api_error", "num_turns": 1, "total_cost_usd": 0,
     "usage": {"input_tokens": 0, "output_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0},
     "result": MESSAGE, "session_id": "2a592f19", "duration_ms": 50},
]

# In front of a scripted agent: `python gate.py <agent.py> <role>`. While the mark signed-out-<role> exists and its `when` is in
# the prompt, it answers what an agent that cannot start answers (or, with a `cost`, one that worked and then failed).
GATE = r'''
import json, os, subprocess, sys
from pathlib import Path
agent, role = sys.argv[1:3]
here = Path(os.environ["GATE_DIR"])
prompt = sys.stdin.read()
with (here / "starts.jsonl").open("a") as f:
    f.write(json.dumps({"role": role, "sid": os.environ["STIP_SPEC"]}) + "\n")
mark = here / f"signed-out-{role}"
out = json.loads(mark.read_text()) if mark.exists() else None
if out is not None and out["when"] in prompt:
    lines = json.loads((here / "recorded.json").read_text())
    if out["cost"]:
        lines[-1].update(total_cost_usd=out["cost"], result="API Error: the connection was lost", num_turns=9)
        lines[-1]["usage"]["output_tokens"] = 120
    print("\n".join(json.dumps(line) for line in lines))
    sys.exit(1)
sys.exit(subprocess.run([sys.executable, agent, role], input=prompt, text=True).returncode)
'''

# The fake burner of builder-sandbox, whose agent is signed out while the mark exists: the run folder it then leaves, as recorded.
RUNS = 'runs = Path(args[args.index("--runs-dir") + 1])\n'
SIGNED_OUT = RUNS + r'''
gate = Path(os.environ["GATE_DIR"])
if (gate / "signed-out-builder").exists():
    run_dir = runs / f"run-{calls + 1}"
    (run_dir / "logs").mkdir(parents=True)
    (run_dir / "workspace" / "evidence").mkdir(parents=True)
    lines = "\n".join(json.dumps(line) for line in json.loads((gate / "recorded.json").read_text()))
    (run_dir / "logs" / "agent.log").write_text(f"$ sbx exec lab claude -p\n[exit 1]\n--- stdout ---\n{lines}\n\n--- stderr ---\n\n")
    (run_dir / "report.json").write_text(json.dumps({"schema_version": "1", "run": {"status": "agent failed or timed out"},
        "metrics": {"cost_usd": 0.0}, "counts": {"findings": 0, "hypotheses": 0, "by_severity": {}}, "findings": [], "artifacts": []}))
    (run_dir / "report.md").write_text("# Lab report: dev/agent-dev\n\n- Status: agent failed or timed out\n")
    print(json.dumps({"schema_version": "1", "type": "done", "seq": 1, "ts": "2026-12-22T06:21:17Z", "run_id": "r",
                      "exit_code": 4, "report": str(run_dir / "report.md")}), flush=True)
    sys.exit(4)
'''
FAKE_BURNER = builder_sandbox_test.FAKE_BURNER.replace(RUNS, SIGNED_OUT, 1)
assert "signed-out-builder" in FAKE_BURNER, "the fake burner of builder-sandbox changed"


class AgentCannotStartTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.gate = self.tmp / "gate"
        self.gate.mkdir()
        (self.gate / "gate.py").write_text(GATE)
        (self.gate / "recorded.json").write_text(json.dumps(RECORDED))

    def sign_out(self, role: str, when: str = "", cost: float = 0) -> None:
        (self.gate / f"signed-out-{role}").write_text(json.dumps({"when": when, "cost": cost}))

    def sign_in(self, role: str) -> None:
        (self.gate / f"signed-out-{role}").unlink()

    def starts(self, role: str) -> int:
        log = self.gate / "starts.jsonl"
        return sum(json.loads(x)["role"] == role for x in log.read_text().splitlines()) if log.exists() else 0

    def gated(self, agent: Path) -> dict:
        return {role: [sys.executable, str(self.gate / "gate.py"), str(agent), role] for role in ("builder", "reviewer")}

    def lab(self, **config) -> Lab:
        lab = Lab(self.tmp, agents=self.gated(FAKE), **config)
        lab.env["GATE_DIR"] = str(self.gate)
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        return lab

    def github(self) -> "ci_fix_test.CiLab":
        """The fake GitHub of ci-fix, with a CI that stays red until a builder fixes it."""
        check = {"name": "test", "link": ci_fix_test.TEST_LINK, "rule": "marker"}
        c = ci_fix_test.CiLab(self.tmp, {"required": ["test"], "checks": [check]}, {"alpha": ["right", "cifix"]})
        path = c.lab.root / ".stip" / "config.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "agents": self.gated(self.tmp / "fake_agent.py")}, indent=2))
        c.lab.git("commit", "-q", "-am", "chore: agents behind a sign-in")
        c.lab.env["GATE_DIR"] = str(self.gate)
        c.lab.spec("alpha", max_attempts=3)
        return c

    def assert_paused(self, lab: Lab, p, role: str) -> dict:
        st = lab.state("alpha")
        events = [str(h.get("event", "")) for h in st.get("history", [])]
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue(any(e.startswith(PAUSED.format(role)) for e in events), events)
        said = [line for line in (p.stdout + p.stderr).splitlines() if "alpha" in line and "Failed to authenticate" in line]
        self.assertTrue(said, p.stdout + p.stderr)
        self.assertNotIn(st["status"], {"parked", "error", "rejected", "merged"})
        return st

    def test_ac1_ac2_the_builder_is_signed_out_then_in(self) -> None:
        lab = self.lab()
        self.sign_out("builder")
        st = self.assert_paused(lab, lab.stip("run", check=False), "builder")
        self.assertNotEqual(st["status"], "pr")
        self.assertEqual(st["attempts"], 0)
        self.assertEqual(self.starts("builder"), 1, "one run started the blocked builder again")
        self.assertEqual(self.starts("reviewer"), 0)
        self.sign_in("builder")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], bool(st["proven"])), ("pr", 1, True), st["history"])

    def test_ac3_the_same_in_the_sandbox(self) -> None:
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "burner").write_text(FAKE_BURNER)
        (bin_dir / "burner").chmod(0o755)
        lab = self.lab(builder_sandbox="dev/agent-dev")
        lab.env.update(PATH=f"{bin_dir}{os.pathsep}{lab.env['PATH']}", FAKE_BURNER_LOG=str(self.tmp / "burner.jsonl"))
        self.sign_out("builder")
        st = self.assert_paused(lab, lab.stip("run", check=False), "builder")
        self.assertNotEqual(st["status"], "pr")
        self.assertEqual(st["attempts"], 0)
        self.assertEqual(len((self.tmp / "burner.jsonl").read_text().splitlines()), 1, "one run started the blocked builder again")
        self.sign_in("builder")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], bool(st["proven"])), ("pr", 1, True), st["history"])

    def test_ac4_the_reviewer_is_signed_out(self) -> None:
        lab = self.lab()
        self.sign_out("reviewer")
        st = self.assert_paused(lab, lab.stip("run", check=False), "reviewer")
        self.assertNotEqual(st["status"], "pr", "the PR opened without a review")
        self.assertEqual((self.starts("builder"), self.starts("reviewer")), (1, 1))
        self.sign_in("reviewer")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], bool(st["proven"])), ("pr", 1, True), st["history"])
        self.assertEqual(st["review"]["verdict"], "ok")
        self.assertEqual(self.starts("builder"), 1, "the build started over")

    def test_ac5_an_agent_that_worked_and_failed_spends_its_attempt(self) -> None:
        lab = self.lab(max_attempts=2)
        self.sign_out("builder", cost=0.02)
        lab.stip("run", check=False)
        st = lab.state("alpha")
        self.assertEqual(st["attempts"], st["max_attempts"], st["history"])
        self.assertFalse(any("could not start" in str(h.get("event", "")) for h in st["history"]), st["history"])

    def test_ac6_the_builder_of_a_ci_fix_is_signed_out(self) -> None:
        c = self.github()
        self.sign_out("builder", when="the PR's CI is red")
        st = self.assert_paused(c.lab, c.lab.stip("run", check=False), "builder")
        self.assertEqual((st["status"], st["attempts"]), ("pr", 1), st["history"])
        self.assertEqual(self.starts("builder"), 2, "one run started the blocked builder again")
        self.sign_in("builder")
        c.lab.stip("run")
        self.assertIn("# ci ok", c.on_origin("alpha", "src/alpha.py") or "", "the fix was not pushed")
        self.assertEqual(c.lab.state("alpha")["attempts"], 2)
        self.assertEqual(c.spec_view("alpha")["ci"]["state"], "pass")

    def test_ac7_the_reviewer_of_a_ci_fix_is_signed_out(self) -> None:
        c = self.github()
        self.sign_out("reviewer", when="Diff of the CI fix alone")
        st = self.assert_paused(c.lab, c.lab.stip("run", check=False), "reviewer")
        self.assertEqual(st["status"], "pr")
        self.assertNotIn("# ci ok", c.on_origin("alpha", "src/alpha.py") or "", "the fix was pushed without its review")
        self.assertEqual(self.starts("builder"), 2)
        self.sign_in("reviewer")
        c.lab.stip("run")
        self.assertIn("# ci ok", c.on_origin("alpha", "src/alpha.py") or "", "the fix was not pushed")
        self.assertEqual(self.starts("builder"), 2, "the fix was built again")
        self.assertEqual(c.spec_view("alpha")["ci"]["state"], "pass")

    def test_ac8_needs_you_says_it(self) -> None:
        lab = self.lab()
        self.sign_out("builder")
        lab.stip("run", check=False)
        items = [i for i in json.loads(lab.stip("status", "--json").stdout)["needs_you"] if i["id"] == "alpha"]
        self.assertEqual([i["kind"] for i in items], ["error"], items)
        self.assertIn("Failed to authenticate", items[0]["text"])
        self.assertEqual(items[0]["commands"], ["run"])

    def test_ac9_the_guide_explains_it(self) -> None:
        guide = (ROOT / "docs" / "stip3.md").read_text()
        for words in ("could not start", "claude auth login", "sbx run claude"):
            self.assertTrue(words in guide, f"docs/stip3.md does not say: {words}")


if __name__ == "__main__":
    unittest.main()
