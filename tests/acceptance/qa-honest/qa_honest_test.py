"""Acceptance tests for qa-honest: a QA that checked nothing has no verdict, and the promotion QA plays what it promotes."""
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

# A fake `burner run`: logs the recipe and the text of each --prompt-file, then writes the report given in
# FAKE_QA_REPORT (one scenario passed by default) and prints burner's done event.
FAKE_BURNER = r"""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
if "--json" not in args or "--yes" not in args:
    print("usage: burner run <recipe> [flags]", file=sys.stderr)
    sys.exit(2)
log = Path(os.environ["FAKE_BURNER_LOG"])
calls = len(log.read_text().splitlines()) if log.exists() else 0
files = [Path(args[i + 1]) for i, x in enumerate(args) if x == "--prompt-file"]
with log.open("a") as f:
    f.write(json.dumps({"recipe": args[1], "notes": [[p.name, p.read_text()] for p in files]}) + "\n")
run_dir = Path(args[args.index("--runs-dir") + 1]) / f"run-{calls + 1}"
run_dir.mkdir(parents=True)
(run_dir / "report.json").write_text(os.environ.get("FAKE_QA_REPORT") or json.dumps(
    {"metrics": {"scenarios_total": 1, "scenarios_passed": 1, "scenarios_failed": 0, "scenarios_blocked": 0}}))
(run_dir / "report.md").write_text("# Lab report\n")
print(json.dumps({"schema_version": "1", "type": "done", "seq": 1, "exit_code": 0, "report": str(run_dir / "report.md")}), flush=True)
"""

APP = "python3 -m http.server 8000"
A11Y_ZEROS = {"a11y_critical": 0, "a11y_serious": 0, "a11y_moderate": 0, "a11y_minor": 0, "a11y_pages": 0, "cost_usd": 0.17}


def scenarios(passed: int = 0, failed: int = 0, blocked: int = 0) -> dict:
    return {"metrics": {"scenarios_total": passed + failed + blocked, "scenarios_passed": passed, "scenarios_failed": failed,
                        "scenarios_blocked": blocked, "cost_usd": 0.15}, "counts": {"findings": failed}}


class QaHonestTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.lab = Lab(self.tmp)
        self.lab.git("branch", "staging", "main")
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "burner").write_text(FAKE_BURNER)
        (bin_dir / "burner").chmod(0o755)
        self.log = self.tmp / "burner.jsonl"
        self.lab.env.update(PATH=f"{bin_dir}{os.pathsep}{self.lab.env['PATH']}", FAKE_BURNER_LOG=str(self.log))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def with_report(self, report: dict) -> dict:
        return {**self.lab.env, "FAKE_QA_REPORT": json.dumps(report)}

    def draft(self, sid: str, qa=(), **try_fields) -> None:
        self.lab.spec(sid, approve=False)
        p = self.lab.root / ".stip/drafts" / sid / "spec.json"
        data = json.loads(p.read_text())
        if qa:
            data["qa"] = list(qa)
        if try_fields:
            data["try"] = {"command": APP, "port": 8000, "scenarios": [f"Open /{sid} and read hi."], **try_fields}
        p.write_text(json.dumps(data))

    def build(self, sid: str, report: dict | None = None, qa=("qa/scenarios",), **try_fields) -> dict:
        """Approve and build one web spec; returns its state."""
        self.draft(sid, qa, **{"command": APP, **try_fields})
        self.lab.stip("approve", sid)
        self.lab.plan(**{sid: ["right"]})
        self.lab.stip("run", env=self.with_report(report) if report else None)
        st = self.lab.state(sid)
        self.assertEqual(st["status"], "pr", [h["event"] for h in st.get("history", [])])
        return st

    def merge(self, sid: str, web: bool, **try_fields) -> None:
        self.draft(sid, **({"command": APP, **try_fields} if web else {}))
        self.lab.stip("approve", sid)
        self.lab.plan(**{sid: ["right"]})
        self.lab.stip("run")
        self.lab.stip("accept", sid, "--reason", "a test spec")

    def configure(self, *recipes: str, product: bool = True, **more) -> None:
        p = self.lab.root / ".stip/config.json"
        cfg = json.loads(p.read_text())
        cfg["qa_promote"] = {"recipes": list(recipes), "command": APP, "port": 8000, **more}
        p.write_text(json.dumps(cfg, indent=2))
        if product:
            (self.lab.root / "PRODUCT.md").write_text("# Product: lab\n\n## Users\n\n### Persona: Léa\n\n- Goal: answer.\n")
        self.lab.git("add", "-A")
        self.lab.git("commit", "-q", "--allow-empty", "-m", "chore: qa_promote")

    def promote(self, *args: str, check: bool = True) -> subprocess.CompletedProcess:
        return self.lab.stip("promote", "staging", "--qa", "--dry-run", *args, check=check)

    def calls(self) -> list[dict]:
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def names(self, call: dict) -> list[str]:
        return [name for name, _ in call["notes"]]

    def block(self, call: dict) -> dict:
        """The JSON note of a burner run: the scenarios and the pages."""
        found = [json.loads(text) for name, text in call["notes"] if name.endswith(".json")]
        self.assertEqual(len(found), 1, self.names(call))
        return found[0]

    def test_ac1_no_scenario_played_is_no_verdict(self):
        q = self.build("alpha", scenarios())["qa"][0]
        self.assertEqual(q["state"], "error", q)
        self.assertIn("no scenario was played", q["reason"])
        self.assertNotIn("blocked)", q["reason"])
        self.assertEqual(len(self.calls()), 1, "a QA without a verdict is not run again")
        again = self.lab.stip("qa", "alpha", env=self.with_report(scenarios()), check=False)
        self.assertEqual(again.returncode, 1, again.stdout + again.stderr)
        q = self.build("beta", scenarios(blocked=3))["qa"][0]
        self.assertEqual((q["state"], q["blocked"]), ("error", 3), q)
        self.assertIn("no scenario was played (3 blocked)", q["reason"])
        q = self.build("gamma", scenarios(passed=2, blocked=1))["qa"][0]
        self.assertEqual((q["state"], q["passed"], q["blocked"]), ("passed", 2, 1), q)

    def test_ac2_counts_that_are_all_zero_are_no_verdict(self):
        q = self.build("alpha", {"metrics": A11Y_ZEROS, "counts": {"findings": 0}}, qa=["qa/a11y"])["qa"][0]
        self.assertEqual(q["state"], "error", q)
        self.assertIn("burner reports nothing checked", q["reason"])
        q = self.build("beta", {"metrics": {**A11Y_ZEROS, "a11y_pages": 1}, "counts": {"findings": 0}}, qa=["qa/a11y"])["qa"][0]
        self.assertEqual(q["state"], "passed", q)
        q = self.build("gamma", {"metrics": {"cost_usd": 0.17}, "counts": {"findings": 0}}, qa=["qa/a11y"])["qa"][0]
        self.assertEqual(q["state"], "passed", q)

    def test_ac3_the_promotion_plays_the_scenarios_it_promotes(self):
        self.merge("alpha", web=True, scenarios=["Open / and read hi.", "Failure path: an empty name is refused."])
        self.merge("beta", web=False)
        self.merge("gamma", web=True)
        self.configure("qa/scenarios", "ux/persona-walkthrough")
        self.promote()
        qa, ux = self.calls()
        self.assertEqual((qa["recipe"], ux["recipe"]), ("qa/scenarios", "ux/persona-walkthrough"))
        self.assertEqual(self.names(qa)[0], "PRODUCT.md")
        block = self.block(qa)
        self.assertEqual(block["command"], APP)
        self.assertEqual(block["scenarios"], ["alpha: Open / and read hi.", "alpha: Failure path: an empty name is refused.",
                                              "gamma: Open /gamma and read hi."])
        self.assertEqual(self.names(ux), ["PRODUCT.md"])

    def test_ac4_nothing_to_add_without_a_web_try(self):
        self.merge("alpha", web=False)
        self.configure("qa/a11y", "ux/persona-walkthrough")
        self.promote()
        self.assertEqual([self.names(c) for c in self.calls()], [["PRODUCT.md"], ["PRODUCT.md"]])

    def test_ac5_the_pages_of_a_spec(self):
        self.build("alpha", qa=["qa/a11y"], pages=["/", "/stats"])
        self.build("beta", qa=["qa/a11y"])
        self.assertEqual([self.block(c)["pages"] for c in self.calls()], [["/", "/stats"], ["/"]])
        self.assertEqual(self.block(self.calls()[1])["scenarios"], ["Open /beta and read hi."])

    def test_ac5_the_pages_of_a_promotion(self):
        self.merge("alpha", web=True)
        self.configure("qa/a11y")
        self.promote()
        self.assertEqual(self.block(self.calls()[-1])["pages"], ["/"])
        self.merge("beta", web=True, pages=["/stats", "/"])
        self.merge("gamma", web=True, pages=["/", "/about"])
        self.promote()
        self.assertEqual(self.block(self.calls()[-1])["pages"], ["/stats", "/", "/about"])
        self.configure("qa/a11y", pages=["/only"])
        self.promote()
        self.assertEqual(self.block(self.calls()[-1])["pages"], ["/only"])

    def test_ac6_bad_pages_are_refused(self):
        for n, bad in enumerate((["stats"], "/", [1])):
            sid = f"bad{n}"
            self.draft(sid, ["qa/a11y"], pages=bad)
            p = self.lab.stip("approve", sid, check=False)
            self.assertEqual(p.returncode, 1, f"{bad}: {p.stdout}{p.stderr}")
            self.assertIn("pages", p.stdout + p.stderr)
        self.merge("alpha", web=True)
        for bad in ("/", ["stats"], [1]):
            self.configure("qa/a11y", pages=bad)
            p = self.promote(check=False)
            self.assertEqual(p.returncode, 1, f"{bad}: {p.stdout}{p.stderr}")
            self.assertIn("pages", p.stdout + p.stderr)
        self.assertEqual(self.calls(), [])

    def test_ac7_the_body_holds_no_path_of_the_machine(self):
        self.merge("alpha", web=True)
        self.configure("qa/scenarios")
        out = self.promote().stdout
        self.assertIn("`.stip/state/promotions/staging/runs/run-1/report.md`", out)
        self.assertNotIn(self.tmp.name, out)
        report = json.loads(self.promote("--json").stdout)["qa"][0]["report"]
        self.assertTrue(Path(report).is_file(), report)

    def test_ac8_the_docs(self):
        docs = (ROOT / "docs" / "stip3.md").read_text()
        self.assertIn("no scenario was played", docs)
        self.assertIn("nothing checked", docs)
        self.assertIn('"pages"', docs)
        self.assertIn("pages", (ROOT / "skills" / "stip-define" / "SKILL.md").read_text())


if __name__ == "__main__":
    unittest.main()
