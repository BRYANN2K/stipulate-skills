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


if __name__ == "__main__":
    unittest.main()
