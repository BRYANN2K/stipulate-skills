"""Acceptance tests for daily-budget: the runs pause when the day's agent budget is spent, and resume later."""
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
sys.path.insert(0, str(ROOT / "tests"))
from test_stip3_engine import Lab  # noqa: E402  (its fake agent costs $0.01 a call)

# A fake `burner run` for the QA: a passing report that cost $0.5, as burner reports it. Logs its argv.
FAKE_BURNER = r"""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
if "--json" not in args or "--yes" not in args:
    print("usage: burner run <recipe> [flags]", file=sys.stderr)
    sys.exit(2)
log = Path(os.environ["FAKE_BURNER_LOG"])
calls = len(log.read_text().splitlines()) if log.exists() else 0
with log.open("a") as f:
    f.write(json.dumps(args) + "\n")
run_dir = Path(args[args.index("--runs-dir") + 1]) / f"run-{calls + 1}"
run_dir.mkdir(parents=True)
(run_dir / "report.json").write_text(json.dumps({"schema_version": "1", "counts": {"findings": 0, "hypotheses": 0, "by_severity": {}},
    "metrics": {"scenarios_total": 1, "scenarios_passed": 1, "scenarios_failed": 0, "scenarios_blocked": 0, "cost_usd": 0.5}, "findings": []}))
(run_dir / "report.md").write_text("# Lab report: qa/scenarios\n")
print(json.dumps({"schema_version": "1", "type": "done", "seq": 1, "exit_code": 0, "report": str(run_dir / "report.md")}), flush=True)
"""


class DailyBudgetTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def set_budget(self, lab: Lab, value) -> None:
        path = lab.root / ".stip/config.json"
        config = json.loads(path.read_text())
        if value is None:
            config.pop("daily_budget_usd", None)
        else:
            config["daily_budget_usd"] = value
        path.write_text(json.dumps(config, indent=2))
        lab.git("add", "-A")
        lab.git("commit", "-q", "-m", f"chore: daily budget {value}")

    def events(self, lab: Lab, sid: str) -> list[str]:
        return [str(h.get("event", "")) for h in lab.state(sid).get("history", [])]

    def test_ac1_no_budget_left_starts_no_agent_step(self):
        lab = Lab(self.tmp, daily_budget_usd=0.001)
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")  # the build step spends $0.01, over the budget
        calls_before = len(lab.calls())
        self.assertGreaterEqual(calls_before, 1)
        lab.spec("beta")
        lab.plan(alpha=["right"], beta=["right"])
        p = lab.stip("run", check=False)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("daily budget spent: $", p.stdout + p.stderr)
        self.assertIn("of $0.001 today", p.stdout + p.stderr)
        self.assertEqual(len(lab.calls()), calls_before, "an agent step started with no budget left")
        self.assertEqual(lab.state("beta")["status"], "approved")

    def test_ac2_ac3_a_spec_pauses_then_continues_the_next_run(self):
        lab = Lab(self.tmp, daily_budget_usd=0.015)
        lab.spec("alpha", max_attempts=6)
        lab.plan(alpha=["wrong", "wrong", "right"])
        p = lab.stip("run", check=False)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        st = lab.state("alpha")
        self.assertEqual(st["attempts"], 2, self.events(lab, "alpha"))
        self.assertIn("paused: the daily budget ($0.015) is spent", self.events(lab, "alpha"))
        self.assertNotIn(st["status"], {"pr", "merged", "parked", "error", "rejected"})
        self.assertTrue(Path(st["worktree"]).is_dir())
        builder_calls = [c for c in lab.calls() if c["role"] == "builder"]
        self.assertEqual(len(builder_calls), 2)

        self.set_budget(lab, 1)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["status"], "pr", self.events(lab, "alpha"))
        self.assertEqual(st["attempts"], 3)
        self.assertTrue(st["proven"])

    def test_ac4_status_json_and_dry_run_show_the_budget(self):
        lab = Lab(self.tmp, daily_budget_usd=0.5)
        lab.spec("alpha", max_attempts=1)
        lab.plan(alpha=["wrong"])
        model = json.loads(lab.stip("status", "--json").stdout)
        self.assertEqual(model["budget"], {"daily_usd": 0.5, "spent_today_usd": 0})
        lab.stip("run", check=False)
        model = json.loads(lab.stip("status", "--json").stdout)
        spent = model["budget"]["spent_today_usd"]
        self.assertGreater(spent, 0)
        self.assertEqual(model["budget"]["daily_usd"], 0.5)
        dry = lab.stip("run", "--dry-run").stdout
        self.assertIn(f"Daily budget: ${spent:g} of $0.5 spent today", dry)

        self.set_budget(lab, None)
        model = json.loads(lab.stip("status", "--json").stdout)
        self.assertIn("budget", model)
        self.assertIsNone(model["budget"])

    def qa_lab(self, budget: float) -> Lab:
        lab = Lab(self.tmp, daily_budget_usd=budget)
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "burner").write_text(FAKE_BURNER)
        (bin_dir / "burner").chmod(0o755)
        lab.env.update(PATH=f"{bin_dir}{os.pathsep}{lab.env['PATH']}", FAKE_BURNER_LOG=str(self.tmp / "burner.jsonl"))
        lab.spec("alpha", approve=False)
        path = lab.root / ".stip/drafts/alpha/spec.json"
        data = json.loads(path.read_text())
        data.update(qa=["qa/scenarios"], **{"try": {"command": "python3 -m http.server 8000", "port": 8000, "scenarios": ["Open / and read hi."]}})
        path.write_text(json.dumps(data))
        lab.stip("approve", "alpha")
        lab.plan(alpha=["right"])
        return lab

    def burner_calls(self) -> int:
        log = self.tmp / "burner.jsonl"
        return len(log.read_text().splitlines()) if log.exists() else 0

    def spent(self, lab: Lab) -> float:
        return json.loads(lab.stip("status", "--json").stdout)["budget"]["spent_today_usd"]

    def test_ac5_the_qa_counts_in_the_day_and_in_the_spec(self):
        lab = self.qa_lab(10)
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["status"], "pr", self.events(lab, "alpha"))
        self.assertEqual(self.burner_calls(), 1)
        self.assertGreater(self.spent(lab), 0.5)
        self.assertLess(self.spent(lab), 1)
        self.assertGreater(lab.state("alpha")["cost_usd"], 0.5)
        lab.stip("qa", "alpha")
        self.assertEqual(self.burner_calls(), 2)
        self.assertGreater(self.spent(lab), 1)

    def test_ac6_a_spec_pauses_before_its_qa_and_continues_there(self):
        lab = self.qa_lab(0.015)
        p = lab.stip("run", check=False)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.burner_calls(), 0, "the QA started with no budget left")
        self.assertIn("paused: the daily budget ($0.015) is spent", self.events(lab, "alpha"))
        self.assertNotEqual(lab.state("alpha")["status"], "pr")
        builders = len([c for c in lab.calls() if c["role"] == "builder"])
        self.set_budget(lab, 10)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["status"], "pr", self.events(lab, "alpha"))
        self.assertTrue(st["proven"])
        self.assertEqual(self.burner_calls(), 1)
        self.assertEqual(st["qa"][0]["state"], "passed")
        self.assertEqual(len([c for c in lab.calls() if c["role"] == "builder"]), builders, "the build started over")


if __name__ == "__main__":
    unittest.main()
