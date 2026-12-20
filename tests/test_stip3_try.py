"""Unit tests for the sandboxed try: the edges the acceptance tests leave out."""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import Lab  # noqa: E402

FAKE_BURNER = """#!/usr/bin/env python3
import os, sys
with open(os.environ["FAKE_BURNER_LOG"], "a") as f:
    f.write("called\\n")
print(os.environ.get("FAKE_BURNER_OUT", ""))
"""


class TryEdgesTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.lab = lab = Lab(tmp)
        bin_dir = tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "burner").write_text(FAKE_BURNER)
        (bin_dir / "burner").chmod(0o755)
        self.log = tmp / "burner.log"
        base = os.pathsep.join(d for d in lab.env.get("PATH", "").split(os.pathsep)
                               if d and not (Path(d) / "burner").exists())
        self.env = {**lab.env, "PATH": f"{bin_dir}{os.pathsep}{base}", "FAKE_BURNER_LOG": str(self.log)}
        lab.spec("alpha", approve=False)
        p = lab.root / ".stip/drafts/alpha/spec.json"
        data = json.loads(p.read_text())
        data["try"] = {"command": "python3 -c \"print('local try ran')\"", "scenarios": ["open the page"], "port": 8000}
        p.write_text(json.dumps(data))
        lab.stip("approve", "alpha")
        time.sleep(1.1)
        lab.plan(alpha=["right"])
        lab.stip("run")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def tries(self) -> list[str]:
        return [h["event"] for h in self.lab.state("alpha")["history"] if h["event"] == "tried by the human"]

    def test_an_unreadable_answer_records_no_try(self):
        for out in ("not json", json.dumps({"schema_version": "1", "url": "http://127.0.0.1:1"}), json.dumps([1])):
            p = self.lab.stip("try", "alpha", "--run", check=False, env={**self.env, "FAKE_BURNER_OUT": out})
            self.assertEqual(p.returncode, 1, out)
            self.assertIn("unreadable", p.stderr)
            self.assertNotIn("local try ran", p.stdout)
        self.assertEqual(self.tries(), [])
        self.assertNotIn("last_try", self.lab.state("alpha"))

    def test_an_unreadable_answer_still_shows_how_to_stop_what_it_can(self):
        half = json.dumps({"sandbox": "burner-x1", "stop": ["burner", "stop", "burner-x1"]})  # no url
        p = self.lab.stip("try", "alpha", "--run", check=False, env={**self.env, "FAKE_BURNER_OUT": half})
        self.assertEqual(p.returncode, 1)
        self.assertIn("burner stop burner-x1", p.stderr)
        p = self.lab.stip("try", "alpha", "--run", check=False, env={**self.env, "FAKE_BURNER_OUT": "not json"})
        self.assertEqual(p.returncode, 1)
        self.assertIn("may still be running", p.stderr)
        self.assertIn(str(Path(".stip/state/alpha/previews")), p.stderr)
        self.assertEqual(self.tries(), [])

    def test_an_unwritable_state_dir_still_prints_the_stop_command(self):
        good = json.dumps({"schema_version": "1", "sandbox": "burner-x1", "url": "http://127.0.0.1:4321",
                           "stop": ["burner", "stop", "burner-x1"], "run_dir": "x"})
        state_dir = self.lab.root / ".stip/state"
        state_dir.chmod(0o555)
        try:
            p = self.lab.stip("try", "alpha", "--run", check=False, env={**self.env, "FAKE_BURNER_OUT": good})
        finally:
            state_dir.chmod(0o755)
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertIn("http://127.0.0.1:4321", p.stdout)
        self.assertIn("burner stop burner-x1", p.stdout)
        self.assertIn("not recorded", p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        self.assertEqual(self.tries(), [])

    def test_local_and_sandbox_cannot_be_combined(self):
        p = self.lab.stip("try", "alpha", "--run", "--local", "--sandbox", check=False, env=self.env)
        self.assertNotEqual(p.returncode, 0)
        self.assertFalse(self.log.exists())
        self.assertEqual(self.tries(), [])

    def test_the_kit_alone_starts_nothing(self):
        p = self.lab.stip("try", "alpha", env=self.env)
        self.assertIn("open the page", p.stdout)
        self.assertFalse(self.log.exists())
        self.assertEqual(self.tries(), [])

    def test_an_agent_is_refused_the_sandbox_and_records_no_local_try(self):
        agent = {**self.env, "STIP_AGENT": "builder"}
        p = self.lab.stip("try", "alpha", "--run", "--sandbox", check=False, env=agent)
        self.assertEqual(p.returncode, 1)
        self.assertNotIn("local try ran", p.stdout)
        p = self.lab.stip("try", "alpha", "--run", env=agent)
        self.assertIn("local try ran", p.stdout)
        self.assertFalse(self.log.exists())
        self.assertNotIn("last_try", self.lab.state("alpha"))


class TryChecklistEdgesTest(unittest.TestCase):
    """The checklist's edges: what a mark is tied to, and what a bad command leaves behind."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.lab = lab = Lab(Path(self._tmp.name))
        lab.spec("alpha", approve=False)
        self.spec_path = lab.root / ".stip/drafts/alpha/spec.json"
        data = json.loads(self.spec_path.read_text())
        data["try"] = {"command": "python3 -c pass", "scenarios": ["it runs", "it fails well"]}
        self.spec_path.write_text(json.dumps(data))
        lab.stip("approve", "alpha")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def build(self) -> None:
        self.lab.plan(alpha=["right"])
        self.lab.stip("run")
        self.assertEqual(self.lab.state("alpha")["status"], "pr")

    def checks(self) -> list[dict]:
        model = json.loads(self.lab.stip("status", "--json").stdout)
        return next(x for x in model["specs"] if x["id"] == "alpha")["try"]["checks"]

    def states(self) -> list[str]:
        return [c["state"] for c in self.checks()]

    def test_every_scenario_is_untried_before_any_mark(self):
        self.build()
        self.assertEqual(self.checks(), [
            {"n": 1, "scenario": "it runs", "state": "untried", "note": "", "at": None},
            {"n": 2, "scenario": "it fails well", "state": "untried", "note": "", "at": None}])

    def test_a_mark_replaces_the_one_before_and_ok_drops_the_note(self):
        self.build()
        self.lab.stip("try", "alpha", "--failed", "1", "--note", "it crashed")
        self.lab.stip("try", "alpha", "--ok", "1")
        first = self.checks()[0]
        self.assertEqual((first["state"], first["note"]), ("ok", ""))
        events = [h["event"] for h in self.lab.state("alpha")["history"]]
        self.assertIn("try check 1 failed: it crashed", events)
        self.assertIn("try check 1 ok", events)

    def test_a_mark_that_makes_no_sense_is_refused(self):
        self.build()
        for args in (["--ok", "1", "--failed", "2", "--note", "x"], ["--ok", "1", "--note", "x"], ["--note", "x"],
                     ["--ok", "one"], ["--failed", "1", "--note", "  "], ["--ok", "1", "--run"]):
            p = self.lab.stip("try", "alpha", *args, check=False)
            self.assertEqual(p.returncode, 1, args)
            self.assertTrue(p.stderr.strip(), args)
        self.assertEqual(self.states(), ["untried", "untried"])

    def test_a_spec_without_a_pr_cannot_be_ticked(self):
        p = self.lab.stip("try", "alpha", "--ok", "1", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("no PR", p.stderr)
        self.assertNotIn("try_checks", self.lab.state("alpha"))

    def test_a_mark_belongs_to_its_scenario_text(self):
        self.build()
        self.lab.stip("try", "alpha", "--ok", "1")
        self.lab.stip("try", "alpha", "--ok", "2")
        wt = Path(self.lab.state("alpha")["worktree"])
        p = wt / ".stip/specs/alpha/spec.json"
        data = json.loads(p.read_text())
        data["try"]["scenarios"][1] = "it fails with a message"
        p.write_text(json.dumps(data))
        self.assertEqual(self.states(), ["ok", "untried"])
        out = self.lab.stip("accept", "alpha", check=False)
        self.assertEqual(out.returncode, 1)
        self.assertIn("it fails with a message", out.stderr)

    def test_a_rejection_clears_the_marks(self):
        self.build()
        self.lab.stip("try", "alpha", "--ok", "1")
        self.lab.stip("try", "alpha", "--failed", "2", "--note", "no message")
        out = self.lab.stip("reject", "alpha", "not ready").stdout
        self.assertIn("no message", out)
        st = self.lab.state("alpha")
        self.assertFalse(st.get("try_checks"))
        self.assertIn("2. it fails well: no message", st["rejection"])
        self.assertNotIn("it runs", st["rejection"])

    def test_a_rejection_without_a_failed_scenario_is_the_reason_alone(self):
        self.build()
        self.lab.stip("try", "alpha", "--ok", "1")
        self.lab.stip("reject", "alpha", "not ready")
        self.assertEqual(self.lab.state("alpha")["rejection"], "not ready")

    def test_an_empty_reason_merges_nothing(self):
        self.build()
        p = self.lab.stip("accept", "alpha", "--reason", " ", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertEqual(self.lab.state("alpha")["status"], "pr")

    def test_a_try_kit_that_cannot_be_read_does_not_skip_the_checklist(self):
        self.build()
        kit = Path(self.lab.state("alpha")["worktree"]) / ".stip/specs/alpha/spec.json"
        good = json.loads(kit.read_text())
        for bad in ("{not json", "[]", json.dumps({**good, "try": "soon"}),
                    json.dumps({**good, "try": {"scenarios": "it runs"}})):
            kit.write_text(bad)
            p = self.lab.stip("accept", "alpha", check=False)
            self.assertEqual(p.returncode, 1, bad)
            self.assertIn("--reason", p.stderr, bad)
            self.assertNotIn("Traceback", p.stderr, bad)
            self.assertEqual(self.lab.state("alpha")["status"], "pr", bad)
            self.lab.stip("status", "--json")  # the monitor still reads the spec
        self.lab.stip("reject", "alpha", "the kit is broken")  # sending it back needs no kit
        self.assertEqual(self.lab.state("alpha")["rejection"], "the kit is broken")

    def test_a_reason_merges_a_spec_whose_try_kit_cannot_be_read(self):
        self.build()
        kit = Path(self.lab.state("alpha")["worktree"]) / ".stip/specs/alpha/spec.json"
        kit.write_text("{not json")
        self.lab.stip("accept", "alpha", "--reason", "checked by hand")
        events = [h["event"] for h in self.lab.state("alpha")["history"]]
        self.assertEqual(events[-2:], ["merged with an unreadable try kit: checked by hand", "merged by the human"])

    def test_a_reason_with_every_scenario_ok_is_not_recorded_as_a_merge_without_a_try(self):
        self.build()
        self.lab.stip("try", "alpha", "--ok", "1")
        self.lab.stip("try", "alpha", "--ok", "2")
        self.lab.stip("accept", "alpha", "--untried", "the demo went well")
        events = [h["event"] for h in self.lab.state("alpha")["history"]]
        self.assertFalse([e for e in events if e.startswith("merged without a try")], events)
        self.assertEqual(events[-2:], ["merged with 0 try checks not ok: the demo went well", "merged by the human"])
        sys.path.insert(0, str(self.lab.root / ".stip"))
        import stip
        self.assertEqual(stip.try_record(stip.Stip(self.lab.root), "alpha"),
                         "merged with 0 try checks not ok: the demo went well")

    def test_a_merge_with_a_reason_shows_in_the_promotion_record(self):
        self.build()
        self.lab.stip("try", "alpha", "--ok", "1")
        self.lab.stip("accept", "alpha", "--reason", "seen on staging")
        events = [h["event"] for h in self.lab.state("alpha")["history"]]
        self.assertEqual(events[-2:], ["merged with 1 try checks not ok: seen on staging", "merged by the human"])
        sys.path.insert(0, str(self.lab.root / ".stip"))
        import stip
        engine = stip.Stip(self.lab.root)
        self.assertEqual(stip.try_record(engine, "alpha"), "merged with 1 try checks not ok: seen on staging")


if __name__ == "__main__":
    unittest.main()
