"""Acceptance tests for try-checklist: try --ok / --failed, try.checks in status --json, and accept with all ok or a reason."""
import json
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

SCENARIOS = ["answer() returns 42", "the docs say how to call it", "Failure case: a wrong import is explained"]


class TryChecklistTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.lab = Lab(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def built(self, *sids: str, scenarios=SCENARIOS) -> None:
        """Each spec with a try kit, built to a local PR."""
        for sid in sids:
            self.lab.spec(sid, approve=False)
            p = self.lab.root / ".stip/drafts" / sid / "spec.json"
            data = json.loads(p.read_text())
            data["try"] = {"command": f"python3 -c 'print(42)'", "scenarios": list(scenarios)}
            p.write_text(json.dumps(data, indent=2))
            self.lab.stip("approve", sid)
        self.lab.plan(**{sid: ["right"] for sid in sids})
        self.lab.stip("run")
        for sid in sids:
            self.assertEqual(self.lab.state(sid)["status"], "pr", sid)

    def checks(self, sid: str) -> list[dict]:
        model = json.loads(self.lab.stip("status", "--json").stdout)
        spec = next(s for s in model["specs"] if s["id"] == sid)
        return spec["try"].get("checks")

    def test_ac1_a_scenario_ticked_ok_shows_in_status_json(self):
        self.built("alpha")
        self.lab.stip("try", "alpha", "--ok", "1")
        checks = self.checks("alpha")
        self.assertIsInstance(checks, list, "no try.checks in status --json")
        self.assertEqual([c["n"] for c in checks], [1, 2, 3])
        self.assertEqual([c["scenario"] for c in checks], SCENARIOS)
        self.assertEqual([c["state"] for c in checks], ["ok", "untried", "untried"])
        self.assertTrue(checks[0]["at"])
        self.assertIn("note", checks[1])

    def test_ac2_a_failed_scenario_keeps_its_note_and_bad_marks_are_refused(self):
        self.built("alpha")
        self.lab.stip("try", "alpha", "--failed", "2", "--note", "the next event was lost")
        before = self.checks("alpha")
        self.assertEqual((before[1]["state"], before[1]["note"]), ("failed", "the next event was lost"))
        for args in (["--failed", "3"], ["--ok", "9"], ["--ok", "0"]):
            p = self.lab.stip("try", "alpha", *args, check=False)
            self.assertEqual(p.returncode, 1, args)
            self.assertTrue((p.stdout + p.stderr).strip(), f"{args}: no reason given")
        self.assertEqual(self.checks("alpha"), before)

    def test_ac3_an_agent_cannot_tick(self):
        self.built("alpha")
        p = self.lab.stip("try", "alpha", "--ok", "1", check=False, env={**self.lab.env, "STIP_AGENT": "builder"})
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertEqual(self.checks("alpha")[0]["state"], "untried")

    def test_ac4_accept_refuses_while_a_scenario_is_not_ok(self):
        self.built("alpha")
        self.lab.stip("try", "alpha", "--ok", "1")
        self.lab.stip("try", "alpha", "--failed", "2", "--note", "the docs are silent")
        p = self.lab.stip("accept", "alpha", check=False)
        out = p.stdout + p.stderr
        self.assertEqual(p.returncode, 1, out)
        self.assertIn("the docs are silent", out)
        self.assertIn(SCENARIOS[1], out)
        self.assertIn(SCENARIOS[2], out)
        self.assertIn("--reason", out)
        self.assertEqual(self.lab.state("alpha")["status"], "pr")
        self.built("beta", scenarios=[])
        self.lab.stip("accept", "beta")  # nothing to tick: merges as before
        self.assertEqual(self.lab.state("beta")["status"], "merged")

    def test_ac5_all_ok_or_a_reason_merges(self):
        self.built("alpha", "beta", "gamma")
        for n in ("1", "2", "3"):
            self.lab.stip("try", "alpha", "--ok", n)
        self.lab.stip("accept", "alpha")
        self.assertEqual(self.lab.state("alpha")["status"], "merged")
        self.lab.stip("accept", "beta", "--reason", "checked on staging")
        beta = self.lab.state("beta")
        self.assertEqual(beta["status"], "merged")
        events = [h["event"] for h in beta["history"]]
        self.assertIn("merged with 3 try checks not ok: checked on staging", events)
        self.lab.stip("accept", "gamma", "--untried", "no time")
        gamma = self.lab.state("gamma")
        self.assertEqual(gamma["status"], "merged")
        self.assertTrue(any("no time" in h["event"] for h in gamma["history"]))

    def test_ac6_reject_carries_the_failed_scenarios(self):
        self.built("alpha")
        self.lab.stip("try", "alpha", "--failed", "2", "--note", "the docs are silent")
        self.lab.stip("reject", "alpha", "not ready")
        st = self.lab.state("alpha")
        rejection = st.get("rejection", "")
        self.assertIn("not ready", rejection)
        self.assertIn(SCENARIOS[1], rejection)
        self.assertIn("the docs are silent", rejection)

    def test_ac7_try_shows_the_marks_and_the_docs_explain_them(self):
        self.built("alpha")
        self.lab.stip("try", "alpha", "--ok", "1")
        self.lab.stip("try", "alpha", "--failed", "2", "--note", "the docs are silent")
        out = self.lab.stip("try", "alpha").stdout
        lines = {n: next((x for x in out.splitlines() if s in x), "") for n, s in enumerate(SCENARIOS, 1)}
        self.assertIn("✓", lines[1], out)
        self.assertIn("✗", lines[2])
        self.assertIn("the docs are silent", out)
        self.assertIn("·", lines[3])
        doc = (ROOT / "docs" / "stip3.md").read_text()
        section = doc.split("## Trying a PR", 1)[1].split("\n## ", 1)[0]
        for word in ("--ok", "--failed", "try.checks", "--reason"):
            self.assertIn(word, section)


if __name__ == "__main__":
    unittest.main()
