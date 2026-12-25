"""Acceptance tests for criteria-check: with `agents.checker`, a pull request opens only once every criterion is held.

The checker is a scripted stand-in that answers in plain text, as `codex exec` does. Where GitHub matters, it is the fake one of ci-fix.
"""
import json
import os
import re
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
sys.path[:0] = [str(ROOT / "tests" / "acceptance" / "ci-fix"), str(ROOT / "tests")]
import ci_fix_test  # noqa: E402
from test_stip3_engine import Lab  # noqa: E402

LIMIT = "ERROR: You've hit your usage limit. Upgrade your plan or try again later."
FIRST = "When a caller asks for the answer, the system shall return 42."
SECOND = "If the caller gives a name, then the system shall refuse an invalid name."

# Plays one entry of checks.json per call, the last one again after that. An entry is the JSON it answers, or
# {"say": ..., "exit": n} for a checker that gives no verdict. "{wt}" in an answer becomes the folder it runs in.
CHECKER = r'''
import json, os, subprocess, sys
from pathlib import Path
d = Path(os.environ["CHECKER_DIR"])
prompt = sys.stdin.read()
log = d / "checks.jsonl"
n = len(log.read_text().splitlines()) if log.exists() else 0
head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
with log.open("a") as f:
    f.write(json.dumps({"prompt": prompt, "cwd": os.getcwd(), "head": head, "agent": os.environ.get("STIP_AGENT")}) + "\n")
plan = json.loads((d / "checks.json").read_text())
play = plan[min(n, len(plan) - 1)]
if "say" in play:
    print(play["say"], file=sys.stderr)
    sys.exit(play["exit"])
Path("left-by-the-checker.txt").write_text("a file it forgot\n")
print("I used the product.\n\n" + json.dumps(play).replace("{wt}", os.getcwd()))
'''


def held(ac: str = "AC-1", evidence: str = "ran answer(), it printed 42") -> dict:
    return {"id": ac, "verdict": "held", "quote": "", "readings": [], "evidence": evidence}


def missed(ac: str = "AC-1", quote: str = "shall return 42", evidence: str = "answer('x') printed 41, twice") -> dict:
    return {"id": ac, "verdict": "not held", "quote": quote, "readings": [], "evidence": evidence}


def says(*criteria: dict, notes=()) -> dict:
    return {"criteria": list(criteria), "notes": list(notes)}


class CriteriaCheckTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        (self.tmp / "checker.py").write_text(CHECKER)

    # ---- the set-up

    def configure(self, lab: Lab, **more) -> None:
        path = lab.root / ".stip" / "config.json"
        cfg = json.loads(path.read_text())
        cfg["agents"]["checker"] = [sys.executable, str(self.tmp / "checker.py")]
        cfg.update(limit_wait_hours=0, **more)
        path.write_text(json.dumps(cfg, indent=2))
        lab.git("commit", "-q", "-am", "chore: check the criteria")
        lab.env["CHECKER_DIR"] = str(self.tmp)

    def checks(self, *plays: dict) -> None:
        """What the checker answers from now on."""
        (self.tmp / "checks.jsonl").unlink(missing_ok=True)
        (self.tmp / "checks.json").write_text(json.dumps(plays))

    def checked(self) -> list[dict]:
        log = self.tmp / "checks.jsonl"
        return [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []

    def lab(self, *plays: dict, builder=("right",), two: bool = False, max_attempts: int = 4, **more) -> Lab:
        lab = Lab(self.tmp)
        self.configure(lab, **more)
        self.checks(*plays)
        self.spec(lab, two, max_attempts)
        lab.plan(alpha=list(builder))
        return lab

    def spec(self, lab: Lab, two: bool, max_attempts: int) -> None:
        lab.spec("alpha", max_attempts=max_attempts, approve=False)
        if two:
            contract = lab.root / ".stip/drafts/alpha/contract.md"
            contract.write_text(contract.read_text().replace(FIRST, f"{FIRST}\n- AC-2: {SECOND}"))
        lab.stip("approve", "alpha")

    def github(self, *plays: dict, plan=("right", "cifix"), rule: str = "marker", two: bool = False, max_attempts: int = 4):
        check = {"name": "test", "link": ci_fix_test.TEST_LINK, "rule": rule}
        c = ci_fix_test.CiLab(self.tmp, {"required": ["test"], "checks": [check]}, {"alpha": list(plan)})
        gh = self.tmp / "bin" / "gh"  # it also keeps the description of the pull request
        gh.write_text(gh.read_text().replace(
            'if args[:2] == ["run", "rerun"]:',
            'if args[:2] == ["pr", "edit"]:\n    sys.exit(0)\nif args[:2] == ["run", "rerun"]:', 1).replace(
            'sc = json.loads(',
            'if "--body-file" in args:\n    (d / "body.md").write_text(Path(args[args.index("--body-file") + 1]).read_text())\n'
            'sc = json.loads(', 1))
        self.configure(c.lab)
        self.checks(*plays)
        self.spec(c.lab, two, max_attempts)
        return c

    # ---- what the tests look at

    def view(self, lab: Lab) -> dict:
        return next(s for s in self.model(lab)["specs"] if s["id"] == "alpha")

    def model(self, lab: Lab) -> dict:
        return json.loads(lab.stip("status", "--json").stdout)

    def builds(self, lab: Lab) -> list[str]:
        """The prompts of the builder's steps, in order."""
        steps = sorted((lab.root / ".stip/state/alpha/steps").iterdir())
        return [(p / "prompt.md").read_text() for p in steps if re.search(r"-(build|fix)", p.name)]

    def body(self, lab: Lab) -> str:
        return (lab.root / ".stip/state/alpha/PR.md").read_text()

    def assert_held_back(self, lab: Lab, *words: str) -> dict:
        """No pull request, and the tech lead is told why."""
        st = lab.state("alpha")
        self.assertEqual(st["status"], "parked", [h["event"] for h in st["history"]])
        self.assertFalse(st.get("pr"))
        self.assertFalse((lab.root / ".stip/state/alpha/PR.md").exists())
        need = next(n for n in self.model(lab)["needs_you"] if n["id"] == "alpha")
        self.assertEqual(need["kind"], "question")
        for word in words:
            self.assertIn(word, need["text"])
        return need

    # ---- AC-1

    def test_ac1_every_criterion_held_opens_the_pr_with_the_table(self) -> None:
        lab = self.lab(says(held(evidence="ran {wt}/src/alpha.py | it printed 42"), held("AC-2"), notes=["an empty name is accepted"]), two=True)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 1))
        calls = self.checked()
        self.assertEqual(len(calls), 1)
        self.assertEqual(Path(calls[0]["cwd"]).resolve(), Path(st["worktree"]).resolve())
        self.assertEqual(calls[0]["agent"], "checker")
        self.assertIn(FIRST, calls[0]["prompt"])
        self.assertIn(SECOND, calls[0]["prompt"])
        self.assertIn(calls[0]["head"], calls[0]["prompt"])
        body = self.body(lab)
        self.assertIn("## Acceptance criteria", body)
        section = body.split("## Acceptance criteria", 1)[1].split("\n## ", 1)[0]
        self.assertRegex(section, r"(?m)^\| AC-1 \| held \| .*it printed 42")
        self.assertRegex(section, r"(?m)^\| AC-2 \| held \| ")
        self.assertIn(calls[0]["head"][:10], section)
        self.assertIn("an empty name is accepted", section)
        self.assertNotIn(str(self.tmp), body, "the public description shows a path of this machine")
        self.assertNotIn("NOT PROVEN", body)
        self.assertEqual(lab.git("log", "-1", "--format=%H", "bot/alpha"), calls[0]["head"])
        self.assertFalse((Path(st["worktree"]) / "left-by-the-checker.txt").exists())

    # ---- AC-2

    def test_ac2_a_miss_goes_back_to_the_builder_then_everything_is_checked_again(self) -> None:
        lab = self.lab(says(held(), missed("AC-2", "refuse an invalid name", "greet('') answered 200, twice")), says(held(), held("AC-2")),
                       two=True, builder=("right", "right"))
        lab.stip("run")
        builds, calls = self.builds(lab), self.checked()
        self.assertEqual((len(builds), len(calls)), (2, 2))
        for words in ("AC-2", "refuse an invalid name", "greet('') answered 200, twice"):
            self.assertIn(words, builds[1])
        self.assertNotEqual(calls[0]["head"], calls[1]["head"])
        self.assertIn(FIRST, calls[1]["prompt"], "the second check is a full one")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 2))
        self.assertIn(calls[1]["head"][:10], self.body(lab))

    # ---- AC-3

    def test_ac3_a_second_miss_opens_no_pr_and_says_why(self) -> None:
        c = self.github(says(missed()), plan=("right", "cifix", "right"), rule="pass")
        c.lab.stip("run")
        self.assertEqual((len(self.checked()), len(c.agent_calls("builder"))), (2, 2))
        self.assert_held_back(c.lab, "AC-1", "not held", "shall return 42", "answer('x') printed 41, twice")
        self.assertEqual(c.gh_calls("pr", "create"), [])
        self.assertIsNone(c.on_origin("alpha", "src/alpha.py"), "the branch was pushed")
        c.lab.stip("run")
        self.assertEqual((len(self.checked()), len(c.agent_calls("builder"))), (2, 2), "a later run started again by itself")

    def test_ac3_without_an_attempt_left_the_first_miss_holds_it_back(self) -> None:
        lab = self.lab(says(missed()), max_attempts=1)
        lab.stip("run")
        self.assertEqual((len(self.checked()), len(self.builds(lab))), (1, 1))
        self.assert_held_back(lab, "AC-1", "not held")

    # ---- AC-4

    def test_ac4_two_readings_hold_the_spec_back_at_once(self) -> None:
        unclear = {"id": "AC-2", "verdict": "unclear", "quote": "an invalid name", "evidence": "greet('') is accepted",
                   "readings": ["an empty name is invalid", "an empty name means the default"]}
        lab = self.lab(says(missed(), unclear), two=True)
        lab.stip("run")
        self.assertEqual((len(self.checked()), len(self.builds(lab))), (1, 1), "no builder can settle a question")
        self.assert_held_back(lab, "AC-2", "an invalid name", "an empty name is invalid", "an empty name means the default", "AC-1")

    def test_ac4_a_criterion_nobody_could_check_holds_the_spec_back_at_once(self) -> None:
        lab = self.lab(says({"id": "AC-1", "verdict": "not proven", "evidence": "tried to open the app; no screen here; needs a Mac"}))
        lab.stip("run")
        self.assertEqual((len(self.checked()), len(self.builds(lab))), (1, 1))
        self.assert_held_back(lab, "AC-1", "not proven", "tried to open the app; no screen here; needs a Mac")

    # ---- AC-5

    def test_ac5_a_verdict_without_its_proof_is_not_proven(self) -> None:
        bad = {
            "a criterion it left out": says(held()),
            "a verdict nobody knows": says(held(), {**held("AC-2"), "verdict": "probably"}),
            "held without evidence": says(held(), held("AC-2", evidence=" ")),
            "a miss that quotes nothing of the criterion": says(held(), missed("AC-2", quote="the page is slow")),
            "two verdicts on one criterion": says(held(), held("AC-2"), {"id": "AC-2", "verdict": "not proven", "evidence": "no network"}),
        }
        for name, play in bad.items():
            with self.subTest(name), tempfile.TemporaryDirectory(dir=self.tmp) as d:
                outer, self.tmp = self.tmp, Path(d)
                try:
                    (self.tmp / "checker.py").write_text(CHECKER)
                    lab = self.lab(play, two=True)
                    lab.stip("run")
                    self.assert_held_back(lab, "AC-2", "not proven")
                    verdicts = {x["id"]: x["verdict"] for x in self.view(lab)["criteria_check"]["criteria"]}
                    self.assertEqual(verdicts, {"AC-1": "held", "AC-2": "not proven"})
                finally:
                    self.tmp = outer

    # ---- AC-6

    def test_ac6_a_checker_that_gives_no_verdict_pauses_the_spec(self) -> None:
        for name, play, words in (("limit", {"say": LIMIT, "exit": 1}, "hit your usage limit"),
                                  ("crash", {"say": "stream disconnected", "exit": 1}, "stream disconnected"),
                                  ("silence", {"say": "I am done.", "exit": 0}, "")):
            with self.subTest(name), tempfile.TemporaryDirectory(dir=self.tmp) as d:
                outer, self.tmp = self.tmp, Path(d)
                try:
                    (self.tmp / "checker.py").write_text(CHECKER)
                    lab = self.lab(play)
                    lab.stip("run")
                    st = lab.state("alpha")
                    self.assertEqual((st["status"], st["attempts"], bool(st.get("pr"))), ("resume", 1, False))
                    self.assertEqual(len(self.checked()), 1)
                    said = self.view(lab)["could_not_start"]
                    self.assertIn("checker", said)
                    self.assertIn(words, said)
                    self.checks(says(held()))
                    lab.stip("run")
                    st = lab.state("alpha")
                    self.assertEqual((st["status"], st["proven"], st["attempts"]), ("pr", True, 1))
                    self.assertEqual((len(self.checked()), len(self.builds(lab))), (1, 1), "only the check was left to do")
                finally:
                    self.tmp = outer

    # ---- AC-7

    def test_ac7_red_tests_open_no_pr_and_start_no_checker(self) -> None:
        lab = self.lab(says(held()), builder=("wrong",), max_attempts=2)
        lab.stip("run")
        self.assertEqual((len(self.checked()), len(self.builds(lab))), (0, 2))
        self.assert_held_back(lab, "the attempt budget (2) ran out")

    def test_ac7_without_a_checker_nothing_changes(self) -> None:
        lab = self.lab(says(held()), builder=("wrong",), max_attempts=1)
        path = lab.root / ".stip/config.json"
        cfg = json.loads(path.read_text())
        del cfg["agents"]["checker"]
        path.write_text(json.dumps(cfg))
        lab.spec("beta", files=["src/beta.py"])
        lab.stip("run")
        self.assertEqual(self.checked(), [])
        self.assertEqual((lab.state("alpha")["status"], lab.state("beta")["status"]), ("pr", "pr"))
        self.assertTrue(self.body(lab).startswith("> **NOT PROVEN**:"))
        self.assertNotIn("## Acceptance criteria", (lab.root / ".stip/state/beta/PR.md").read_text())
        self.assertIsNone(self.view(lab)["criteria_check"])

    # ---- AC-8

    def test_ac8_an_answer_gives_one_correction_and_one_full_check(self) -> None:
        lab = self.lab(says(missed()), max_attempts=1, builder=("right", "right"))
        lab.stip("run")
        self.checks(says(held()))
        lab.stip("answer", "alpha", "an unknown name also returns 42")
        lab.stip("run")
        builds, calls = self.builds(lab), self.checked()
        self.assertEqual((len(builds), len(calls)), (2, 1))
        for words in ("an unknown name also returns 42", "answer('x') printed 41, twice"):
            self.assertIn(words, builds[1])
        self.assertIn("an unknown name also returns 42", calls[0]["prompt"])
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True))

    def test_ac8_a_miss_after_the_answer_holds_it_back_again(self) -> None:
        lab = self.lab(says(missed()), max_attempts=4, builder=("right",))
        lab.stip("run")
        self.checks(says(missed(evidence="still 41")))
        lab.stip("answer", "alpha", "return 42 for every name")
        lab.stip("run")
        self.assertEqual((len(self.checked()), len(self.builds(lab))), (1, 3))
        self.assert_held_back(lab, "still 41")

    def test_ac8_as_is_checks_again_without_a_builder(self) -> None:
        lab = self.lab(says({"id": "AC-1", "verdict": "not proven", "evidence": "what is a caller?"}))
        lab.stip("run")
        self.checks(says(held()))
        lab.stip("answer", "alpha", "a caller is any script", "--as-is")
        lab.stip("run")
        self.assertEqual((len(self.checked()), len(self.builds(lab))), (1, 1))
        self.assertIn("a caller is any script", self.checked()[0]["prompt"])
        self.assertEqual((lab.state("alpha")["status"], lab.state("alpha")["proven"]), ("pr", True))

    def test_ac8_as_is_is_refused_while_the_tests_are_red(self) -> None:
        lab = self.lab(says(held()), builder=("wrong",), max_attempts=1)
        lab.stip("run")
        p = lab.stip("answer", "alpha", "fine", "--as-is", check=False)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("tests", p.stderr)
        self.assertEqual(lab.state("alpha")["status"], "parked")

    # ---- AC-9

    def test_ac9_open_anyway_says_what_is_not_held_and_why(self) -> None:
        c = self.github(says(missed()), rule="pass", max_attempts=1)
        c.lab.spec("beta", depends_on=["alpha"])
        c.lab.stip("run")
        self.assertEqual(c.lab.state("beta")["status"], "approved")
        c.lab.stip("open", "alpha", "the demo is tomorrow", "--said", "ouvre alpha quand même")
        created = c.gh_calls("pr", "create")
        self.assertEqual(len(created), 1)
        self.assertIn("--draft", created[0])
        body = (c.dir / "body.md").read_text()
        self.assertTrue(body.startswith("> **NOT PROVEN**:"), body[:200])
        self.assertIn("the demo is tomorrow", body)
        self.assertRegex(body, r"(?m)^\| AC-1 \| not held \| .*answer\('x'\) printed 41, twice")
        st = c.lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", False))
        self.assertTrue(any("ouvre alpha quand même" in json.dumps(h, ensure_ascii=False) for h in st["history"]))
        self.checks(says(held()))
        c.lab.stip("run")
        self.assertEqual(c.lab.state("beta")["status"], "pr", "a spec that depends on it did not go on")

    def test_ac9_open_is_refused_when_it_is_not_the_tech_leads_or_not_what_was_checked(self) -> None:
        lab = self.lab(says(missed()), max_attempts=1)
        p = lab.stip("open", "alpha", "now", check=False)
        self.assertEqual(p.returncode, 1, "it is not held back yet")
        lab.stip("run")
        p = lab.stip("open", "alpha", "now", check=False, env={**lab.env, "STIP_AGENT": "builder"})
        self.assertEqual(p.returncode, 1)
        self.assertIn("human", p.stderr)
        p = lab.stip("open", "alpha", "  ", check=False)
        self.assertEqual(p.returncode, 1, "a reason is needed")
        wt = lab.state("alpha")["worktree"]
        (Path(wt) / "src/alpha.py").write_text("def answer():\n    return 42  # by hand\n")
        subprocess.run(["git", "commit", "-q", "-am", "by hand"], cwd=wt, env=lab.env, check=True)
        p = lab.stip("open", "alpha", "now", check=False)
        self.assertEqual(p.returncode, 1, "nobody checked that commit")
        self.assertIn("--as-is", p.stderr)
        self.assertEqual(lab.state("alpha")["status"], "parked")

    # ---- AC-10

    def test_ac10_a_ci_fix_is_checked_once_when_the_ci_is_green(self) -> None:
        c = self.github(says(held()), says(held(evidence="ran it after the CI fix")))
        c.lab.stip("run")
        calls = self.checked()
        self.assertEqual(len(calls), 2)
        self.assertNotEqual(calls[0]["head"], calls[1]["head"])
        self.assertEqual(c.spec_view("alpha")["ci"]["state"], "pass")
        body = (c.dir / "body.md").read_text()
        self.assertIn("ran it after the CI fix", body)
        self.assertIn(calls[1]["head"][:10], body)
        self.assertTrue(c.lab.state("alpha")["proven"])
        c.lab.stip("run")
        self.assertEqual(len(self.checked()), 2)

    def test_ac10_a_criterion_the_ci_fix_broke_keeps_the_pr_a_draft(self) -> None:
        c = self.github(says(held()), says(missed()))
        c.lab.spec("beta", depends_on=["alpha"])
        c.lab.stip("run")
        st = c.lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", False))
        self.assertIn("AC-1", c.spec_view("alpha")["unproven_reason"])
        self.assertRegex((c.dir / "body.md").read_text(), r"(?m)^\| AC-1 \| not held \| ")
        self.assertEqual((len(self.checked()), c.gh_calls("pr", "ready")), (2, []))
        self.assertEqual(c.lab.state("beta")["status"], "approved", "beta was built on a commit that does not hold")
        p = c.lab.stip("accept", "alpha", check=False)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("AC-1", p.stderr)
        self.assertIn("--reason", p.stderr)
        self.assertEqual(c.gh_calls("pr", "merge"), [])

    def test_ac10_a_check_that_could_not_be_made_is_made_by_the_next_run(self) -> None:
        c = self.github(says(held()), {"say": LIMIT, "exit": 1}, says(held(evidence="checked the next day")))
        c.lab.spec("beta", depends_on=["alpha"])
        c.lab.stip("run")
        self.assertEqual(len(self.checked()), 2)
        self.assertIn("hit your usage limit", c.spec_view("alpha")["could_not_start"])
        c.lab.stip("run", "--only", "beta")
        self.assertEqual(c.lab.state("beta")["status"], "approved", "beta was built before the check it waits for")
        c.lab.stip("run", "--only", "alpha")
        self.assertEqual(len(self.checked()), 3)
        self.assertIn("checked the next day", (c.dir / "body.md").read_text())

    # ---- AC-11

    def test_ac11_a_checker_and_a_builder_sandbox_are_refused_together(self) -> None:
        lab = self.lab(says(held()), builder_sandbox="dev/agent-dev")
        fake = self.tmp / "fakebin"
        fake.mkdir()
        (fake / "burner").write_text("#!/bin/sh\nexit 0\n")
        (fake / "burner").chmod(0o755)
        lab.env["PATH"] = f"{fake}{os.pathsep}{lab.env['PATH']}"
        p = lab.stip("run", check=False)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("checker", p.stderr)
        self.assertIn("builder_sandbox", p.stderr)
        self.assertEqual(lab.state("alpha")["status"], "approved")

    # ---- AC-12

    def test_ac12_status_json_gives_the_verdicts_and_the_ways_out(self) -> None:
        lab = self.lab(says(missed(), held("AC-2"), notes=["slow on a big file"]), two=True, max_attempts=1)
        lab.stip("run")
        cc = self.view(lab)["criteria_check"]
        self.assertEqual((cc["head"], cc["runs"], cc["held_back"], cc["opened_anyway"]), (self.checked()[0]["head"], 1, "criteria", ""))
        self.assertEqual(cc["notes"], ["slow on a big file"])
        self.assertIn("AC-1", cc["reason"])
        first = cc["criteria"][0]
        self.assertEqual((first["id"], first["verdict"], first["quote"], first["readings"]), ("AC-1", "not held", "shall return 42", []))
        self.assertEqual(first["evidence"], "answer('x') printed 41, twice")
        commands = self.assert_held_back(lab)["commands"]
        for start in ("answer alpha ", "open alpha ", "reject alpha "):
            self.assertTrue(any(c.startswith(start) for c in commands), commands)
        self.assertTrue(any(c.startswith("answer alpha ") and c.endswith("--as-is") for c in commands), commands)
        lab.stip("open", "alpha", "good enough")
        cc = self.view(lab)["criteria_check"]
        self.assertEqual((cc["held_back"], cc["opened_anyway"]), ("", "good enough"))

    def test_ac12_red_tests_are_told_apart(self) -> None:
        lab = self.lab(says(held()), builder=("wrong",), max_attempts=1)
        lab.stip("run")
        cc = self.view(lab)["criteria_check"]
        self.assertEqual((cc["held_back"], cc["runs"], cc["criteria"]), ("tests", 0, []))
        self.assertFalse([c for c in self.assert_held_back(lab)["commands"] if "--as-is" in c])

    # ---- AC-13

    def test_ac13_the_guide_and_the_skill_explain_the_check(self) -> None:
        doc = (ROOT / "docs" / "stip3.md").read_text()
        self.assertIn("\n## Checking the criteria", doc)
        section = doc.split("\n## Checking the criteria", 1)[1].split("\n## ", 1)[0]
        for words in ("agents.checker", "codex", "held", "not held", "unclear", "not proven", "--as-is", "stip.py open", "builder_sandbox", "criteria_check"):
            self.assertIn(words, section)
        skill = (ROOT / "skills" / "stip-build" / "SKILL.md").read_text()
        for words in ("stip.py open <id>", "--as-is", "held back"):
            self.assertIn(words, skill)


if __name__ == "__main__":
    unittest.main()
