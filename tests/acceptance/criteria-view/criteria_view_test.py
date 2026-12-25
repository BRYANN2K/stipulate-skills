"""Acceptance tests for criteria-view: the criteria check on the cockpit's screens, and the keys that settle a held spec.

The cockpit is built once, then run with `--once --keys` against a fake engine that prints a fixed `status --json`.
"""
import importlib.util
import json
import re
import shutil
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
COCKPIT = ROOT / "packages" / "cockpit"
_spec = importlib.util.spec_from_file_location("cockpit_qa_test", ROOT / "tests/acceptance/cockpit-qa/cockpit_qa_test.py")
qa_test = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(qa_test)  # its fake engine and its spec

HEAD = "1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b"
HELD = {"id": "AC-1", "verdict": "held", "quote": "", "readings": [], "evidence": "it printed 42"}
MISS = {"id": "AC-2", "verdict": "not held", "quote": "exit 2", "readings": [], "evidence": "it exits 0, twice"}
UNCLEAR = {"id": "AC-3", "verdict": "unclear", "quote": "an invalid address", "evidence": "the empty address is accepted",
           "readings": ["empty is invalid", "empty means the default"]}
NOBODY = {"id": "AC-4", "verdict": "not proven", "quote": "", "readings": [], "evidence": "needs a Mac"}


def check(*criteria: dict, held_back: str = "criteria", opened: str = "", reason: str = "AC-2 is not held", notes=()) -> dict:
    return {"head": HEAD, "at": "2026-12-25T02:00:00", "runs": 1 if criteria else 0, "reason": reason, "criteria": list(criteria),
            "notes": list(notes), "held_back": held_back, "opened_anyway": opened}


def parked(cc: dict, **more) -> dict:
    return qa_test.spec(checks=(), status="parked", label="held", glyph="!", colour="red", stage=1, pr="", pr_label="", proven=False,
                        question="No pull request: AC-2 is not held.", detail="“No pull request: AC-2 is not held.”",
                        unproven_reason="", ci={"state": "none", "checks": []}, criteria_check=cc, **more)


@unittest.skipUnless(shutil.which("go"), "Go is needed to build the cockpit")
class CriteriaViewTest(unittest.TestCase):
    frame = qa_test.CockpitQaTest.frame

    @classmethod
    def setUpClass(cls) -> None:
        qa_test.CockpitQaTest.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def block(self, screen: str) -> str:
        """The CRITERIA CHECK block, its lines put back together."""
        self.assertIn("CRITERIA CHECK", screen)
        lines = screen.split("CRITERIA CHECK", 1)[1].split("PROVEN BY THE ENGINE", 1)[0]
        return " ".join(re.sub(r"[│┃|].*", "", line.lstrip("│┃| ")) for line in lines.splitlines())

    def test_ac1_each_verdict_with_what_you_need_to_decide(self) -> None:
        screen, _ = self.frame("p", parked(check(HELD, MISS, UNCLEAR, NOBODY, notes=["slow on a big file"])), width=200)
        block = " ".join(self.block(screen).split())
        self.assertIn("on 1a2b3c4d5e", block)
        self.assertRegex(block, r"✓ AC-1 held")
        self.assertRegex(block, r"✗ AC-2 not held · “exit 2”.*it exits 0, twice")
        self.assertRegex(block, r"\? AC-3 unclear · “an invalid address”.*empty is invalid.*empty means the default")
        self.assertRegex(block, r"\? AC-4 not proven.*needs a Mac")
        self.assertIn("slow on a big file", block)

    def test_ac2_a_held_spec_does_not_look_like_a_builders_question(self) -> None:
        screen, _ = self.frame("p", parked(check(HELD, MISS)))
        self.assertIn("held back: no pull request", screen.splitlines()[0])
        self.assertNotIn("the builder parked", screen)
        home, _ = self.frame("down,up", parked(check(HELD, MISS)))
        self.assertIn("held back", home)
        screen, _ = self.frame("p", parked(check(held_back="tests", reason="the attempt budget (6) ran out")))
        self.assertIn("the attempt budget (6) ran out", self.block(screen))

    def test_ac3_o_opens_the_pr_anyway_with_a_reason(self) -> None:
        _, calls = self.frame("p,o,the demo is tomorrow,enter", parked(check(HELD, MISS)))
        self.assertEqual(calls, [["open", "alpha", "the demo is tomorrow"]])
        for keys in ("p,o", "p,o,enter", "p,o,wait,esc"):
            _, calls = self.frame(keys, parked(check(HELD, MISS)))
            self.assertEqual(calls, [], keys)
        _, calls = self.frame("p,o,ship it,enter", parked(check(held_back="tests")))
        self.assertEqual(calls, [["open", "alpha", "ship it"]])

    def test_ac4_s_says_it_is_fine_as_it_is(self) -> None:
        _, calls = self.frame("p,s,empty means the default,enter", parked(check(HELD, UNCLEAR)))
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][:2], ["answer", "alpha"])
        self.assertEqual(sorted(calls[0][2:]), ["--as-is", "empty means the default"])
        _, calls = self.frame("p,a,return 2,enter", parked(check(HELD, MISS)))
        self.assertEqual(calls, [["answer", "alpha", "return 2"]])
        _, calls = self.frame("p,s,fine,enter", parked(check(held_back="tests")))
        self.assertFalse([c for c in calls if "--as-is" in c], "red tests cannot be fine as they are")
        screen, _ = self.frame("p", parked(check(HELD, MISS)), width=200)
        bar = screen.splitlines()[-2:]
        self.assertTrue(any("open anyway" in x and "answer" in x for x in bar), bar)

    def test_ac5_merging_after_a_ci_fix_that_broke_a_criterion_asks_why(self) -> None:
        broken = qa_test.spec(proven=False, unproven_reason="after the CI fix, AC-2 is not held", criteria_check=check(HELD, MISS, held_back=""))
        screen, calls = self.frame("p,m", broken)
        self.assertEqual(calls, [])
        self.assertIn("AC-2 is not held", screen)
        _, calls = self.frame("p,m,fixed by hand,enter", broken)
        self.assertEqual(calls, [["accept", "alpha", "--reason", "fixed by hand"]])

    def test_ac6_a_pr_opened_anyway_says_why_and_merges_without_asking_again(self) -> None:
        opened = qa_test.spec(proven=False, unproven_reason="AC-2 is not held",
                              criteria_check=check(HELD, MISS, held_back="", opened="the demo is tomorrow"))
        screen, _ = self.frame("p", opened)
        self.assertIn("the demo is tomorrow", self.block(screen))
        _, calls = self.frame("p,m", opened)
        self.assertEqual(calls, [["accept", "alpha"]])

    def test_ac7_without_a_check_the_screen_is_the_same(self) -> None:
        for more in ({}, {"criteria_check": None}):
            screen, _ = self.frame("p", qa_test.spec(evidence=qa_test.EVIDENCE, **more))
            self.assertNotIn("CRITERIA CHECK", screen)
        plain = {**parked(check()), "criteria_check": None, "label": "parked", "question": "Which colour?"}
        screen, calls = self.frame("p,o", plain)
        self.assertIn("parked: a question waits for you", screen.splitlines()[0])
        self.assertIn("Which colour?", screen)
        self.assertFalse([c for c in calls if c[:1] == ["open"]])

    def test_ac8_the_help_and_the_readme(self) -> None:
        screen, _ = self.frame("p,h", parked(check(HELD, MISS)))
        self.assertIn("open the PR anyway", screen)
        self.assertIn("held back", (COCKPIT / "README.md").read_text())


class MonitorTest(unittest.TestCase):
    def test_ac9_the_engines_label_says_held(self) -> None:
        sys.path[:0] = [str(ROOT / "tests")]
        from test_stip3_engine import Lab
        with tempfile.TemporaryDirectory() as d:
            lab = Lab(Path(d))
            lab.spec("alpha")
            lab.spec("beta", files=["src/beta.py"])
            for sid, more in (("alpha", {"criteria_check": check(HELD, MISS)}), ("beta", {})):
                path = lab.root / ".stip/state" / f"{sid}.json"
                path.write_text(json.dumps({**json.loads(path.read_text()), "status": "parked", "question": "why?", **more}))
            labels = {s["id"]: s["label"] for s in json.loads(lab.stip("status", "--json").stdout)["specs"]}
            self.assertEqual(labels["alpha"], "held")
            self.assertNotEqual(labels["beta"], "held")
            screen = lab.stip("tui", "--simple", "--once").stdout
            self.assertRegex(screen, r"(?m)alpha\s+held\b")


if __name__ == "__main__":
    unittest.main()
