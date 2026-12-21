"""Acceptance tests for qa-run: the engine runs a spec's QA recipes through `burner run`, with a fake burner."""
import json
import os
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

# A fake `burner run`: logs its argv, writes report.md and report.json in a new run dir under
# --runs-dir, and prints burner's events on stdout, the last one being `done`.
# FAKE_QA_FAILED="1,0" gives the failed count of the 1st, 2nd... call (the last value repeats).
# FAKE_QA_NO_REPORT=1 ends with a done event without a report.
FAKE_BURNER = r"""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
# like the public burner CLI: --events is not one of its flags, and a machine run needs --yes and --json
if "--events" in args or "--json" not in args or "--yes" not in args:
    print("flag provided but not defined: -events" if "--events" in args else "usage: burner run <recipe> [flags]", file=sys.stderr)
    sys.exit(2)
log = Path(os.environ["FAKE_BURNER_LOG"])
calls = len(log.read_text().splitlines()) if log.exists() else 0
with log.open("a") as f:
    f.write(json.dumps(args) + "\n")
def event(kind, **fields):
    print(json.dumps({"schema_version": "1", "type": kind, "seq": 0, "ts": "2026-12-20T10:00:00Z", **fields}), flush=True)
event("step", name="create", status="ok")
if os.environ.get("FAKE_QA_NO_REPORT"):
    print("sbx: not logged in", file=sys.stderr)
    event("done", run_id="r0", exit_code=3, report=None)
    sys.exit(3)
failed_list = [int(x) for x in os.environ.get("FAKE_QA_FAILED", "0").split(",")]
failed = failed_list[min(calls, len(failed_list) - 1)]
runs = Path(args[args.index("--runs-dir") + 1])
run_dir = runs / f"run-{calls + 1}"
run_dir.mkdir(parents=True, exist_ok=True)
metrics = {"scenarios_total": 3, "scenarios_passed": 3 - failed - 1, "scenarios_failed": failed, "scenarios_blocked": 1}
(run_dir / "report.json").write_text(json.dumps({"schema_version": "1", "metrics": metrics,
    "counts": {"findings": failed, "hypotheses": 0, "by_severity": {}}, "findings": []}))
(run_dir / "report.md").write_text("# Lab report: qa/scenarios\n")
event("done", run_id=f"r{calls + 1}", exit_code=0, report=str(run_dir / "report.md"))
"""

TRY = {"command": "python3 -m http.server 8000", "port": 8000,
       "scenarios": ["Open / and read hi.", "Click Save: Saved shows.", "Failure path: an empty name is refused."]}


def path_without_burner() -> str:
    keep = [d for d in os.environ.get("PATH", "").split(os.pathsep) if d and not (Path(d) / "burner").exists()]
    return os.pathsep.join(keep)


class QaRunTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.lab = Lab(tmp)
        self.lab.env["PATH"] = path_without_burner()
        bin_dir = tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "burner").write_text(FAKE_BURNER)
        (bin_dir / "burner").chmod(0o755)
        self.log = tmp / "burner.jsonl"
        self.with_burner = {**self.lab.env, "PATH": f"{bin_dir}{os.pathsep}{self.lab.env['PATH']}",
                            "FAKE_BURNER_LOG": str(self.log)}
        self.lab.env = self.with_burner

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def draft(self, sid: str, qa=("qa/scenarios",), **try_fields) -> None:
        lab = self.lab
        lab.spec(sid, approve=False)
        p = lab.root / ".stip/drafts" / sid / "spec.json"
        data = json.loads(p.read_text())
        data["try"] = {**TRY, **try_fields}
        if qa is not None:
            data["qa"] = list(qa)
        p.write_text(json.dumps(data))

    def build(self, sid: str, env: dict | None = None, **try_fields) -> dict:
        self.draft(sid, **try_fields)
        self.lab.stip("approve", sid)
        time.sleep(1.1)
        self.lab.plan(**{sid: ["right"]})
        self.lab.stip("run", env=env)
        return self.lab.state(sid)

    def calls(self) -> list[list[str]]:
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def history(self, st: dict) -> list[str]:
        return [h["event"] for h in st.get("history", [])]

    def status(self, sid: str) -> dict:
        model = json.loads(self.lab.stip("status", "--json").stdout)
        return next(s for s in model["specs"] if s["id"] == sid)

    def tick_all(self, sid: str) -> None:
        for n in range(1, len(TRY["scenarios"]) + 1):
            self.lab.stip("try", sid, "--ok", str(n))

    def test_ac1_a_proven_spec_runs_its_qa_before_the_pr(self):
        st = self.build("alpha")
        self.assertEqual(st["status"], "pr")
        calls = self.calls()
        self.assertEqual(len(calls), 1, calls)
        argv = calls[0]
        self.assertEqual(argv[:2], ["run", "qa/scenarios"])
        self.assertEqual(Path(argv[argv.index("--target-app") + 1]).resolve(), Path(st["worktree"]).resolve())
        self.assertEqual(argv[argv.index("--app-cmd") + 1], TRY["command"])
        self.assertEqual(argv[argv.index("--app-port") + 1], "8000")
        self.assertIn("--json", argv)
        self.assertIn("--yes", argv)
        self.assertNotIn("--events", argv)
        self.assertIn("--runs-dir", argv)
        prompt = json.loads(Path(argv[argv.index("--prompt-file") + 1]).read_text())
        self.assertEqual(prompt["scenarios"], TRY["scenarios"])
        qa = st["qa"]
        self.assertEqual(len(qa), 1, qa)
        self.assertEqual(qa[0]["recipe"], "qa/scenarios")
        self.assertEqual(qa[0]["state"], "passed")
        self.assertEqual((qa[0]["passed"], qa[0]["failed"], qa[0]["blocked"], qa[0]["runs"]), (2, 0, 1, 1))
        self.assertTrue(Path(qa[0]["report"]).is_file() or (self.lab.root / qa[0]["report"]).is_file(), qa[0]["report"])
        events = self.history(st)
        self.assertIn("qa qa/scenarios: passed", events)
        self.assertLess(events.index("qa qa/scenarios: passed"), events.index("draft pr"))

    def test_ac2_a_failure_must_reproduce_to_fail(self):
        failed = self.build("alpha", env={**self.with_burner, "FAKE_QA_FAILED": "1,1"})
        self.assertEqual(failed["qa"][0]["state"], "failed")
        self.assertEqual(failed["qa"][0]["runs"], 2)
        self.assertEqual(failed["qa"][0]["failed"], 1)
        self.assertEqual(len(self.calls()), 2)

        self.log.unlink()
        flaky = self.build("beta", env={**self.with_burner, "FAKE_QA_FAILED": "1,0"})
        self.assertEqual(flaky["qa"][0]["state"], "passed")
        self.assertEqual(flaky["qa"][0]["runs"], 2)
        self.assertIn("failed once, passed on the second run", flaky["qa"][0]["reason"])

    def test_ac3_no_burner_or_no_report_never_blocks_the_pr(self):
        without = {**self.with_burner, "PATH": path_without_burner()}
        st = self.build("alpha", env=without)
        self.assertEqual(st["status"], "pr")
        self.assertEqual(st["qa"][0]["state"], "unavailable")
        self.assertIn("burner not found", st["qa"][0]["reason"])

        st = self.build("beta", env={**self.with_burner, "FAKE_QA_NO_REPORT": "1"})
        self.assertEqual(st["status"], "pr")
        self.assertEqual(st["qa"][0]["state"], "error")
        self.assertTrue(st["qa"][0]["reason"])

    def test_ac4_accept_refuses_a_failed_qa_unless_a_reason_is_given(self):
        self.build("alpha", env={**self.with_burner, "FAKE_QA_FAILED": "1"})
        self.tick_all("alpha")
        p = self.lab.stip("accept", "alpha", check=False)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("qa/scenarios", p.stdout + p.stderr)
        self.assertIn("--reason", p.stdout + p.stderr)
        self.assertEqual(self.lab.state("alpha")["status"], "pr")
        self.lab.stip("accept", "alpha", "--reason", "the scenario is wrong, checked by hand")
        self.assertEqual(self.lab.state("alpha")["status"], "merged")

        self.build("beta", env={**self.with_burner, "PATH": path_without_burner()})
        self.tick_all("beta")
        p = self.lab.stip("accept", "beta")
        self.assertEqual(self.lab.state("beta")["status"], "merged")
        self.assertIn("qa/scenarios", p.stderr)

    def test_ac5_approve_refuses_a_bad_qa(self):
        for sid, qa, extra in (("alpha", "qa/scenarios", {}), ("beta", ["Not A Recipe"], {}), ("gamma", ["qa/scenarios"], {"port": None})):
            self.draft(sid, qa=qa if isinstance(qa, list) else None)
            p = self.lab.root / ".stip/drafts" / sid / "spec.json"
            data = json.loads(p.read_text())
            data["qa"] = qa
            if extra.get("port", 1) is None:
                data["try"].pop("port", None)
            p.write_text(json.dumps(data))
            r = self.lab.stip("approve", sid, check=False)
            self.assertEqual(r.returncode, 1, f"{sid}: {r.stdout}{r.stderr}")
            self.assertTrue((r.stdout + r.stderr).strip())
            if sid == "gamma":
                self.assertIn("port", r.stdout + r.stderr)
            self.assertFalse((self.lab.root / ".stip/specs" / sid).exists(), f"{sid} was approved")

    def test_ac6_qa_command_runs_it_again(self):
        self.build("alpha", env={**self.with_burner, "FAKE_QA_FAILED": "1"})
        self.assertEqual(self.lab.state("alpha")["qa"][0]["state"], "failed")
        p = self.lab.stip("qa", "alpha", check=False, env={**self.with_burner, "FAKE_QA_FAILED": "0"})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("qa/scenarios: passed, 2 passed, 0 failed, 1 blocked", p.stdout)
        self.assertEqual(self.lab.state("alpha")["qa"][0]["state"], "passed")
        p = self.lab.stip("qa", "alpha", check=False, env={**self.with_burner, "FAKE_QA_FAILED": "1"})
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertEqual(self.lab.state("alpha")["qa"][0]["state"], "failed")

    def test_ac6_qa_command_without_qa_exits_1(self):
        self.draft("alpha", qa=None)
        self.lab.stip("approve", "alpha")
        time.sleep(1.1)
        self.lab.plan(alpha=["right"])
        self.lab.stip("run")
        p = self.lab.stip("qa", "alpha", check=False)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertTrue((p.stdout + p.stderr).strip())

    def test_ac7_status_notes_and_a_public_body_without_qa(self):
        st = self.build("alpha")
        self.assertEqual(self.status("alpha")["qa"][0]["state"], "passed")
        notes = (self.lab.root / ".stip/state/alpha/notes.md").read_text()
        self.assertIn("## QA", notes)
        self.assertIn("qa/scenarios", notes.split("## QA", 1)[1])
        body = (self.lab.root / st["pr"]).read_text()
        self.assertNotIn("qa/scenarios", body)

        self.draft("beta", qa=None)
        self.lab.stip("approve", "beta")
        self.assertEqual(self.status("beta")["qa"], [])

    def test_ac8_docs_explain_qa(self):
        docs = (ROOT / "docs" / "stip3.md").read_text()
        for needle in ('"qa"', "qa/scenarios", "stip.py qa", "sbx login", "reproduce"):
            self.assertIn(needle, docs)
        skill = (ROOT / "skills" / "stip-define" / "SKILL.md").read_text()
        self.assertIn("qa/scenarios", skill)


if __name__ == "__main__":
    unittest.main()
