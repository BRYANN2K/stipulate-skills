"""Unit tests for the QA at promotion: the edges the acceptance tests leave out."""
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import ENGINE, Lab  # noqa: E402

_spec = importlib.util.spec_from_file_location("stip_engine_for_promote_qa", ENGINE)
stip = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(stip)

# A fake `burner run`: logs its argv, writes a report without failure and prints a done event.
# FAKE_QA_STDERR is what it says on stderr; FAKE_QA_DIES=1 ends it there, without a done event;
# FAKE_QA_REPORT_PATH is a report path it gives without writing one.
FAKE_BURNER = r"""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
log = Path(os.environ["FAKE_BURNER_LOG"])
calls = len(log.read_text().splitlines()) if log.exists() else 0
with log.open("a") as f:
    f.write(json.dumps(args) + "\n")
print(os.environ.get("FAKE_QA_STDERR", ""), file=sys.stderr)
if os.environ.get("FAKE_QA_DIES"):
    sys.exit(5)
if os.environ.get("FAKE_QA_REPORT_PATH"):
    print(json.dumps({"type": "done", "report": os.environ["FAKE_QA_REPORT_PATH"]}), flush=True)
    sys.exit(0)
run_dir = Path(args[args.index("--runs-dir") + 1]) / f"run-{calls + 1}"
run_dir.mkdir(parents=True)
(run_dir / "report.json").write_text("{nope" if os.environ.get("FAKE_QA_GARBAGE") else os.environ.get("FAKE_QA_REPORT")
    or '{"metrics": {"scenarios_passed": 3, "scenarios_failed": 0, "scenarios_blocked": 1}}')
(run_dir / "report.md").write_text("# report\n")
print(json.dumps({"type": "done", "report": str(run_dir / "report.md")}), flush=True)
"""

QA_PROMOTE = {"recipes": ["qa/a11y", "ux/design-conformance"], "command": "python3 -m http.server 8000", "port": 8000}


class Cfg:
    def __init__(self, qa_promote) -> None:
        self.cfg = {} if qa_promote is None else {"qa_promote": qa_promote}


class PromoteQaPureTest(unittest.TestCase):
    def test_only_the_ux_category_informs(self):
        self.assertEqual(stip.qa_effect("ux/persona-walkthrough"), "informs")
        for recipe in ("qa/a11y", "qa/ux", "uxx/thing", "a11y/ux"):
            self.assertEqual(stip.qa_effect(recipe), "can block", recipe)

    def test_a_sound_kit(self):
        recipes, app = stip.qa_promote_kit(Cfg({**QA_PROMOTE, "health": "/up", "recipes": ["qa/a11y", "qa/a11y", "ux/x"]}))
        self.assertEqual(recipes, ["qa/a11y", "ux/x"])
        self.assertEqual(app, {"command": QA_PROMOTE["command"], "port": 8000, "health": "/up", "pages": []})
        self.assertEqual(stip.qa_promote_kit(Cfg({**QA_PROMOTE, "pages": ["/b", "/", "/b"]}))[1]["pages"], ["/b", "/"])
        self.assertEqual(stip.qa_promote_kit(Cfg({**QA_PROMOTE, "pages": []}))[1]["pages"], [])

    def test_each_unusable_kit_says_why(self):
        for patch, needle in ((None, "has none"), ("nope", "an object"), ({"recipes": "qa/a11y"}, "no recipe"),
                              ({"recipes": ["QA/a11y"]}, '"QA/a11y"'), ({"recipes": ["qa/a11y", 3]}, "3"),
                              ({"command": " "}, "no command"), ({"port": None}, "no port"),
                              ({"port": "8000"}, "port"), ({"port": True}, "port"), ({"port": 0}, "port"),
                              ({"health": "up"}, "health"), ({"pages": "/"}, 'its pages are "/"'),
                              ({"pages": ["/", "stats"]}, 'its pages are ["/", "stats"]'), ({"pages": [1]}, "pages"),
                              ({"pages": {"/": 1}}, "pages")):
            cfg = {**QA_PROMOTE, **patch} if isinstance(patch, dict) else patch
            with self.assertRaises(stip.StipError, msg=patch) as ctx:
                stip.qa_promote_kit(Cfg(cfg))
            self.assertIn("qa_promote", str(ctx.exception))
            self.assertIn(needle, str(ctx.exception))

    def test_the_body_without_qa_is_the_body_of_before(self):
        plain = stip.promotion_body("dev", "staging", 2, [])
        self.assertEqual(plain, stip.promotion_body("dev", "staging", 2, [], [], ""))
        self.assertNotIn("QA", plain)

    def test_the_section_gives_the_reason_and_the_report_under_the_table(self):
        qa = [{**stip.qa_item("qa/a11y", "failed", "the failure reproduced on the second run", 2,
                              {"failed": 2, "passed": 1, "blocked": 0}, "runs/r2/report.md"), "effect": "can block"},
              {**stip.qa_item("ux/x", "passed", "", 1, {"failed": 0, "passed": 4, "blocked": 0}), "effect": "informs"}]
        body = stip.promotion_body("dev", "staging", 2, [], qa, "abc1234")
        self.assertIn("| qa/a11y | failed | 1 passed, 2 failed, 0 blocked | can block |", body)
        self.assertIn("| ux/x | passed | 4 passed, 0 failed, 0 blocked | informs |", body)
        self.assertIn("- `qa/a11y`: the failure reproduced on the second run; report `runs/r2/report.md`", body)
        self.assertIn("`abc1234`", body)
        self.assertNotIn("- `ux/x`", body)

    def test_a_report_path_is_given_from_the_repository_or_not_at_all(self):
        with tempfile.TemporaryDirectory() as tmp:
            top = Path(tmp).resolve()
            real, link, inside = top / "repo", top / "link", ".stip/state/promotions/staging/runs/r1/report.md"
            for folder in (real, top / "repo-old", top / "elsewhere"):
                (folder / inside).parent.mkdir(parents=True)
                (folder / inside).write_text("# report\n")
            link.symlink_to(real, target_is_directory=True)
            for root, given in ((real, real), (link, real), (real, link)):  # burner may name the folder by another path
                self.assertEqual(stip.repo_relative(root, str(given / inside)), inside)
            self.assertEqual(stip.repo_relative(real, inside), inside)  # burner ran in the repository
            for outside in (str(top / "elsewhere" / inside), str(top / "repo-old" / inside), "../elsewhere/" + inside,
                            (real / inside).as_uri(), str(real / "gone/report.md"), "gone/report.md", str(real), "a\0b"):
                self.assertIsNone(stip.repo_relative(real, outside), outside)

    def test_what_a_pull_request_shows_is_the_engines_words_and_keeps_the_result_itself(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / ".stip/x").mkdir(parents=True)
            (root / ".stip/x/report.md").write_text("# report\n")
            q = {**stip.qa_item("qa/a11y", "error", f"unreadable report.json: {root}/.stip/x/report.json: nope", 1, None,
                                str(root / ".stip/x/report.md")), "effect": "can block"}
            kept = dict(q)
            shown = stip.qa_public(root, q, "unreadable report.json")
            self.assertEqual((shown["report"], shown["reason"]), (".stip/x/report.md", "unreadable report.json"))
            self.assertEqual(q, kept)  # --json and the state keep what burner gave
            self.assertIsNone(stip.qa_public(root, {**q, "report": None}, "")["report"])
            body = stip.promotion_body("dev", "staging", 2, [], [shown], "abc1234")
            self.assertNotIn(str(root), body)
            self.assertIn("- `qa/a11y`: unreadable report.json; report `.stip/x/report.md`", body)


class PromoteQaLabTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        lab = self.lab = Lab(self.tmp)
        lab.git("branch", "staging", "main")
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "burner").write_text(FAKE_BURNER)
        (bin_dir / "burner").chmod(0o755)
        self.log = self.tmp / "burner.jsonl"
        self.env = {**lab.env, "PATH": f"{bin_dir}{os.pathsep}{lab.env['PATH']}", "FAKE_BURNER_LOG": str(self.log)}

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def configure(self, qa_promote, **files: str) -> None:
        p = self.lab.root / ".stip/config.json"
        p.write_text(json.dumps({**json.loads(p.read_text()), "qa_promote": qa_promote}, indent=2))
        for name, text in files.items():
            (self.lab.root / name).write_text(text)
        self.lab.git("add", "-A")
        self.lab.git("commit", "-q", "-m", "chore: qa_promote")

    def calls(self) -> list[list[str]]:
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def land(self, sid: str, **try_kit) -> None:
        """Put an accepted spec on dev, as a merge would: its contract and its spec.json."""
        d = self.lab.root / ".stip/specs" / sid
        d.mkdir(parents=True)
        (d / "contract.md").write_text(f"# {sid}\n\n## Acceptance criteria (EARS)\n- AC-1: When asked, it shall answer.\n")
        (d / "spec.json").write_text(json.dumps({"id": sid, "title": f"answer {sid}", "try": try_kit}))
        self.lab.git("add", "-A")
        self.lab.git("commit", "-q", "-m", f"feat: {sid}")

    def promote(self, *args: str, **env: str):
        return self.lab.stip("promote", "staging", "--qa", "--dry-run", *args, env={**self.env, **env})

    def prompts(self, argv: list[str]) -> list[Path]:
        return [Path(argv[i + 1]) for i, x in enumerate(argv) if x == "--prompt-file"]

    def test_the_block_holds_the_web_specs_in_the_order_of_the_table(self):
        web = {"command": "serve", "port": 8000}
        self.land("zeta", **web, scenarios=["Open / and read hi.", {"steps": ["open /"]}], pages=["/z", "/"])
        self.land("cli", command="python3 -m cli", scenarios=["Run it."], pages=["/cli"])  # no port: not a web app
        self.land("alpha", **web, scenarios=["Open /alpha."], pages="nope")  # unsound pages are not pages
        self.land("empty", **web)
        self.configure({**QA_PROMOTE, "recipes": ["qa/a11y", "ux/design-conformance", "a11y-2/wcag"]}, **{"PRODUCT.md": "# P\n"})
        out = self.promote().stdout
        table = [line.split("|")[1].strip() for line in out.splitlines() if line.startswith("| ") and "answer " in line]
        self.assertEqual(table, ["zeta", "cli", "alpha", "empty"])
        block_path = self.lab.root / ".stip/state/promotions/staging/try.json"
        self.assertEqual(json.loads(block_path.read_text()),
                         {"command": QA_PROMOTE["command"],
                          "scenarios": ["zeta: Open / and read hi.", 'zeta: {"steps": ["open /"]}', "alpha: Open /alpha."],
                          "pages": ["/z", "/"]})
        qa, ux, other = self.calls()
        self.assertEqual([x.name for x in self.prompts(qa)], ["PRODUCT.md", "try.json"])
        self.assertEqual(self.prompts(qa)[1].resolve(), block_path.resolve())
        self.assertEqual([x.name for x in self.prompts(ux)], ["PRODUCT.md"])
        self.assertEqual([x.name for x in self.prompts(other)], ["PRODUCT.md"])  # only the qa/ category plays it
        self.assertEqual(self.lab.git("status", "--porcelain"), "")

    def test_the_block_reads_the_promoted_commit_and_goes_when_there_is_nothing_left_to_play(self):
        self.land("alpha", command="serve", port=8000, scenarios=["Open /alpha."])
        self.configure({**QA_PROMOTE, "recipes": ["qa/a11y"]})
        (self.lab.root / ".stip/specs/alpha/spec.json").write_text('{"try": {"command": "serve", "port": 8000, '
                                                                   '"scenarios": ["Not committed."]}}')
        self.promote()
        block_path = self.lab.root / ".stip/state/promotions/staging/try.json"
        self.assertEqual(json.loads(block_path.read_text())["scenarios"], ["alpha: Open /alpha."])
        self.lab.git("checkout", "-q", "--", ".stip/specs/alpha/spec.json")
        self.lab.git("branch", "-f", "staging", "dev")  # alpha is promoted: the next promotion carries beta alone
        self.land("beta", command="python3 -m cli", scenarios=["Run it."])
        self.promote()
        self.assertFalse(block_path.exists(), "the block of the promotion before would be played again")
        self.assertEqual([x.name for x in self.prompts(self.calls()[-1])], [])

    def test_pages_set_for_the_promotion_are_enough_for_a_block(self):
        self.land("cli", command="python3 -m cli", scenarios=["Run it."])
        self.configure({**QA_PROMOTE, "recipes": ["qa/a11y"], "pages": ["/", "/about"]})
        self.promote()
        block = json.loads(self.prompts(self.calls()[0])[0].read_text())
        self.assertEqual(block, {"command": QA_PROMOTE["command"], "scenarios": [], "pages": ["/", "/about"]})

    def test_the_body_gives_no_path_of_the_machine_and_json_keeps_burners(self):
        self.configure({**QA_PROMOTE, "recipes": ["qa/a11y"]})
        out = self.promote(FAKE_QA_GARBAGE="1").stdout
        self.assertIn("- `qa/a11y`: unreadable report.json; "
                      "report `.stip/state/promotions/staging/runs/run-1/report.md`\n", out)
        for folder in (str(self.lab.root), str(self.lab.root.resolve()), self.tmp.name):
            self.assertNotIn(folder, out)
        q = json.loads(self.promote("--json", FAKE_QA_GARBAGE="1").stdout)["qa"][0]
        self.assertTrue(Path(q["report"]).is_absolute() and Path(q["report"]).is_file(), q["report"])
        self.assertIn(str(Path(q["report"]).with_name("report.json")), q["reason"])
        self.assertEqual(set(q), {*stip.qa_item("x", "error"), "effect"})  # what is public is not one more field

    def test_burners_words_stay_out_of_the_body(self):
        self.configure({**QA_PROMOTE, "recipes": ["qa/a11y"]})
        root, home = self.lab.root.resolve(), os.path.expanduser("~")
        said = "\n".join((f"open file://{root}/app.js", "see /opt/lab-secret/log", f"home is {home}.",
                          f"\x1b[31m{home}/.sbx/login\x1b[0m", "/root/lab-secret " + "x" * 470))
        for env, public in (({"FAKE_QA_DIES": "1"}, "burner gave no done event (exit 5)"),
                            ({"FAKE_QA_GARBAGE": "1"}, "unreadable report.json")):
            p = self.promote(FAKE_QA_STDERR=said, **env)
            line = next(x for x in p.stdout.splitlines() if x.startswith("- `qa/a11y`"))
            self.assertEqual(line.split("; report")[0], f"- `qa/a11y`: {public}")
            for word in ("file://", "lab-secret", "xxx", "\x1b", self.tmp.name, home):
                self.assertNotIn(word, p.stdout)
            self.assertIn("xxx", p.stderr)  # the terminal still says it all
            self.assertIn("xxx", json.loads(self.promote("--json", FAKE_QA_STDERR=said, **env).stdout)["qa"][0]["reason"])

    def test_a_report_outside_the_repository_is_not_located_in_the_body(self):
        self.configure({**QA_PROMOTE, "recipes": ["qa/a11y"]})
        for given in ("file:///opt/lab-secret/report.md", "/opt/lab-secret/report.md", "../../lab-secret/report.md"):
            out = self.promote(FAKE_QA_REPORT_PATH=given).stdout
            self.assertIn("- `qa/a11y`: unreadable report.json\n", out)
            self.assertNotIn("lab-secret", out)
            q = json.loads(self.promote("--json", FAKE_QA_REPORT_PATH=given).stdout)["qa"][0]
            self.assertEqual(q["report"], given)

    def test_the_names_a_report_gives_its_numbers_stay_out_of_the_body(self):
        self.configure({**QA_PROMOTE, "recipes": ["qa/a11y"]})
        p = self.promote(FAKE_QA_REPORT='{"metrics": {"/opt/lab-secret": 0}, "counts": {"findings": 0}}')
        self.assertIn("- `qa/a11y`: burner reports nothing checked", p.stdout)
        self.assertNotIn("lab-secret", p.stdout)
        self.assertIn("lab-secret", p.stderr)

    def test_a_promotion_that_cannot_start_its_qa_says_where_on_the_terminal_alone(self):
        self.configure(QA_PROMOTE)
        block_path = self.lab.root / ".stip/state/promotions/staging/try.json"
        self.land("alpha", command="serve", port=8000, scenarios=["Open /alpha."])
        block_path.mkdir(parents=True)  # a folder where the file goes: it cannot be written
        p = self.promote()
        self.assertEqual(p.stdout.count("what the promotion plays could not be written\n"), 2, p.stdout)
        self.assertNotIn(self.tmp.name, p.stdout)
        self.assertIn("try.json", p.stderr)
        block_path.rmdir()
        runs = block_path.with_name("runs")
        runs.rmdir()  # made by the promotion above, which ran nothing
        runs.write_text("not a folder\n")
        p = self.promote()
        self.assertEqual(p.stdout.count("the commit could not be checked out\n"), 2, p.stdout)
        self.assertNotIn(self.tmp.name, p.stdout)
        self.assertIn(self.tmp.name, p.stderr)

    def test_a_promotion_that_played_nothing_has_no_verdict(self):
        self.configure({**QA_PROMOTE, "recipes": ["qa/scenarios"]})
        void = '{"metrics": {"scenarios_total": 0, "scenarios_passed": 0, "scenarios_failed": 0, "scenarios_blocked": 0}}'
        p = self.promote(FAKE_QA_REPORT=void)
        self.assertIn("| qa/scenarios | error | 0 passed, 0 failed, 0 blocked | can block |", p.stdout)
        self.assertIn("- `qa/scenarios`: no scenario was played; report `", p.stdout)
        self.assertIn("promotion QA qa/scenarios: error, 0 passed, 0 failed, 0 blocked (no scenario was played)", p.stderr)
        self.assertEqual(len(self.calls()), 1)

    def test_the_inputs_the_health_and_the_runs_dir_reach_burner(self):
        self.configure({**QA_PROMOTE, "health": "/up"}, **{"PRODUCT.md": "# P\n", "DESIGN.md": "# D\n"})
        p = self.lab.stip("promote", "staging", "--qa", "--dry-run", "--json", env=self.env)
        data = json.loads(p.stdout)  # the progress goes to stderr: stdout is the JSON alone
        self.assertIn("promotion QA qa/a11y", p.stderr)
        self.assertEqual([(x["passed"], x["blocked"], x["runs"]) for x in data["qa"]], [(3, 1, 1), (3, 1, 1)])
        runs = (self.lab.root / ".stip/state/promotions/staging/runs").resolve()
        for argv in self.calls():
            self.assertEqual(argv[argv.index("--app-health") + 1], "/up")
            self.assertEqual(Path(argv[argv.index("--runs-dir") + 1]).resolve(), runs)
            prompts = [Path(argv[i + 1]) for i, x in enumerate(argv) if x == "--prompt-file"]
            self.assertEqual([x.name for x in prompts], ["PRODUCT.md", "DESIGN.md"])
            self.assertEqual({x.parent for x in prompts}, {Path(argv[argv.index("--target-app") + 1])})
        self.assertTrue(Path(data["qa"][0]["report"]).is_file(), "the report outlives the frozen worktree")
        self.assertEqual(self.lab.git("status", "--porcelain"), "")

    def test_the_frozen_commit_is_the_source_branch_not_the_checkout(self):
        self.configure(QA_PROMOTE)
        dev = self.lab.git("rev-parse", "dev")
        self.lab.git("switch", "-q", "-c", "elsewhere")
        (self.lab.root / "later.txt").write_text("not promoted\n")
        self.lab.git("add", "-A")
        self.lab.git("commit", "-q", "-m", "wip")
        data = json.loads(self.lab.stip("promote", "staging", "--qa", "--dry-run", "--json", env=self.env).stdout)
        self.assertEqual(data["qa_commit"], dev)

    def test_a_worktree_left_by_a_stopped_promotion_is_replaced(self):
        self.configure(QA_PROMOTE)
        left = self.lab.root / ".stip/worktrees/promote-staging"
        self.lab.git("worktree", "add", "-q", "--detach", str(left), "main")
        data = json.loads(self.lab.stip("promote", "staging", "--qa", "--dry-run", "--json", env=self.env).stdout)
        self.assertEqual([x["state"] for x in data["qa"]], ["passed", "passed"])
        self.assertFalse(left.exists())
        self.assertNotIn("promote-staging", self.lab.git("worktree", "list"))

    def test_nothing_to_promote_runs_nothing(self):
        self.configure(QA_PROMOTE)
        self.lab.git("branch", "-f", "staging", "dev")
        p = self.lab.stip("promote", "staging", "--qa", "--dry-run", "--json", env=self.env)
        data = json.loads(p.stdout)
        self.assertEqual((data["commits"], data["qa"], data["qa_commit"]), (0, [], None))
        self.assertEqual(self.calls(), [])

    def test_bad_pages_are_refused_before_the_branches_are_looked_at(self):
        self.configure({**QA_PROMOTE, "pages": ["about"]})
        self.lab.git("branch", "-D", "staging")
        p = self.lab.stip("promote", "staging", "--qa", "--dry-run", check=False, env=self.env)
        self.assertEqual(p.returncode, 1)
        self.assertIn('qa_promote cannot run: its pages are ["about"]', p.stderr)
        self.assertEqual(self.calls(), [])
        p = self.lab.stip("promote", "staging", "--dry-run", check=False, env=self.env)  # without --qa, nothing reads them
        self.assertIn("staging does not exist", p.stderr)

    def test_an_unusable_kit_is_refused_before_the_branches_are_looked_at(self):
        self.configure({**QA_PROMOTE, "command": ""})
        self.lab.git("branch", "-D", "staging")
        p = self.lab.stip("promote", "staging", "--qa", "--dry-run", check=False, env=self.env)
        self.assertEqual(p.returncode, 1)
        self.assertIn("qa_promote cannot run: it has no command", p.stderr)
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()
