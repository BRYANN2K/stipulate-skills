"""The check of the criteria (`agents.checker`), beyond its acceptance tests: what a verdict must carry, what the
public description leaves out, and every way a check, a correction or an answer can stop halfway."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests" / "acceptance" / "criteria-check"), str(ROOT / "tests")]
import criteria_check_test as kit  # noqa: E402 - its scripted checker and its helpers, not its tests
from criteria_check_test import LIMIT, held, missed, says  # noqa: E402
from test_stip3_engine import stip  # noqa: E402

TEXT = "When a caller asks for the answer, the system shall return 42."


class VerdictTest(unittest.TestCase):
    def verdict(self, **entry) -> dict:
        return stip.one_verdict({"id": "AC-1", **entry}, TEXT)

    def test_a_quote_is_found_whatever_its_case_and_spaces(self):
        v = self.verdict(verdict="Not  held", quote="The system\n SHALL return", evidence="41")
        self.assertEqual((v["verdict"], v["evidence"]), ("not held", "41"))

    def test_what_lacks_its_proof_is_not_proven_and_says_why(self):
        for entry, why in (({"verdict": "unclear", "quote": "the answer", "readings": ["one"]}, "both readings"),
                           ({"verdict": "unclear", "quote": "", "readings": ["one", "two"]}, "without quoting"),
                           ({"verdict": "not held", "quote": "return 42"}, "without evidence"),
                           ({"verdict": ["held"], "evidence": "x"}, "does not exist"),
                           ({"verdict": "held", "evidence": {"cmd": "x"}}, "without evidence"),
                           ({"verdict": "not proven"}, "without evidence")):
            with self.subTest(entry=entry):
                v = self.verdict(**entry)
                self.assertEqual(v["verdict"], "not proven")
                self.assertIn(why, v["evidence"])

    def test_the_worst_of_two_verdicts_counts_and_an_unknown_criterion_is_ignored(self):
        got = stip.read_verdicts({"criteria": [missed(), held(), held("AC-7"), "AC-1", None]}, {"AC-1": TEXT})
        self.assertEqual([(c["id"], c["verdict"]) for c in got], [("AC-1", "not held")])

    def test_a_criterion_is_read_to_its_end(self):
        words = stip.criteria_words("# x\n\n## Acceptance criteria\n- AC-1: When it asks,\n  the system\nshall answer.\n"
                                    "- AC-2: If it fails:\n  - it says so\n\n  and stops.\n\nSomething else.\n"
                                    "## How it is tested\n- AC-1: a title\n  1. A step.\n")
        self.assertEqual(words, {"AC-1": "When it asks, the system shall answer.", "AC-2": "If it fails: - it says so and stops."})

    def test_a_checker_that_only_repeats_its_prompt_gave_no_verdict(self):
        prompt = stip.CHECKER_PROMPT.format(sid="a", title="a", wt="w", head="h", criteria="- AC-1: x", contract="c", cited="", kit="k", answers="")
        self.assertIsNone(stip.last_json(prompt, "criteria"))

    def test_why_there_is_no_verdict(self):
        res = lambda text="", err="", code=1, timed_out=False: {"blocked": "", "text": text, "err": err, "code": code, "timed_out": timed_out}
        self.assertEqual(stip.no_verdict(res(err=f"{LIMIT}\ntokens used: 12")), LIMIT)
        self.assertEqual(stip.no_verdict(res("half a report", "\x1b[31mno route\n")), "[31mno route")
        self.assertEqual(stip.no_verdict(res("I am done.", "a warning", code=0)), "I am done.")
        self.assertEqual(stip.no_verdict(res('{"type": "assistant"}\n', code=124, timed_out=True)), "it ran out of time")
        self.assertIn("exit 3", stip.no_verdict(res(code=3)))

    def test_no_path_of_the_machine_is_left(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "repo"
            wt = root / ".stip/worktrees/alpha"
            wt.mkdir(parents=True)
            fake = type("S", (), {"root": root})()
            text = stip.without_paths(fake, {"worktree": str(wt)}, f"{wt}/src/a.py {os.path.realpath(wt)}/b in {wt}. {root}/c '{root}' "
                                      f"{root}-lab {Path.home()}/notes")
            self.assertTrue(text.startswith("src/a.py b in .. c '.' "), text)
            self.assertTrue(text.endswith("~/notes"), text)
            self.assertNotIn(f"{root}/", text)

    def test_no_part_of_a_path_is_left_where_a_text_is_cut(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "acme-repository"
            wt = root / ".stip/worktrees/alpha"
            wt.mkdir(parents=True)
            fake = type("S", (), {"root": root, "contract_text": lambda *a: f"## Acceptance criteria\n- AC-1: {TEXT}\n"})()
            path = f"{wt}/src/a.py"
            entry = lambda **x: {"id": "AC-1", "verdict": "not held", "quote": "return 42", "evidence": "41", **x}
            for limit in (80, stip.EVIDENCE_SHOWN, stip.EVIDENCE_KEPT):
                for shown in range(5, len(path), 7):  # the cut falls everywhere in the path
                    long = "x" * (limit - shown - 1) + " " + path + " y" * limit
                    for name, reply in (("evidence", {"criteria": [entry(evidence=long)]}),
                                        ("readings", {"criteria": [entry(verdict="unclear", readings=[long, "b"])]}),
                                        ("verdict", {"criteria": [entry(verdict=long)]}),
                                        ("notes", {"criteria": [entry()], "notes": [long]})):
                        with self.subTest(field=name, limit=limit, shown=shown):
                            st = {"worktree": str(wt)}
                            stip.keep_verdicts(fake, "alpha", st, reply, "a" * 40)
                            text = stip.without_paths(fake, st, "\n".join(stip.check_section(st)))
                            self.assertNotIn(path[:5].lower(), text.lower())

    def test_a_quote_with_a_path_is_still_found_in_its_criterion(self):
        v = stip.one_verdict({"verdict": "not held", "quote": "writes /srv/acme/log", "evidence": "/srv/acme/log is empty"},
                             "It writes /srv/acme/log.", lambda x: x.replace("/srv/acme/", ""))
        self.assertEqual((v["verdict"], v["quote"], v["evidence"]), ("not held", "writes log", "log is empty"))


class CheckTest(unittest.TestCase):
    setUp, configure, checks, checked, lab, spec, github, view, model, builds, body, assert_held_back = (
        getattr(kit.CriteriaCheckTest, name) for name in
        ("setUp", "configure", "checks", "checked", "lab", "spec", "github", "view", "model", "builds", "body", "assert_held_back"))

    def reviews(self, lab) -> int:
        return sum(c["role"] == "reviewer" for c in lab.calls())

    def config(self, lab, **values) -> None:
        path = lab.root / ".stip/config.json"
        cfg = json.loads(path.read_text())
        cfg.update({k: v for k, v in values.items() if k != "checker"})
        if "checker" in values:
            cfg["agents"]["checker"] = values["checker"]
        path.write_text(json.dumps(cfg))

    def commit(self, lab, code: str) -> None:
        wt = lab.state("alpha")["worktree"]
        (Path(wt) / "src/alpha.py").write_text(code)
        subprocess.run(["git", "commit", "-q", "-am", "by hand"], cwd=wt, env=lab.env, check=True)

    def test_a_correction_is_not_reviewed_again_and_may_need_two_attempts(self):
        lab = self.lab(says(missed()), says(held()), builder=("right", "wrong", "right"))
        lab.stip("run")
        builds = self.builds(lab)
        self.assertEqual((len(builds), len(self.checked()), self.reviews(lab)), (3, 2, 1))
        self.assertIn("answer('x') printed 41, twice", builds[2], "the second attempt was not told what to correct")
        self.assertNotIn("unproven_reason", lab.state("alpha"))

    def test_a_correction_that_ends_red_is_held_back_by_its_tests(self):
        lab = self.lab(says(missed()), builder=("right", "wrong"), max_attempts=2)
        lab.stip("run")
        need = self.assert_held_back(lab, "the attempt budget (2) ran out")
        self.assertFalse([c for c in need["commands"] if "--as-is" in c])
        cc = self.view(lab)["criteria_check"]
        self.assertEqual((cc["held_back"], cc["runs"]), ("tests", 1))

    def test_red_tests_answered_get_one_attempt_then_the_review_and_the_check(self):
        lab = self.lab(says(held()), builder=("wrong", "right"), max_attempts=1)
        lab.stip("run")
        self.assertEqual(self.reviews(lab), 0)
        lab.stip("answer", "alpha", "42, not 0")
        lab.stip("run")
        last = self.builds(lab)[-1]
        self.assertIn("42, not 0", last)
        self.assertIn("AssertionError", last)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"], self.reviews(lab), len(self.checked())), ("pr", True, 1, 1))

    def test_an_answer_pays_for_one_attempt_only(self):
        lab = self.lab(says(held()), builder=("wrong",), max_attempts=1)
        lab.stip("run")
        lab.stip("answer", "alpha", "again")
        lab.stip("run")
        self.assertEqual(len(self.builds(lab)), 2)
        self.assert_held_back(lab, "the attempt budget (1) ran out")

    def test_a_builder_that_asks_instead_keeps_the_correction_it_was_granted(self):
        lab = self.lab(says(missed()), max_attempts=1, builder=("right", "park", "right"))
        lab.stip("run")
        self.assertIn("**NOT PROVEN**: AC-1 not held.", (lab.root / ".stip/state/alpha/notes.md").read_text())
        self.checks(says(held()))
        lab.stip("answer", "alpha", "42 for all")
        lab.stip("run")
        self.assertIn("Return 42 or 43?", lab.state("alpha")["question"])
        self.assertEqual(self.view(lab)["criteria_check"]["held_back"], "", "it is an ordinary question")
        lab.stip("answer", "alpha", "42, really")
        lab.stip("run")
        self.assertIn("42, really", self.builds(lab)[-1])
        self.assertEqual((lab.state("alpha")["status"], len(self.checked())), ("pr", 1))

    def test_the_qa_is_played_again_before_the_second_check(self):
        lab = self.lab(says(missed()), says(held()), builder=("right", "right"))
        fake = self.tmp / "fakebin"
        fake.mkdir()
        (fake / "burner").write_text("#!/bin/sh\nexit 1\n")
        (fake / "burner").chmod(0o755)
        lab.env["PATH"] = f"{fake}{os.pathsep}{lab.env['PATH']}"
        path = lab.root / ".stip/drafts/alpha/spec.json"
        data = json.loads(path.read_text())
        data.update({"qa": ["qa/web-app"], "try": {"command": "python3 -m http.server", "port": 8000, "scenarios": ["It opens."]}})
        path.write_text(json.dumps(data))
        lab.stip("approve", "alpha")
        lab.stip("run")
        events = [h["event"] for h in lab.state("alpha")["history"]]
        order = [e.split()[0].rstrip(":") for e in events if e.startswith(("qa ", "criteria: "))]
        self.assertEqual(order, ["qa", "criteria", "qa", "criteria"], events)
        self.assertIn("1. It opens.", self.checked()[0]["prompt"])

    def test_what_the_checker_commits_never_reaches_the_pull_request(self):
        lab = self.lab(says(held()))
        script = self.tmp / "checker.py"
        script.write_text(script.read_text().replace('Path("left-by', 'Path("src/alpha.py").write_text("patched")\n'
                          'subprocess.run(["git", "commit", "-qam", "patched"], check=True)\nPath("left-by'))
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["status"], "pr")
        self.assertEqual(lab.git("rev-parse", "bot/alpha"), self.checked()[0]["head"])

    def test_a_json_verdict_before_a_crash_does_not_count(self):
        lab = self.lab(says(held()))
        script = self.tmp / "checker.py"
        script.write_text(script.read_text() + "print('lost the connection', file=sys.stderr)\nsys.exit(1)\n")
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["status"], "resume")
        self.assertIn("lost the connection", self.view(lab)["could_not_start"])

    def test_a_command_that_is_not_there_pauses_the_spec(self):
        lab = self.lab(says(held()))
        self.config(lab, checker=["no-such-checker"])
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["status"], lab.state("alpha")["attempts"]), ("resume", 1))
        self.assertIn("no-such-checker", self.view(lab)["could_not_start"])

    def test_the_run_waits_for_the_plan_of_the_checker(self):
        lab = self.lab({"say": LIMIT, "exit": 1}, says(held()))
        self.config(lab, limit_wait_hours=1, limit_retry_s=0.2)
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["status"], len(self.checked()), len(self.builds(lab))), ("pr", 2, 1))

    def test_the_daily_budget_stops_before_the_check(self):
        lab = self.lab(says(held()), daily_budget_usd=0.02)  # a build and a review
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["status"], self.checked()), ("resume", []))
        self.assertIn("check of the criteria", lab.stip("status").stdout)
        self.config(lab, daily_budget_usd=5)
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["status"], len(self.checked()), len(self.builds(lab))), ("pr", 1, 1))

    def test_a_run_that_died_during_the_check_only_checks(self):
        lab = self.lab({"say": "gone", "exit": 1}, says(held()))
        lab.stip("run")
        path = lab.root / ".stip/state/alpha.json"
        st = json.loads(path.read_text())
        st["status"] = "building"  # what the check writes before it starts
        st["paused"].pop("blocked")
        path.write_text(json.dumps(st))
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["status"], len(self.checked()), len(self.builds(lab))), ("pr", 2, 1))

    def test_as_is_takes_a_green_commit_by_hand_and_no_builder_for_a_red_one(self):
        lab = self.lab(says(missed()), max_attempts=4, builder=("right",))
        lab.stip("run")
        built = len(self.builds(lab))
        self.checks(says(missed()))
        self.commit(lab, "def answer():\n    return 40 + 2\n")
        lab.stip("answer", "alpha", "look again", "--as-is")
        self.assertIn("the next run checks its criteria again", lab.stip("status").stdout)
        lab.stip("run")
        self.assertEqual(self.checked()[0]["head"], lab.git("rev-parse", "bot/alpha"))
        self.assert_held_back(lab, "AC-1")
        self.commit(lab, "def answer():\n    return 1\n")
        lab.stip("answer", "alpha", "and now", "--as-is")
        lab.stip("run")
        self.assert_held_back(lab, "failed the checks")
        self.assertEqual((len(self.builds(lab)), len(self.checked()), self.view(lab)["criteria_check"]["held_back"]), (built, 1, "tests"))

    def test_as_is_needs_a_spec_held_back(self):
        lab = self.lab(says(held()))
        p = lab.stip("answer", "alpha", "fine", "--as-is", check=False)
        self.assertEqual((p.returncode, lab.state("alpha").get("answers")), (1, None))

    def test_open_with_red_tests_and_no_github(self):
        lab = self.lab(says(held()), builder=("wrong",), max_attempts=1)
        lab.stip("run")
        lab.stip("open", "alpha", f"see {lab.root}/notes")
        body = self.body(lab)
        self.assertTrue(body.startswith("> **NOT PROVEN**: the attempt budget (1) ran out."), body[:120])
        self.assertIn("see notes", body)
        self.assertNotIn("## Acceptance criteria", body)
        self.assertEqual(self.model(lab)["needs_you"][0]["kind"], "unproven")

    def test_a_spec_sent_back_is_not_held_and_its_next_build_starts_clean(self):
        lab = self.lab(says(missed()), max_attempts=1)
        lab.stip("run")
        lab.stip("reject", "alpha", "another way")
        self.assertEqual(self.view(lab)["criteria_check"]["held_back"], "")
        self.assertEqual(lab.stip("open", "alpha", "now", check=False).returncode, 1)
        lab.stip("approve", "alpha")
        self.assertIsNone(self.view(lab)["criteria_check"])
        self.checks(says(held()))
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["status"], self.view(lab)["criteria_check"]["runs"]), ("pr", 1))

    def test_a_setting_that_is_no_command_is_refused(self):
        lab = self.lab(says(held()))
        self.config(lab, checker="codex exec")
        p = lab.stip("run", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("agents.checker", p.stderr)
        self.config(lab, checker=[])
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["status"], self.checked(), self.view(lab)["criteria_check"]), ("pr", [], None))

    def test_no_agent_of_the_engine_may_open(self):
        cmd = stip.with_agent_deny(["claude", "-p"], ROOT, "checker", None)
        self.assertIn("Bash(*stip.py open*)", json.loads(cmd[-1])["permissions"]["deny"])
        self.assertNotIn("Bash(*stip.py open*)", stip.CLAUDE_DENY, "the tech lead's own chat may run it")

    # ---- after a CI fix

    def test_a_broken_criterion_is_merged_with_a_reason_only(self):
        c = self.github(says(held()), says(missed()))
        c.lab.stip("run")
        c.lab.stip("run")
        self.assertEqual(len(self.checked()), 2, "one check per pull request")
        c.lab.stip("accept", "alpha", "--reason", "a known limit", check=False)  # the fake gh cannot merge
        self.assertNotIn("not all of them hold", c.lab.stip("accept", "alpha", "--reason", "x", check=False).stderr)

    def test_the_check_waits_while_someone_works_there_then_is_made(self):
        c = self.github(says(held()), {"say": "gone", "exit": 1}, says(held()))
        c.lab.stip("run")
        self.assertIn("CI pass (the check of its criteria waits", c.lab.stip("status").stdout)
        wt = Path(c.lab.state("alpha")["worktree"])
        code = (wt / "src/alpha.py").read_text()
        (wt / "src/alpha.py").write_text(code + "# mine\n")
        c.lab.stip("run")
        self.assertEqual(len(self.checked()), 2)
        self.assertIn("# mine", (wt / "src/alpha.py").read_text())
        (wt / "src/alpha.py").write_text(code)
        c.lab.stip("run")
        self.assertEqual(len(self.checked()), 3)
        self.assertEqual(self.view(c.lab)["could_not_start"], "")

    def test_a_description_github_refused_is_sent_again(self):
        c = self.github(says(held()), says(missed()))
        gh = self.tmp / "bin/gh"
        text = gh.read_text()
        gh.write_text(text.replace('if args[:2] == ["pr", "edit"]:\n    sys.exit(0)', 'if args[:2] == ["pr", "edit"]:\n    sys.exit(1)'))
        c.lab.stip("run")
        self.assertFalse(c.lab.state("alpha")["proven"], "the verdict does not wait for GitHub")
        gh.write_text(text)
        c.lab.stip("run")
        c.lab.stip("run")
        self.assertEqual((len(self.checked()), len(c.gh_calls("pr", "edit"))), (2, len(stip.GH_TRIES) + 1))

    def test_without_the_setting_any_more_nothing_waits(self):
        c = self.github(says(held()), {"say": "gone", "exit": 1})
        c.lab.stip("run")
        self.assertFalse(stip.dep_ready(c.lab.state("alpha")))
        self.config(c.lab, checker=None)
        c.lab.stip("run")
        self.assertTrue(stip.dep_ready(c.lab.state("alpha")))
        self.assertEqual(len(self.checked()), 2)


if __name__ == "__main__":
    unittest.main()
