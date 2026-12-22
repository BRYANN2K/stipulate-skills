"""The tech lead's commands typed while a run works on the same spec: what they wrote stays."""
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import FAKE, Lab, stip  # noqa: E402
from test_stip3_rebuild import FAKE_GH, HELD_BUILDER  # noqa: E402

SCENARIO = "Open / and read hi."


class TakenOverTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.gh_log = self.tmp / "gh.jsonl"
        self.run_process: subprocess.Popen | None = None

    def tearDown(self) -> None:
        if self.run_process and self.run_process.poll() is None:
            self.run_process.kill()
            self.run_process.communicate()
        self._tmp.cleanup()

    def lab(self, **cfg) -> Lab:
        held = self.tmp / "held.py"
        held.write_text(HELD_BUILDER)
        lab = Lab(self.tmp, ci_poll_s=0.1, ci_wait_s=60, agents={
            "builder": [sys.executable, str(held), str(FAKE)], "reviewer": [sys.executable, str(FAKE), "reviewer"]}, **cfg)
        bin_dir, origin = self.tmp / "bin", self.tmp / "origin.git"
        bin_dir.mkdir()
        (bin_dir / "gh").write_text(FAKE_GH)
        (bin_dir / "gh").chmod(0o755)
        lab.env.update(PATH=f"{bin_dir}:{lab.env['PATH']}", FAKE_GH_LOG=str(self.gh_log))
        subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
        lab.git("remote", "add", "origin", str(origin))
        lab.git("push", "-q", "origin", "dev")
        lab.plan(alpha=["right"] * 4, beta=["right"] * 4)
        self.ci("pending")
        return lab

    def ci(self, bucket: str) -> None:
        Path(f"{self.gh_log}.ci").write_text(bucket)

    def let(self, sid: str) -> None:
        """The builder of the spec goes on; before that, it waits."""
        (self.tmp / f"go.{sid}").write_text("")

    def gh(self, *head: str) -> list[list[str]]:
        calls = [json.loads(x) for x in self.gh_log.read_text().splitlines()] if self.gh_log.exists() else []
        return [c for c in calls if c[:len(head)] == list(head)]

    def start(self, lab: Lab) -> None:
        self.run_process = subprocess.Popen([sys.executable, str(lab.root / ".stip/stip.py"), "run"], cwd=lab.root, env=lab.env,
                                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def end(self) -> str:
        out = self.run_process.communicate(timeout=90)[0]
        self.assertEqual(self.run_process.returncode, 0, out)
        return out

    def wait_for(self, what, message: str) -> None:
        deadline = time.time() + 60
        while not what():
            self.assertLess(time.time(), deadline, message)
            time.sleep(0.05)

    def followed(self, lab: Lab, scenarios: bool = False) -> None:
        """A run follows the CI of alpha's pull request, which is pending."""
        lab.spec("alpha", approve=not scenarios)
        if scenarios:
            p = lab.root / ".stip/drafts/alpha/spec.json"
            p.write_text(json.dumps({**json.loads(p.read_text()), "try": {"command": "true", "scenarios": [SCENARIO]}}))
            lab.stip("approve", "alpha")
        self.let("alpha")
        self.start(lab)
        self.wait_for(lambda: (lab.state("alpha").get("ci") or {}).get("checks"), "the CI was not read")

    def events(self, lab: Lab) -> list[str]:
        return [h["event"] for h in lab.state("alpha")["history"]]

    def test_a_spec_rejected_while_its_ci_is_followed_stays_rejected(self):
        lab = self.lab()
        self.followed(lab)
        lab.stip("reject", "alpha", "wrong unit")
        self.ci("fail")  # red checks of a rejected pull request: no paid fix
        out = self.end()
        self.assertIn("alpha: rejected by the tech lead: this run lets it go", out)
        self.assertEqual((lab.state("alpha")["status"], self.events(lab)[-1]), ("rejected", "rejected"))
        self.assertEqual(lab.state("alpha")["attempts"], 1)

    def test_rejected_and_approved_while_its_ci_is_followed_it_is_built_again_in_the_same_run(self):
        lab = self.lab()
        lab.spec("beta")
        self.followed(lab)
        lab.stip("reject", "alpha", "wrong unit")
        lab.stip("approve", "alpha")
        self.ci("pass")
        self.let("beta")
        out = self.end()
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["ci"]["state"]), ("pr", True, "pass"), out)
        self.assertEqual([b["branch"] for b in st["previous_builds"]], ["rejected/alpha-1"])
        self.assertEqual(len(self.gh("pr", "close")), 1)
        self.assertEqual(out.count("alpha: started"), 2, out)

    def test_a_spec_merged_while_its_ci_is_followed_stays_merged(self):
        lab = self.lab()
        self.followed(lab)
        lab.stip("accept", "alpha")
        out = self.end()
        self.assertIn("alpha: merged by the tech lead: this run lets it go", out)
        self.assertEqual((lab.state("alpha")["status"], self.events(lab)[-1]), ("merged", "merged by the human"))

    def test_a_scenario_ticked_while_the_ci_is_followed_stays_ticked(self):
        lab = self.lab()
        self.followed(lab, scenarios=True)
        lab.stip("try", "alpha", "--run", "--local")
        lab.stip("try", "alpha", "--ok", "1")
        self.ci("pass")
        self.end()
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["ci"]["state"]), ("pr", "pass"))
        self.assertEqual((st["try_checks"]["1"]["state"], st["last_try"]["where"]), ("ok", "local"))
        self.assertEqual(self.events(lab)[-3:], ["tried by the human", "try check 1 ok", "CI pass"])
        lab.stip("accept", "alpha")  # nothing left to tick

    def test_a_spec_rejected_while_it_is_built_stays_rejected_and_opens_no_pull_request(self):
        lab = self.lab()
        lab.spec("alpha")
        self.start(lab)
        self.wait_for((self.tmp / "at.alpha").exists, "no builder started")
        lab.stip("reject", "alpha", "wrong unit")
        self.let("alpha")
        out = self.end()
        self.assertIn("alpha: rejected by the tech lead: this run lets it go", out)
        self.assertEqual((lab.state("alpha")["status"], self.events(lab)[-1]), ("rejected", "rejected"))
        self.assertEqual(self.gh("pr", "create"), [])


class CatchUpTest(unittest.TestCase):
    """The state in a worker's memory against the one on disk."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.lab = Lab(Path(self._tmp.name))
        self.s = stip.Stip(self.lab.root)
        self.st = {"id": "alpha", "status": "pr", "cost_usd": 1.0, "qa": [], "history": [{"at": "1", "event": "draft pr"}]}
        self.s.save("alpha", self.st, "CI pending")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def beside(self, **changes) -> None:
        """What a command of the tech lead, another process, writes meanwhile."""
        disk = self.lab.state("alpha")
        disk["history"].append({"at": "2", "event": "theirs"})
        (self.lab.root / ".stip/state/alpha.json").write_text(json.dumps({**disk, **changes}))

    def test_what_both_wrote_is_kept(self):
        with self.s.hold("alpha", "pr"):
            st = self.s.load("alpha")
            st["cost_usd"] += 0.5  # an agent step
            st["attempts"] = 2
            self.beside(cost_usd=1.25, qa=[{"recipe": "qa/scenarios"}], answers=[{"text": "yes"}])
            self.s.save("alpha", st, "ours")
            self.s.save("alpha", st, "ours again")
        disk = self.lab.state("alpha")
        self.assertEqual((disk["cost_usd"], disk["attempts"]), (1.75, 2))
        self.assertEqual((disk["qa"], disk["answers"]), ([{"recipe": "qa/scenarios"}], [{"text": "yes"}]))
        self.assertEqual([h["event"] for h in disk["history"]], ["draft pr", "CI pending", "theirs", "ours", "ours again"])

    def test_what_a_command_removed_stays_removed(self):
        with self.s.hold("alpha", "pr"):
            st = self.s.load("alpha")
            disk = {k: v for k, v in self.lab.state("alpha").items() if k != "qa"}
            (self.lab.root / ".stip/state/alpha.json").write_text(json.dumps(disk))
            self.s.save("alpha", st, "ours")
        self.assertNotIn("qa", self.lab.state("alpha"))

    def test_another_status_is_never_written_over(self):
        for write in (lambda st: self.s.save("alpha", st, "ours"), lambda st: self.s.write("alpha", st)):
            with self.s.hold("alpha", "pr"):
                st = self.s.load("alpha")
                self.beside(status="rejected")
                with self.assertRaises(stip.TakenOver):
                    write(st)
            self.assertEqual(self.lab.state("alpha")["status"], "rejected")
            self.beside(status="pr")
        with self.assertRaises(stip.TakenOver):  # changed before the worker started
            with self.s.hold("alpha", "building"):
                self.fail("held")

    def test_only_the_worker_that_holds_the_spec_catches_up(self):
        with self.s.hold("alpha", "pr"):
            self.s.save("beta", {"id": "beta", "status": "approved"}, "approved")
        st = self.lab.state("alpha")
        self.beside(status="rejected")
        self.s.save("alpha", {**st, "status": "merged"}, "a command")  # no hold: commands decide
        self.assertEqual(self.lab.state("alpha")["status"], "merged")


if __name__ == "__main__":
    unittest.main()
