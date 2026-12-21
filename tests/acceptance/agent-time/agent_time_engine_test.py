"""Acceptance tests for agent-time, engine side: time.agents and time.total in status --json, Large diff kept private."""
import json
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


class AgentTimeEngineTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def spec_view(self, lab: Lab, sid: str) -> dict:
        model = json.loads(lab.stip("status", "--json").stdout)
        return next(s for s in model["specs"] if s["id"] == sid)

    def edit_state(self, lab: Lab, sid: str, **fields) -> None:
        p = lab.root / ".stip/state" / f"{sid}.json"
        st = json.loads(p.read_text())
        st.update(fields)
        p.write_text(json.dumps(st))

    def test_ac1_the_agents_time_is_the_sum_of_the_steps(self):
        lab = Lab(self.tmp)
        lab.spec("alpha")
        lab.plan(alpha=["wrong", "right"])
        lab.stip("run")
        steps = sorted((lab.root / ".stip/state/alpha/steps").iterdir())
        self.assertGreaterEqual(len(steps), 3, [p.name for p in steps])
        seconds = sum(float(json.loads((p / "meta.json").read_text()).get("seconds") or 0) for p in steps)
        t = self.spec_view(lab, "alpha").get("time")
        self.assertIsInstance(t, dict, "no time in status --json")
        self.assertAlmostEqual(float(t["agents"]), seconds, delta=0.5)
        lab.spec("beta")
        self.assertIsNone(self.spec_view(lab, "beta").get("time"), "a spec that has not started has a time")

    def test_ac2_the_total_stops_when_the_spec_is_ready(self):
        lab = Lab(self.tmp)
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        self.edit_state(lab, "alpha", status="pr", started_at="2026-12-20T10:00:00", finished_at="2026-12-20T10:25:00",
                        ci={"state": "pass", "checks": [], "at": "2026-12-20T10:40:00"})
        self.assertAlmostEqual(float(self.spec_view(lab, "alpha")["time"]["total"]), 2400, delta=1)
        self.edit_state(lab, "alpha", ci={"state": "none", "checks": []})
        self.assertAlmostEqual(float(self.spec_view(lab, "alpha")["time"]["total"]), 1500, delta=1)
        hour_ago = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 3600))
        self.edit_state(lab, "alpha", status="parked", question="Return 42 or 43? Recommended: 42.",
                        started_at=hour_ago, finished_at=None)
        self.assertAlmostEqual(float(self.spec_view(lab, "alpha")["time"]["total"]), 3600, delta=120)
        self.edit_state(lab, "alpha", status="pr", finished_at="2026-12-20T10:25:00", started_at=hour_ago,
                        ci={"state": "pending", "checks": []})
        self.assertAlmostEqual(float(self.spec_view(lab, "alpha")["time"]["total"]), 3600, delta=120)

    def test_ac4_large_diff_stays_private(self):
        lab = Lab(self.tmp, max_diff_lines=1)
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertGreater(st.get("diff_lines", 0), 1, "the test needs a diff over the limit")
        public = (lab.root / st["pr"]).read_text()
        self.assertNotIn("Large diff", public)
        self.assertIn("Large diff", (lab.root / ".stip/state/alpha/notes.md").read_text())

    def test_ac5_the_docs(self):
        doc = (ROOT / "docs" / "stip3.md").read_text()
        section = doc.split("\n## For tools and bots\n", 1)[1].split("\n## ", 1)[0]
        for word in ("time.agents", "time.total"):
            self.assertIn(word, section)


if __name__ == "__main__":
    unittest.main()
