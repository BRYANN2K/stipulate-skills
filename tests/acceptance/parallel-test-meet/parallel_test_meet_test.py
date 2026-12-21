"""Acceptance tests for parallel-test-meet: the fake agent's meeting, and the parallel test that uses it."""
import json
import os
import re
import subprocess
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
FAKE = ROOT / "tests" / "fixtures" / "stip3_fake_agent.py"
ENGINE_TESTS = ROOT / "tests" / "test_stip3_engine.py"
TEST_NAME = "test_disjoint_specs_run_in_parallel_and_overlapping_ones_wait"
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_NOSYSTEM": "1"}


class Meeting(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="meet-"))
        self.plan = self.tmp / "plan" / "plan.json"
        self.plan.parent.mkdir()

    def write_plan(self, **plan) -> None:
        self.plan.write_text(json.dumps(plan))

    def start(self, sid: str) -> subprocess.Popen:
        repo = self.tmp / sid
        repo.mkdir()
        env = {**os.environ, **GIT_ENV, "FAKE_PLAN": str(self.plan), "STIP_SPEC": sid}
        subprocess.run(["git", "init", "-q"], cwd=repo, env=env, check=True)
        subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "init"], cwd=repo, env=env, check=True)
        p = subprocess.Popen([sys.executable, str(FAKE), "builder"], cwd=repo, env=env,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        p.stdin.write("Build the spec.\n")
        p.stdin.close()
        return p

    def finish(self, p: subprocess.Popen) -> None:
        p.wait(timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr.read())

    def lines(self) -> dict:
        log = self.plan.with_name("calls.jsonl")
        return {c["sid"]: c for c in map(json.loads, log.read_text().splitlines()) if c["role"] == "builder"}

    def test_ac1_two_listed_builders_meet(self):
        self.write_plan(meet=["alpha", "beta"], meet_timeout=20)
        alpha, beta = self.start("alpha"), self.start("beta")
        self.finish(alpha)
        self.finish(beta)
        lines = self.lines()
        self.assertIs(lines["alpha"].get("met"), True, lines)
        self.assertIs(lines["beta"].get("met"), True, lines)

    def test_ac2_a_lone_builder_gives_up(self):
        self.write_plan(meet=["alpha", "beta"], meet_timeout=2)
        t0 = time.time()
        self.finish(self.start("alpha"))
        self.assertGreaterEqual(time.time() - t0, 2)
        self.assertIs(self.lines()["alpha"].get("met"), False)

    def test_ac3_an_unlisted_builder_does_not_wait(self):
        self.write_plan(meet=["alpha", "beta"], meet_timeout=20)
        t0 = time.time()
        self.finish(self.start("gamma"))
        self.assertLess(time.time() - t0, 10)
        self.assertNotIn("met", self.lines()["gamma"])


class ParallelTestUnderLoad(unittest.TestCase):
    def test_ac4_the_source_checks_the_meeting_not_the_clock(self):
        source = ENGINE_TESTS.read_text()
        m = re.search(rf"    def {TEST_NAME}\(self\):\n(.*?)(?=\n    def |\Z)", source, re.S)
        self.assertIsNotNone(m, f"{TEST_NAME} not found")
        body = m.group(1)
        self.assertIn("met", body)
        self.assertNotRegex(body, r"\[\"(start|end)\"\]")
        self.assertNotIn("delay", body)

    def test_ac4_the_parallel_test_passes_while_every_cpu_is_busy(self):
        burners = [subprocess.Popen([sys.executable, "-c", "while True: pass"])
                   for _ in range(os.cpu_count() or 2)]
        try:
            p = subprocess.run([sys.executable, "-m", "unittest", f"test_stip3_engine.EngineTest.{TEST_NAME}"],
                               cwd=ROOT / "tests", capture_output=True, text=True, timeout=600)
        finally:
            for b in burners:
                b.kill()
            for b in burners:
                b.wait()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
