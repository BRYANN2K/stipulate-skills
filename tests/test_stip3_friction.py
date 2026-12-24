"""What must not hold a build back: a doc nobody had to change, a setting corrected after the approval, tests
already seen failing, a folder two specs share, dollars on a subscription, a plan limit in the middle of the night."""
import datetime
import importlib.util
import json
import os
import pty
import select
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zoneinfo
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_builder_sandbox import FAKE_BURNER  # noqa: E402
from test_stip3_engine import CI_GH, ENGINE, FAKE, RED, Lab  # noqa: E402

_spec = importlib.util.spec_from_file_location("stip_engine_for_friction", ENGINE)
stip = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(stip)


class FrictionTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def lab(self, **cfg) -> Lab:
        return Lab(self.tmp, **cfg)

    def edit(self, lab: Lab, sid: str, **fields) -> None:
        path = lab.root / ".stip/drafts" / sid / "spec.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), **fields}, indent=2))

    def events(self, lab: Lab, sid: str) -> list[str]:
        return [h["event"] for h in lab.state(sid)["history"]]

    def built(self, lab: Lab, sid: str, attempts: int = 1) -> dict:
        st = lab.state(sid)
        self.assertEqual((st["status"], st.get("proven"), st["attempts"]), ("pr", True, attempts), st["history"])
        return st


class DocsTest(FrictionTest):
    def test_a_doc_nobody_changed_is_a_remark_and_not_a_red_build(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.plan(alpha=["nodocs"])
        lab.stip("run")
        st = self.built(lab, "alpha")
        self.assertEqual(st["evidence"][-1]["docs_missing"], ["docs/alpha.md"])
        self.assertIn("docs/alpha.md ✗", (lab.root / ".stip/state/alpha/notes.md").read_text())
        self.assertIn("> **Docs not changed**: docs/alpha.md.", (lab.root / st["pr"]).read_text())
        review = (lab.root / ".stip/state/alpha/steps/02-review/prompt.md").read_text()
        self.assertIn("The spec lists these docs, and the build did not change them: docs/alpha.md.", review)

    def test_docs_that_changed_say_nothing(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.stip("run")
        st = self.built(lab, "alpha")
        self.assertNotIn("Docs not changed", (lab.root / st["pr"]).read_text())
        self.assertNotIn("did not change them", (lab.root / ".stip/state/alpha/steps/02-review/prompt.md").read_text())

    def test_a_red_build_still_names_the_docs_it_forgot(self):
        lab = self.lab()
        lab.spec("alpha")
        (lab.root / ".stip/drafts/alpha/spec.json").write_text(json.dumps(
            {**json.loads((lab.root / ".stip/drafts/alpha/spec.json").read_text()), "docs": ["docs/other.md"]}))
        lab.plan(alpha=["wrong", "right"])
        lab.stip("run")
        self.built(lab, "alpha", attempts=2)
        self.assertIn("These docs were not updated: docs/other.md",
                      (lab.root / ".stip/state/alpha/steps/02-build-2/prompt.md").read_text())

    def test_a_listed_folder_counts_what_changed_in_it(self):
        lab = self.lab()
        lab.spec("alpha", approve=False)
        self.edit(lab, "alpha", docs=["docs/", "docs/*.md", "guide/"])
        lab.stip("approve", "alpha")
        lab.stip("run")
        self.assertEqual(self.built(lab, "alpha")["evidence"][-1]["docs_missing"], ["guide/"])

    def test_a_doc_with_an_accent_in_its_name_is_seen(self):
        lab = self.lab()
        lab.spec("alpha", approve=False)
        self.edit(lab, "alpha", docs=["docs/référence.md"])
        lab.stip("approve", "alpha")
        lab.stip("run")
        st = lab.state("alpha")
        (Path(st["worktree"]) / "docs/référence.md").write_text("à jour\n")
        lab.git("-C", st["worktree"], "add", "-A")
        lab.git("-C", st["worktree"], "commit", "-q", "-m", "docs: référence")
        s = stip.Stip(lab.root)
        self.assertEqual(stip.evaluate(s, "alpha", s.load("alpha"))[1]["docs_missing"], [])

    def test_a_page_that_moved_counts_as_changed(self):
        lab = self.lab()
        (lab.root / "docs").mkdir()
        (lab.root / "docs/old.md").write_text("one page\nof some length\n")
        lab.git("add", "-A")
        lab.git("commit", "-q", "-m", "docs: a page")
        lab.spec("alpha", approve=False)
        self.edit(lab, "alpha", docs=["docs/old.md"])
        lab.stip("approve", "alpha")
        lab.stip("run")
        st = self.built(lab, "alpha")
        self.assertEqual(st["evidence"][-1]["docs_missing"], ["docs/old.md"])
        lab.git("-C", st["worktree"], "mv", "docs/old.md", "docs/new.md")
        lab.git("-C", st["worktree"], "commit", "-q", "-m", "docs: move the page")
        s = stip.Stip(lab.root)
        self.assertEqual(stip.evaluate(s, "alpha", s.load("alpha"))[1]["docs_missing"], [])

    def test_the_names_a_list_of_docs_may_hold(self):
        for pattern, path in (("docs/a.md", "docs/a.md"), ("docs/", "docs/sub/a.md"), ("./docs", "docs/a.md"),
                              ("docs/*.md", "docs/a.md"), ("docs/**/*.md", "docs/a.md"), ("docs/**/*.md", "docs/sub/a.md")):
            self.assertTrue(stip.owned_by([pattern], path), pattern)
        for pattern, path in (("docs/a.md", "docs/a.mdx"), ("docs/**/*.md", "docs/a.txt"), ("doc", "docs/a.md"), ("", "docs/a.md")):
            self.assertFalse(stip.owned_by([pattern], path), pattern)


class SettingsTest(FrictionTest):
    def test_settings_corrected_after_the_approval_keep_it(self):
        lab = self.lab()
        lab.spec("alpha")
        self.edit(lab, "alpha", docs=["docs/alpha.md", "guide.md"], files=["src/"], max_attempts=2, max_cost_usd=3,
                  risk="high", group="answers")
        view = json.loads(lab.stip("status", "--json").stdout)["specs"][0]
        self.assertEqual((view["status"], view["max_attempts"], view["group"]), ("approved", 2, "answers"))
        self.assertIn("Ready now: alpha\n", lab.stip("run", "--dry-run").stdout)
        lab.stip("run")
        st = self.built(lab, "alpha")
        self.assertEqual((st["files"], st["max_attempts"], st["max_cost_usd"], st["group"]),
                         (["docs/alpha.md", "guide.md", "src/"], 2, 3.0, "answers"))
        self.assertIn("settings taken from the draft: docs, files, group, max_attempts, max_cost_usd, risk",
                      self.events(lab, "alpha"))
        self.assertEqual(json.loads((Path(st["worktree"]) / ".stip/specs/alpha/spec.json").read_text())["max_attempts"], 2)
        self.assertEqual(self.events(lab, "alpha").count("approved"), 1)
        self.assertIn("> **Corrected since the approval**: docs, files, group, max_attempts, max_cost_usd, risk.",
                      (lab.root / ".stip/state/alpha/notes.md").read_text())

    def test_notes_say_nothing_of_settings_nobody_corrected(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.stip("run")
        self.built(lab, "alpha")
        self.assertNotIn("Corrected since", (lab.root / ".stip/state/alpha/notes.md").read_text())

    def test_a_claude_agent_may_not_edit_what_decides_its_limits(self):
        engine = Path("/repo/.stip")
        wanted = {f"{tool}(//repo/.stip/{x})" for tool in ("Edit", "Write") for x in ("drafts/**", "state/**", "config.json")}
        for own in ([], ["--settings", json.dumps({"permissions": {"deny": ["Bash(rm*)"]}})]):
            command = stip.with_agent_deny(["claude", *own], Path("/repo"), "builder", None, engine)
            deny = json.loads(command[command.index("--settings") + 1])["permissions"]["deny"]
            self.assertLessEqual(wanted, set(deny))
            self.assertEqual(len(deny), len(set(deny)))
        command = stip.with_agent_deny(["claude"], Path("/repo"), "builder", None)  # a revision, asked for by the tech lead, writes the draft
        self.assertFalse(wanted & set(json.loads(command[command.index("--settings") + 1])["permissions"]["deny"]))

    def test_an_agent_that_touches_the_contract_gets_the_corrected_one_back(self):
        lab = self.lab()
        lab.spec("alpha")
        self.edit(lab, "alpha", max_attempts=3)
        lab.plan(alpha=["tamper", "right"])
        lab.stip("run")
        st = self.built(lab, "alpha", attempts=2)
        self.assertEqual(json.loads((Path(st["worktree"]) / ".stip/specs/alpha/spec.json").read_text())["max_attempts"], 3)
        self.assertFalse((Path(st["worktree"]) / "tests/acceptance/alpha/extra_test.py").exists())

    def test_what_the_spec_promises_still_needs_a_new_approval(self):
        lab = self.lab()
        for n, change in enumerate((
                lambda d, sid: (d / "contract.md").write_text((d / "contract.md").read_text() + "- AC-2: more.\n"),
                lambda d, sid: (d / "tests/extra_test.py").write_text("raise SystemExit(1)\n"),
                lambda d, sid: self.edit(lab, sid, acceptance="true"),
                lambda d, sid: self.edit(lab, sid, title="something else"),
                lambda d, sid: self.edit(lab, sid, **{"try": {"command": "rm -rf build", "scenarios": []}}),
                lambda d, sid: self.edit(lab, sid, questions=["42 or 43?"]),
                lambda d, sid: self.edit(lab, sid, unknown="field"),
                lambda d, sid: (d / "spec.json").write_text("{"),
                lambda d, sid: (d / "spec.json").write_text("[]"))):
            sid = f"s{n}"
            lab.spec(sid)
            self.edit(lab, sid, max_attempts=5)  # a setting as well: it does not hide the rest
            change(lab.root / ".stip/drafts" / sid, sid)
            specs = {v["id"]: v["status"] for v in json.loads(lab.stip("status", "--json").stdout)["specs"]}
            self.assertEqual(specs[sid], "changed", f"change {n}")
        self.assertIn("s0: the draft changed since approval", lab.stip("run").stdout)
        self.assertEqual({lab.state(f"s{n}")["status"] for n in range(9)}, {"changed"})

    def test_a_setting_that_cannot_be_read_needs_an_approval(self):
        lab = self.lab()
        lab.spec("alpha")
        for bad, why in (({"max_attempts": "many"}, "cannot be read"), ({"max_cost_usd": "cheap"}, "cannot be read"),
                         ({"max_attempts": float("inf")}, "cannot be read"), ({"max_cost_usd": float("nan")}, "cannot be read"),
                         ({"group": ["answers"]}, "cannot be read"),
                         ({"files": 3}, "are lists of names"), ({"depends_on": 3}, "are lists of names"), ({"docs": [3]}, "are lists of names"),
                         ({"depends_on": ["typo"]}, "unknown dependency: typo"),
                         ({"docs": ["PRODUCT.md"]}, "only the tech lead changes the project inputs"),
                         ({"files": ["design/logo.svg"]}, "only the tech lead changes the project inputs")):
            self.edit(lab, "alpha", **bad)
            view = json.loads(lab.stip("status", "--json").stdout)["specs"][0]
            self.assertEqual(view["status"], "changed", bad)
            refused = lab.stip("approve", "alpha", check=False)
            self.assertEqual(refused.returncode, 1, bad)
            self.assertIn(why, refused.stderr)
            self.edit(lab, "alpha", max_attempts=4, max_cost_usd=None, files=["src/alpha.py"], docs=[], depends_on=[], group="")
            self.assertEqual(json.loads(lab.stip("status", "--json").stdout)["specs"][0]["status"], "approved")

    def test_an_old_approval_of_settings_this_engine_refuses_stops_nobody(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.spec("beta")
        self.edit(lab, "alpha", docs="README.md")  # a text: the older engine approved it
        path = lab.root / ".stip/state/alpha.json"
        state = {k: v for k, v in json.loads(path.read_text()).items() if k != "contract"}
        s = stip.Stip(lab.root)
        path.write_text(json.dumps({**state, "hash": s.digest(s.contract_files("alpha"))}))
        specs = {v["id"]: v["status"] for v in json.loads(lab.stip("status", "--json").stdout)["specs"]}
        self.assertEqual(specs, {"alpha": "approved", "beta": "approved"})
        lab.stip("run")
        self.built(lab, "beta")

    def test_a_contract_put_back_to_an_older_approval_needs_a_new_one(self):
        lab = self.lab()
        lab.spec("alpha")
        contract, path = lab.root / ".stip/drafts/alpha/contract.md", lab.root / ".stip/state/alpha.json"
        first, stands = contract.read_text(), json.loads(path.read_text())["contract"]
        contract.write_text(first + "- AC-2: more.\n")
        lab.stip("approve", "alpha")
        path.write_text(json.dumps({**json.loads(path.read_text()), "contract": stands}))  # as an older engine leaves it
        self.assertIn("Ready now: alpha\n", lab.stip("run", "--dry-run").stdout)
        contract.write_text(first)
        self.assertEqual(json.loads(lab.stip("status", "--json").stdout)["specs"][0]["status"], "changed")

    def test_an_approval_from_an_older_engine_stands_on_the_whole_draft(self):
        lab = self.lab()
        lab.spec("alpha")
        path = lab.root / ".stip/state/alpha.json"
        path.write_text(json.dumps({k: v for k, v in json.loads(path.read_text()).items() if k != "contract"}))
        self.assertIn("Ready now: alpha\n", lab.stip("run", "--dry-run").stdout)
        self.edit(lab, "alpha", max_attempts=2)
        self.assertEqual(json.loads(lab.stip("status", "--json").stdout)["specs"][0]["status"], "changed")

    def test_an_order_given_after_the_approval_is_followed(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.spec("beta")
        self.edit(lab, "alpha", depends_on=["beta"])
        self.assertIn("alpha: waits for beta (approved)", lab.stip("run", "--dry-run").stdout)
        lab.stip("run")
        self.assertEqual((self.built(lab, "alpha")["base"], self.built(lab, "beta")["base"]), ("bot/beta", "dev"))

    def test_a_parked_spec_goes_on_with_the_corrected_settings_and_its_code(self):
        lab = self.lab()
        lab.spec("alpha", max_attempts=1)
        lab.plan(alpha=["park", "tamper", "right"])
        lab.stip("run")
        before = lab.state("alpha")
        self.assertEqual(before["status"], "parked")
        self.edit(lab, "alpha", max_attempts=5, docs=["docs/alpha.md", "guide.md"])
        lab.stip("answer", "alpha", "42, and here are more attempts")
        lab.stip("run")
        st = self.built(lab, "alpha", attempts=3)
        self.assertEqual((st["max_attempts"], st["spec_commit"], st["branch"]), (5, before["spec_commit"], "bot/alpha"))
        self.assertIn("settings taken from the draft: docs, max_attempts", self.events(lab, "alpha"))
        kept = json.loads((Path(st["worktree"]) / ".stip/specs/alpha/spec.json").read_text())
        self.assertEqual((kept["max_attempts"], kept["docs"]), (5, ["docs/alpha.md", "guide.md"]))  # tamper undone, settings kept
        self.assertFalse((Path(st["worktree"]) / "tests/acceptance/alpha/extra_test.py").exists())

    def test_a_contract_edited_while_the_spec_is_parked_does_not_reach_its_build(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.plan(alpha=["park", "right"])
        lab.stip("run")
        with (lab.root / ".stip/drafts/alpha/contract.md").open("a") as f:
            f.write("- AC-2: sneaked in.\n")
        self.edit(lab, "alpha", max_attempts=6)
        lab.stip("answer", "alpha", "42")
        lab.stip("run")
        st = self.built(lab, "alpha", attempts=2)
        self.assertEqual(st["max_attempts"], 4)
        self.assertNotIn("sneaked", (Path(st["worktree"]) / ".stip/specs/alpha/contract.md").read_text())

    def test_a_worktree_that_is_gone_stops_only_its_own_spec(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.plan(alpha=["park", "right"])
        lab.stip("run")
        shutil.rmtree(lab.state("alpha")["worktree"])
        self.edit(lab, "alpha", max_attempts=5)
        lab.stip("answer", "alpha", "42")
        lab.spec("beta")
        lab.stip("run")
        self.built(lab, "beta")
        self.assertEqual(lab.state("alpha")["status"], "error")

    def test_corrected_settings_that_a_merge_left_open_keeps_out_are_asked_for(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.plan(alpha=["park", "right"])
        lab.stip("run")
        wt = lab.state("alpha")["worktree"]
        (lab.root / "NOTES.md").write_text("on dev meanwhile\n")
        lab.git("add", "-A")
        lab.git("commit", "-q", "-m", "docs: notes")
        lab.git("-C", wt, "merge", "-q", "--no-commit", "--no-ff", "dev")
        self.edit(lab, "alpha", max_attempts=5)
        lab.stip("answer", "alpha", "42")
        lab.spec("beta")
        out = lab.stip("run").stdout
        self.assertIn("alpha: not started: its corrected settings cannot be written on bot/alpha. Finish or abort what is open in "
                      f"{wt}, then run again.\n", out)
        self.built(lab, "beta")  # the others go on
        self.assertEqual((lab.state("alpha")["status"], lab.state("alpha")["attempts"]), ("resume", 1))
        lab.git("-C", wt, "merge", "--abort")
        lab.stip("run")
        self.assertEqual(self.built(lab, "alpha", attempts=2)["max_attempts"], 5)
        self.assertEqual(json.loads((Path(wt) / ".stip/specs/alpha/spec.json").read_text())["max_attempts"], 5)

    def test_a_contract_folder_deleted_in_the_worktree_comes_back_with_the_corrected_settings(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.plan(alpha=["park", "right"])
        lab.stip("run")
        kept = Path(lab.state("alpha")["worktree"]) / ".stip/specs/alpha"
        shutil.rmtree(kept)
        self.edit(lab, "alpha", max_attempts=5)
        lab.stip("answer", "alpha", "42")
        lab.stip("run")
        self.assertEqual(self.built(lab, "alpha", attempts=2)["max_attempts"], 5)
        self.assertEqual(sorted(x.name for x in kept.iterdir()), ["contract.md", "spec.json"])


class ApprovalTest(FrictionTest):
    """The acceptance command of these specs leaves one line per run in ran.log."""

    def setUp(self) -> None:
        super().setUp()
        self.log = self.tmp / "ran.log"
        self.repo = self.lab(acceptance=f"echo ran >> {self.log}; python3 {{tests}}")

    def ran(self) -> int:
        return len(self.log.read_text().splitlines()) if self.log.exists() else 0

    def test_tests_already_seen_failing_are_not_run_again(self):
        self.repo.spec("alpha", approve=False)
        self.assertNotEqual(self.repo.stip("draft-test", "alpha", check=False).returncode, 0)
        self.edit(self.repo, "alpha", docs=["guide.md"])
        with (self.repo.root / ".stip/drafts/alpha/contract.md").open("a") as f:
            f.write("\nA clearer sentence.\n")
        (self.repo.root / "NOTES.md").write_text("the base moved, outside the spec's files\n")
        self.repo.git("add", "-A")
        self.repo.git("commit", "-q", "-m", "docs: notes")
        out = self.repo.stip("approve", "alpha").stdout
        self.assertIn("Its tests were seen failing on ", out)
        self.assertIn("not run again", out)
        self.assertEqual((self.ran(), self.repo.state("alpha")["status"]), (1, "approved"))
        self.repo.stip("approve", "alpha", "--retest")
        self.assertEqual(self.ran(), 2)

    def test_an_approval_leaves_its_own_run_for_the_next_one(self):
        self.repo.spec("alpha")
        self.repo.stip("approve", "alpha")
        self.assertEqual(self.ran(), 1)

    def test_they_run_again_when_something_they_judge_changed(self):
        self.repo.spec("alpha", files=["src/alpha.py", "lib/"])
        draft, runs = self.repo.root / ".stip/drafts/alpha", 1
        (self.repo.root / "lib").mkdir()

        def approve_again(why: str) -> None:
            nonlocal runs
            self.repo.stip("approve", "alpha")
            runs += 1
            self.assertEqual(self.ran(), runs, why)
            self.repo.stip("approve", "alpha")
            self.assertEqual(self.ran(), runs, f"{why}: seen once is enough")

        (draft / "tests/other_test.py").write_text("raise SystemExit(1)\n")
        approve_again("the tests changed")
        self.edit(self.repo, "alpha", acceptance=f"echo ran >> {self.log}; python3 -B {{tests}}")
        approve_again("the command changed")
        (self.repo.root / "lib/new.py").write_text("x = 1\n")
        approve_again("a new file in a folder it owns")
        (self.repo.root / "lib/new.py").write_text("x = 2\n")
        self.repo.git("add", "-A")
        self.repo.git("commit", "-q", "-m", "feat: x")
        approve_again("a commit in a folder it owns")
        (self.repo.root / "lib/réponse.txt").write_text("41\n")
        approve_again("a new file with an accent in its name")
        (self.repo.root / "lib/réponse.txt").write_text("42\n")
        approve_again("what it holds changed")
        (self.repo.root / "lib/new.py").unlink()
        approve_again("a file it owns is gone")
        self.edit(self.repo, "alpha", files=[])
        (self.repo.root / "README.md").write_text("# changed\n")
        approve_again("without files, the whole repository counts")

    def test_they_run_each_time_when_git_cannot_say_what_changed(self):
        self.repo.spec("alpha", approve=False)
        for n, path in enumerate(("../shared/lib.py", "/src/alpha.py")):
            self.edit(self.repo, "alpha", files=["src/alpha.py", path])
            self.repo.stip("draft-test", "alpha", check=False)
            self.repo.stip("approve", "alpha")
            self.assertEqual(self.ran(), 2 * n + 2, path)

    def test_tests_that_pass_or_a_record_nobody_can_read_are_run(self):
        self.repo.spec("alpha", approve=False)
        self.repo.stip("draft-test", "alpha", check=False)
        record = self.repo.root / ".stip/state/alpha/draft-test.json"
        for text in ("{", "[]", "{}", json.dumps({**json.loads(record.read_text()), "head": "0" * 40})):
            record.write_text(text)
            before = self.ran()
            self.repo.stip("approve", "alpha")
            self.assertEqual(self.ran(), before + 1, text)
        (self.repo.root / "src").mkdir()
        (self.repo.root / "src/alpha.py").write_text("def answer():\n    return 42\n")
        self.assertIn("already pass", self.repo.stip("approve", "alpha", check=False).stderr)
        self.assertIn("already pass", self.repo.stip("approve", "alpha", check=False).stderr)

    def test_one_command_approves_several_specs_and_names_the_refused_ones(self):
        for sid in ("alpha", "beta", "bare", "gamma"):
            self.repo.spec(sid, approve=False)
        self.edit(self.repo, "beta", questions=["42 or 43?"])
        (self.repo.root / ".stip/drafts/bare/contract.md").unlink()
        p = self.repo.stip("approve", "alpha", "beta", "bare", "gamma", "--said", "je valide tout", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("beta: Approval refused:\n- open questions", p.stderr)
        self.assertIn("bare: Approval refused:\n- contract.md is empty", p.stderr)
        self.assertNotIn("alpha", p.stderr)
        for sid in ("alpha", "gamma"):
            self.assertEqual(self.repo.state(sid)["history"][-1]["said"], "je valide tout")
        self.assertFalse((self.repo.root / ".stip/state/beta.json").exists())


class SharedFilesTest(FrictionTest):
    def test_specs_in_the_same_folder_stack_without_waiting_for_a_merge(self):
        lab = self.lab()
        for sid in ("alpha", "beta", "gamma"):
            lab.spec(sid, files=["src/"])
        self.assertIn("beta: shares files with alpha (approved): starts on top of its pull request, once that is proven",
                      lab.stip("run", "--dry-run").stdout)
        lab.stip("run")
        self.assertEqual([self.built(lab, sid)["base"] for sid in ("alpha", "beta", "gamma")],
                         ["dev", "bot/alpha", "bot/beta"])
        self.assertEqual((lab.state("beta")["depends_on"], lab.state("gamma")["depends_on"]), (["alpha"], ["beta"]))
        self.assertIn("Merge alpha first", lab.stip("accept", "beta", check=False).stderr)
        for sid in ("alpha", "beta", "gamma"):
            lab.stip("accept", sid)
        self.assertEqual({lab.state(sid)["status"] for sid in ("alpha", "beta", "gamma")}, {"merged"})

    def test_a_spec_that_needs_you_still_holds_its_files(self):
        lab = self.lab()
        lab.spec("alpha", files=["src/"])
        lab.spec("beta", files=["src/"])
        lab.plan(alpha=["park", "right"])
        lab.stip("run")
        self.assertEqual((lab.state("alpha")["status"], lab.state("beta")["status"]), ("parked", "approved"))
        self.assertIn("shares files with alpha (parked)", lab.stip("status").stdout)
        lab.stip("answer", "alpha", "42")
        lab.stip("run")
        self.assertEqual(self.built(lab, "beta")["base"], "bot/alpha")

    def test_two_pull_requests_that_do_not_hold_each_other_wait_for_a_merge(self):
        lab = self.lab()
        lab.spec("alpha", files=["src/alpha.py"])
        lab.spec("beta", files=["src/beta.py"])
        lab.spec("gamma", files=["src/"])
        lab.stip("run")
        self.assertEqual(lab.state("gamma")["status"], "approved")
        self.assertIn("gamma: shares files with alpha, beta: starts once one of them is merged",
                      lab.stip("run", "--dry-run").stdout)
        lab.stip("accept", "alpha")
        lab.stip("run")
        self.assertEqual(self.built(lab, "gamma")["base"], "bot/beta")

    def test_a_spec_already_stacked_elsewhere_waits_for_the_merge(self):
        lab = self.lab()
        lab.spec("alpha", files=["src/alpha.py"])
        lab.spec("beta", files=["src/beta.py"])
        lab.spec("gamma", files=["src/beta.py", "src/gamma.py"], depends_on=["alpha"])
        lab.stip("run")
        self.assertEqual(lab.state("gamma")["status"], "approved")
        self.assertIn("gamma: shares files with beta: starts once that is merged", lab.stip("run", "--dry-run").stdout)

    def test_sent_back_and_approved_again_it_stands_alone(self):
        lab = self.lab()
        lab.spec("alpha", files=["src/"])
        lab.spec("beta", files=["src/"])
        lab.stip("run")
        lab.stip("reject", "beta", "not this")
        lab.stip("accept", "alpha")
        lab.stip("approve", "beta")
        self.assertEqual(lab.state("beta")["depends_on"], [])
        lab.stip("run")
        self.assertEqual(self.built(lab, "beta")["base"], "dev")

    def test_nothing_starts_on_top_of_a_build_that_was_sent_back(self):
        lab = self.lab()
        for sid in ("alpha", "beta", "gamma"):
            lab.spec(sid, files=["src/"])
        lab.stip("run")
        lab.stip("reject", "alpha", "not this")
        lab.stip("reject", "beta", "nor this")
        lab.stip("approve", "alpha")
        lab.spec("delta", files=["src/"])
        lab.spec("omega", depends_on=["gamma"])
        out = lab.stip("run").stdout
        self.assertNotIn(": started", out)
        waits = lab.stip("run", "--dry-run").stdout
        gone = "gamma, built on the rejected build of beta: reject gamma too, then approve it again"
        for line in (f"alpha: shares files with {gone}", f"delta: shares files with {gone}", f"omega: waits for {gone}"):
            self.assertIn(line, waits)
        lab.stip("reject", "gamma", "it stands on them")
        lab.stip("run")
        self.assertEqual((self.built(lab, "alpha")["base"], self.built(lab, "delta")["base"]), ("dev", "bot/alpha"))

    def test_a_corrected_spec_does_not_go_on_beside_one_that_has_its_files_now(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.spec("beta")
        lab.plan(alpha=["park", "right"], beta=["park", "right"])
        lab.stip("run")
        self.edit(lab, "alpha", files=["src/"])
        path = lab.root / ".stip/state/beta.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "status": "building"}))  # at work in another run
        lab.stip("answer", "alpha", "42")
        self.assertIn("alpha: shares files with beta: goes on once that is built", lab.stip("run", "--dry-run").stdout)
        path.write_text(json.dumps({**json.loads(path.read_text()), "status": "parked"}))
        self.assertIn("Ready now: alpha\n", lab.stip("run", "--dry-run").stdout)

    def test_the_specs_that_only_leaves_out_hold_nothing(self):
        lab = self.lab(max_parallel=1)
        lab.spec("alpha")
        lab.spec("beta")
        lab.plan(alpha=["park", "right"], beta=["park", "right"])
        self.assertIn("Ready now: beta\n- alpha: left out by --only\n", lab.stip("run", "--dry-run", "--only", "beta").stdout)
        lab.stip("run", "--only", "beta")  # alpha was approved first, and there is one slot
        self.assertEqual((lab.state("alpha")["status"], lab.state("beta")["status"]), ("approved", "parked"))
        lab.stip("run")
        self.edit(lab, "beta", files=["src/"])
        lab.stip("answer", "alpha", "42")
        lab.stip("answer", "beta", "42")
        lab.stip("run", "--only", "beta")  # they share files since the correction, and alpha does not go on now
        self.built(lab, "beta", attempts=2)
        self.assertEqual(lab.state("alpha")["status"], "resume")

    def test_a_start_that_fails_leaves_nothing_behind(self):
        lab = self.lab()
        lab.spec("alpha", files=["src/"])
        lab.stip("run")
        lab.spec("beta", files=["src/"])
        hook = lab.root / ".git/hooks/pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\necho no commit today >&2\nexit 1\n")
        hook.chmod(0o755)
        self.assertRegex(lab.stip("run").stdout, r"beta: not started: git commit .* failed")
        st = lab.state("beta")
        self.assertEqual((st["status"], st["depends_on"], st.get("branch")), ("approved", [], None))
        self.assertEqual((lab.git("branch", "--list", "bot/beta"), (lab.root / ".stip/worktrees/beta").exists()), ("", False))
        hook.unlink()
        lab.stip("run")
        self.assertEqual(self.built(lab, "beta")["base"], "bot/alpha")

    def test_where_a_merge_keeps_no_commit_the_second_one_waits_for_it(self):
        lab = self.lab(merge_method="squash")
        lab.spec("alpha", files=["src/"])
        lab.spec("beta", files=["src/"])
        lab.stip("run")
        self.assertIn("beta: shares files with alpha (pr): starts once that is merged", lab.stip("run", "--dry-run").stdout)
        lab.stip("accept", "alpha")
        lab.stip("run")
        self.assertEqual(self.built(lab, "beta")["base"], "dev")

    def test_a_run_asks_github_how_it_merges_and_the_views_read_it(self):
        lab = self.lab()
        gh, down = self.tmp / "bin/gh", self.tmp / "down"  # it fails for as long as `down` holds a line
        gh.parent.mkdir()
        gh.write_text(f"#!/bin/sh\nif [ -s '{down}' ]; then sed -i.bak 1d '{down}'; echo 'HTTP 502: Bad Gateway' >&2; exit 1; fi\n"
                      """echo '{"mergeCommitAllowed": false, "squashMergeAllowed": true, "rebaseMergeAllowed": true}'\n""")
        gh.chmod(0o755)
        with mock.patch.dict(os.environ, PATH=f"{gh.parent}{os.pathsep}{os.environ['PATH']}"), \
                mock.patch.object(stip, "GH_TRIES", (0, 0, 0)):
            asked = lambda: stip.merges_as(s)
            s = stip.Stip(lab.root)
            self.assertEqual(asked(), "merge")  # a view asks nobody
            s = stip.Stip(lab.root)
            s.asks_github = True
            self.assertEqual(asked(), "merge")  # nor does a run without a remote
            lab.git("remote", "add", "origin", "https://example.invalid/lab.git")
            for failures, method in ((0, "squash"), (2, "squash"), (3, "merge")):  # it may fail once or twice
                down.write_text("down\n" * failures)
                s.method = None
                self.assertEqual((asked(), down.read_text()), (method, ""))
            (lab.root / ".stip/state/run.beat").write_text(json.dumps({"ended": stip.now(), "merges_as": "squash"}))
            s = stip.Stip(lab.root)
            self.assertEqual(asked(), "squash")


class DollarsTest(FrictionTest):
    def test_no_dollar_ceiling_unless_you_set_one(self):
        lab = self.lab()
        self.assertNotIn("max_cost_usd", json.loads((lab.root / ".stip/config.json").read_text()))
        lab.spec("alpha")
        self.assertNotIn("max_cost_usd", json.loads((lab.root / ".stip/drafts/alpha/spec.json").read_text()))
        self.assertEqual(lab.state("alpha")["max_cost_usd"], stip.NO_CEILING)  # a number: an older engine compares it
        path = lab.root / ".stip/state/alpha.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "cost_usd": 5000.0}))
        lab.stip("run")
        self.built(lab, "alpha")

    def test_a_ceiling_you_set_still_stops_the_attempts(self):
        for where in ("config", "spec"):
            with self.subTest(where), tempfile.TemporaryDirectory() as tmp:
                lab = Lab(Path(tmp), **({"max_cost_usd": 0.01} if where == "config" else {}))
                lab.spec("alpha", approve=False)
                if where == "spec":
                    self.edit(lab, "alpha", max_cost_usd=0.01)
                lab.stip("approve", "alpha")
                lab.plan(alpha=["wrong", "right"])
                lab.stip("run")
                st = lab.state("alpha")
                self.assertEqual((st["attempts"], st["proven"]), (1, False))
                self.assertEqual(st["unproven_reason"], "the cost budget ($0.01) ran out")


# `limited.py <role>`, in front of the fake agent: while left-<role> holds a number above 0, the plan's limit is reached,
# for the prompts that hold the text of `only` when there is one. `said-<role>` and `only-<role>` are for that role alone.
LIMITED = f"""import json, os, subprocess, sys, time
from pathlib import Path
role, prompt, here = sys.argv[1], sys.stdin.read(), Path(__file__).parent
def read(name):
    return next((f.read_text() for f in (here / f"{{name}}-{{role}}", here / name) if f.exists()), "")
left, said = here / f"left-{{role}}", read("said")
n = int(left.read_text()) if left.exists() else 0
if n and read("only") in prompt:
    left.write_text(str(n - 1))
    worked = (here / "worked").exists()
    if worked:
        Path("half.txt").write_text("half of the work\\n")
    print(json.dumps({{"type": "result", "is_error": True, "result": said, "total_cost_usd": 0.5 if worked else 0,
                      "usage": {{"input_tokens": 9 * worked, "output_tokens": 7 * worked}}}}))
    sys.exit(1)
end = time.monotonic() + 60
while (here / "hold").exists() and time.monotonic() < end:  # at work for as long as the test needs
    time.sleep(0.05)
sys.exit(subprocess.run([sys.executable, {str(FAKE)!r}, role], input=prompt, text=True).returncode)
"""


class PlanLimitTest(FrictionTest):
    def setUp(self) -> None:
        super().setUp()
        gate = self.tmp / "limited.py"
        gate.write_text(LIMITED)
        self.agents = {r: [sys.executable, str(gate), r] for r in ("builder", "reviewer")}

    def limited(self, times: int, role: str = "builder", said: str = "You've hit your session limit", **cfg) -> Lab:
        (self.tmp / f"left-{role}").write_text(str(times))
        (self.tmp / "said").write_text(said)
        return self.lab(agents=self.agents, **{"limit_retry_s": 0.2, **cfg})

    def test_the_run_waits_for_the_plan_and_goes_on(self):
        lab = self.limited(3)
        lab.spec("alpha")
        out = lab.stip("run").stdout
        self.built(lab, "alpha")
        self.assertIn("the plan's limit is reached (You've hit your session limit): trying again at ", out)
        self.assertEqual(self.events(lab, "alpha").count(
            "paused: the builder could not start: You've hit your session limit"), 3)

    def test_the_reviewer_waits_too_and_nothing_is_built_twice(self):
        lab = self.limited(2, "reviewer")
        lab.spec("alpha")
        lab.stip("run")
        st = self.built(lab, "alpha")
        self.assertEqual(st["review"]["verdict"], "ok")
        self.assertEqual([c["role"] for c in lab.calls()], ["builder", "reviewer"])

    def test_a_limit_in_the_middle_of_the_work_spends_no_attempt_and_keeps_it(self):
        (self.tmp / "worked").write_text("")
        lab = self.limited(1)
        lab.spec("alpha")
        lab.stip("run")
        st = self.built(lab, "alpha")
        self.assertEqual((Path(st["worktree"]) / "half.txt").read_text(), "half of the work\n")
        self.assertAlmostEqual(st["cost_usd"], 0.52)  # what the cut step used, then the builder and the reviewer
        self.assertEqual(st["tokens"]["out"], 7)

    def test_half_a_review_fix_is_made_again_from_the_green_build(self):
        (self.tmp / "worked").write_text("")
        (self.tmp / "only").write_text("The build is green. A fresh reviewer read the diff")
        lab = self.limited(1)
        lab.spec("alpha")
        lab.plan(alpha=["right", "right"], **{"review:alpha": "changes"})
        lab.stip("run")
        st = self.built(lab, "alpha")
        self.assertTrue(st["review"]["fixed"])
        self.assertFalse((Path(st["worktree"]) / "half.txt").exists())
        self.assertIn("half.txt", lab.git("ls-tree", "-r", "--name-only", "refs/stip/swept/alpha"))
        self.assertAlmostEqual(st["cost_usd"], 0.53)
        self.assertFalse([e for e in self.events(lab, "alpha") if e.startswith("checked again")])  # nothing moved: no replay

    def test_the_fix_of_a_red_ci_waits_too(self):
        gh = self.tmp / "gh"
        (gh / "bin").mkdir(parents=True)
        (gh / "bin/gh").write_text(CI_GH)
        (gh / "bin/gh").chmod(0o755)
        subprocess.run(["git", "init", "-q", "--bare", str(gh / "origin.git")], check=True)
        (gh / "ci.json").write_text(json.dumps({"checks": [RED], "required": ["test"]}))
        for role, only, builders in (("builder", "the PR's CI is red", 2), ("reviewer", "Diff of the CI fix alone", 2)):
            with self.subTest(role), tempfile.TemporaryDirectory() as tmp:
                self.tmp = Path(tmp)
                self.setUp_gate()
                (self.tmp / "only").write_text(only)
                lab = self.limited(2, role, ci_poll_s=0.1, ci_wait_s=20)
                lab.env.update(PATH=f"{gh / 'bin'}{os.pathsep}{lab.env['PATH']}", CI_GH_DIR=str(gh))
                lab.git("remote", "add", "origin", str(gh / "origin.git"))
                lab.git("push", "-q", "-f", "origin", "dev")
                lab.spec("alpha")
                lab.plan(alpha=["right", "cifix"])
                lab.stip("run")
                st = lab.state("alpha")
                self.assertEqual((st["status"], st["attempts"], st["ci"]["state"], st["ci"]["fixes"]), ("pr", 2, "pass", 1), st["history"])
                self.assertEqual([c["role"] for c in lab.calls()].count("builder"), builders)
                self.assertEqual(self.events(lab, "alpha").count(f"paused: the {role} could not start: You've hit your session limit"), 2)
                lab.git("push", "-q", "origin", "--delete", "bot/alpha")

    def test_a_builder_in_the_sandbox_cut_in_its_work_keeps_its_patch(self):
        burner, mark = self.tmp / "bin/burner", self.tmp / "limited-once"
        burner.parent.mkdir()
        cut = {"type": "result", "is_error": True, "result": "You've hit your session limit", "total_cost_usd": 0.4,
               "usage": {"input_tokens": 9, "output_tokens": 7}}
        seam = 'art.mkdir(parents=True)\n'
        self.assertEqual(FAKE_BURNER.count(seam), 1)
        burner.write_text(FAKE_BURNER.replace(seam, seam + f"""
if not Path({str(mark)!r}).exists():
    Path({str(mark)!r}).write_text("")
    (run_dir / "logs").mkdir()
    (run_dir / "logs" / "agent.log").write_text({json.dumps(cut)!r})
"""))
        burner.chmod(0o755)
        lab = self.lab(builder_sandbox="dev/agent-dev", limit_retry_s=0.2)
        lab.env.update(PATH=f"{burner.parent}{os.pathsep}{lab.env['PATH']}", FAKE_BURNER_LOG=str(self.tmp / "burner.log"),
                       FAKE_SANDBOX_MODES="wrong,repair")  # the first patch is half of the work
        lab.spec("alpha")
        out = lab.stip("run").stdout
        st = self.built(lab, "alpha")
        self.assertIn("paused before its next attempt: the builder could not start: You've hit your session limit\n", out)  # no word on signing in
        prompts = sorted((lab.root / ".stip/state/alpha/steps").glob("*-build-1/prompt.md"))
        self.assertEqual([stip.CUT_SHORT in p.read_text() for p in prompts], [False, True])
        self.assertEqual(st["attempts"], 1)

    def test_what_a_waiting_run_shows_and_that_it_holds_the_other_specs_back(self):
        lab = self.limited(1000, limit_retry_s=600, ci_poll_s=1)
        lab.spec("alpha")
        lab.spec("beta")
        command = [sys.executable, str(lab.root / ".stip/stip.py"), "run"]
        lab_cfg = lab.root / ".stip/config.json"
        lab_cfg.write_text(json.dumps({**json.loads(lab_cfg.read_text()), "max_parallel": 1}))
        p = subprocess.Popen(command, cwd=lab.root, env=lab.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            beat, deadline = lab.root / ".stip/state/run.beat", time.monotonic() + 90
            while not (beat.exists() and json.loads(beat.read_text()).get("waits")):
                self.assertLess(time.monotonic(), deadline, "the run does not say that it waits")
                self.assertIsNone(p.poll())
                time.sleep(0.1)
            view = json.loads(lab.stip("status", "--json").stdout)
            self.assertRegex(view["run"]["label"], r"^run active · .* · waits for the plan's limit until \d\d:\d\d$")
            self.assertEqual([i for i in view["needs_you"] if i["id"] in {"alpha", "beta"}], [])
            text = lab.stip("status").stdout
            self.assertRegex(text, r"the builder could not start: You've hit your session limit · the run waits for the plan's limit until "
                                   r"\d\d:\d\d, then starts it again")
            self.assertEqual((lab.state("beta")["status"], lab.state("beta").get("branch")), ("approved", None))
            (self.tmp / "left-builder").write_text("0")
            (self.tmp / "hold").write_text("")  # beta is at work until alpha is approved again: the run cannot end before
            lab.stip("reject", "alpha", "not this one")  # nothing waits for the plan any more: the run goes on at once
            lab.stip("approve", "alpha")
            while lab.state("beta")["status"] != "building":
                self.assertLess(time.monotonic(), deadline, "the run does not go on with beta")
                time.sleep(0.1)
            (self.tmp / "hold").unlink()
            out = p.communicate(timeout=60)[0]
        finally:
            p.kill()
        self.assertEqual(p.returncode, 0, out)
        self.built(lab, "beta")
        self.built(lab, "alpha")  # approved again meanwhile: the same run builds it

    def test_a_red_ci_whose_fix_waits_for_the_plan_does_not_need_you(self):
        view = {"id": "alpha", "status": "pr", "proven": True, "pr_label": "#1", "passing": 1, "total": 1, "review": {},
                "ci": {"state": "fail", "failed": ["test"], "budget_left": True}, "plan_limit": True,
                "could_not_start": "the builder could not start: You've hit your session limit"}
        kinds = lambda run_waits: [i["kind"] for i in stip.monitor().needs_you([view], [], run_waits)]
        self.assertEqual((kinds(True), kinds(False)), (["review"], ["ci", "review", "error"]))

    def test_a_run_that_stopped_while_it_waited_needs_you(self):
        lab = self.limited(1000, limit_wait_hours=0)
        lab.spec("alpha")
        lab.stip("run")
        items = json.loads(lab.stip("status", "--json").stdout)["needs_you"]
        self.assertEqual([(i["kind"], i["id"], i["commands"]) for i in items], [("error", "alpha", ["run"])])

    def test_a_limit_that_ends_after_the_run_would_wait_ends_the_run(self):
        day = datetime.datetime.now() + datetime.timedelta(days=3)
        said = f"You've hit your weekly limit · resets {day:%b} {day.day}, 1am"
        lab = self.limited(1000, said=said)
        lab.spec("alpha")
        out = lab.stip("run").stdout
        self.assertIn(f"the plan's limit is reached ({said}): later than this run waits (limit_wait_hours), the next run goes on", out)
        self.assertNotIn("trying again", out)
        self.assertEqual((lab.state("alpha")["status"], lab.state("alpha")["attempts"]), ("resume", 0))

    def test_a_limit_that_ends_too_far_leaves_the_wait_for_a_nearer_one(self):
        day = datetime.datetime.now() + datetime.timedelta(days=3)
        far = f"You've hit your Sonnet limit · resets {day:%b} {day.day}, 1am"
        lab = self.limited(2, max_parallel=1)
        for name, text in (("left-reviewer", "1000"), ("said-reviewer", far), ("only-builder", "beta")):
            (self.tmp / name).write_text(text)
        lab.spec("alpha")  # built, then its reviewer meets the far limit
        lab.spec("beta")  # its builder meets the near one, twice
        out = lab.stip("run").stdout
        self.assertEqual(out.count(f"the plan's limit is reached ({far}): later than this run waits"), 1)
        self.assertEqual(out.count("the plan's limit is reached (You've hit your session limit): trying again at "), 2)
        for sid in ("alpha", "beta"):
            st = lab.state(sid)
            self.assertEqual((st["status"], st["paused"]["stage"], st["attempts"]), ("resume", "review", 1), st["history"])

    def test_what_was_not_waited_of_a_limit_is_left_for_the_next_one(self):
        lab = self.limited(1000, limit_retry_s=600, limit_wait_hours=600 / 3600, ci_poll_s=1, max_parallel=1)
        lab.spec("alpha")
        lab.spec("beta")
        p = subprocess.Popen([sys.executable, str(lab.root / ".stip/stip.py"), "run"], cwd=lab.root, env=lab.env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        beat, deadline = lab.root / ".stip/state/run.beat", time.monotonic() + 90
        waits = lambda: json.loads(beat.read_text())["waits"] if beat.exists() else ""
        try:
            for sid in ("alpha", "beta"):  # the whole wait is for alpha, which is sent back at once
                while not (lab.state(sid)["status"] == "resume" and waits()):
                    self.assertLess(time.monotonic(), deadline, f"the run does not wait for {sid}")
                    self.assertIsNone(p.poll(), f"the run ended and left {sid}")
                    time.sleep(0.1)
                if sid == "alpha":
                    lab.stip("reject", "alpha", "not this one")
        finally:
            p.kill()
            p.communicate()

    def test_an_agent_that_is_signed_out_is_not_waited_for(self):
        lab = self.limited(1, said="Failed to authenticate: sign in")
        lab.spec("alpha")
        out = lab.stip("run").stdout
        self.assertEqual((lab.state("alpha")["status"], lab.state("alpha")["attempts"]), ("resume", 0))
        self.assertNotIn("trying again", out)

    def test_the_wait_has_an_end_and_can_be_turned_off(self):
        for cfg in ({"limit_wait_hours": 0}, {"limit_wait_hours": 0.0002}):  # not at all, then under a second
            with self.subTest(cfg), tempfile.TemporaryDirectory() as tmp:
                self.tmp = Path(tmp)
                self.setUp_gate()
                lab = self.limited(1000, **cfg)
                lab.spec("alpha")
                started = time.monotonic()
                lab.stip("run")
                self.assertLess(time.monotonic() - started, 20)
                self.assertEqual((lab.state("alpha")["status"], lab.state("alpha")["attempts"]), ("resume", 0))
                self.assertIn("the next run starts it again", lab.stip("status").stdout)

    def setUp_gate(self) -> None:
        gate = self.tmp / "limited.py"
        gate.write_text(LIMITED)
        self.agents = {r: [sys.executable, str(gate), r] for r in ("builder", "reviewer")}

    def test_a_limit_in_the_result_of_an_agent(self):
        def said(**result) -> str:
            return stip.could_not_start(json.dumps({"type": "result", "result": "You've hit your session limit", **result}))

        used = {"total_cost_usd": 2.5, "usage": {"output_tokens": 900}}
        self.assertEqual(said(is_error=True, **used), "You've hit your session limit")
        self.assertEqual(said(is_error=False, **used), "You've hit your session limit")  # older ones do not call it an error
        self.assertEqual(said(is_error=True, result="You've hit your session limit\nmore words", **used), "You've hit your session limit")
        for limit in ("You've hit your weekly limit · resets Dec 26, 1am (Europe/Brussels)", "Claude AI usage limit reached|1735052400",
                      "5-hour limit reached ∙ resets 3pm", "You're out of extra usage.", "Opus weekly limit reached ∙ resets 9am",
                      "Claude usage limit reached. Your limit will reset at 7pm (America/New_York)."):
            self.assertEqual(said(is_error=False, result=limit, **used), limit)
        for report in ("You've hit your usage limit is what the page says now.\n\n{\"status\": \"done\"}",
                       '{"status": "done", "decisions": [{"decision": "the page says: usage limit reached", "why": "AC-1"}]}',
                       "Usage limit reached. The page says so now.", "The banner says: you've hit your session limit",
                       "Handles usage limit reached · tests pass, banner shown"):
            self.assertEqual(said(is_error=False, result=report, **used), "", report)  # an agent that writes about a limit

    def test_the_words_of_a_limit(self):
        for said in ("You've hit your session limit · resets 3:45pm", "Claude AI usage limit reached|1735052400",
                     "5-hour limit reached ∙ resets 3pm", "You've hit your weekly limit · resets Dec 28 at 9am (Europe/Brussels)",
                     "You've reached your usage limit", "Usage limit exceeded. Try again later.", "You're out of extra usage"):
            self.assertTrue(stip.plan_limit(said), said)
        for said in ("", "Failed to authenticate: sign in", "Limit your answer to one line", "Prompt is too long",
                     "The model's context limit was reached", "You've hit your context limit",
                     "You've hit your monthly spend limit · raise it at https://claude.ai/settings/usage", "Credit balance is too low",
                     "You've hit your org's monthly usage limit", "You're out of usage credits",
                     "You've reached your Opus limit for this week. Switch models to go on",
                     "Failed to authenticate: this login reached its time limit and cannot be renewed.",
                     "API Error: Server is temporarily limiting requests (not your usage limit)"):
            self.assertFalse(stip.plan_limit(said), said)

    def test_the_run_wakes_up_when_the_limit_says_it_resets(self):
        def at(hour: int, minute: int, zone: str | None = None, day: tuple = (2026, 12, 24)) -> float:  # a Thursday
            return datetime.datetime(*day, hour, minute, 30, tzinfo=zoneinfo.ZoneInfo(zone) if zone else None).timestamp()

        hours, brussels = 3600, "Europe/Brussels"
        for said, clock, seconds in (
                ("You've hit your session limit · resets 3:45pm", at(13, 45), 2 * hours),
                ("You've hit your session limit · resets 3am (Europe/Brussels)", at(23, 0, brussels), 4 * hours),
                ("You've hit your session limit · resets 3am (Europe/Brussels)", at(22, 0, "UTC"), 4 * hours),
                ("You've hit your session limit · resets 4am (UTC)", at(22, 30, "America/New_York"), 0.5 * hours),
                ("You've hit your usage limit. Upgrade to Pro or try again at 12:10 AM.", at(23, 50), 20 * 60),
                ("Claude usage limit reached. Your limit will reset at 7pm (America/New_York).", at(18, 0, "America/New_York"), hours),
                ("You've hit your session limit · resets 12pm", at(11, 59), 60),
                ("You've hit your weekly limit · resets Dec 26, 1am (Europe/Brussels)", at(23, 0, brussels), 26 * hours),
                ("You've hit your weekly limit · resets Dec 28 at 9am (Europe/Brussels)", at(9, 0, brussels), 96 * hours),
                ("You've hit your weekly limit · resets Mon 12:00am", at(12, 0), 84 * hours),
                ("You've hit your weekly limit · resets Thu 1am", at(2, 0), 167 * hours),
                ("You've hit your weekly limit · resets Jan 2, 1am", at(1, 0, day=(2026, 12, 30)), 72 * hours)):
            self.assertEqual(stip.limit_wait(said, clock), seconds - 30 + 60, said)
        for said, clock in (
                ("You've hit your session limit · resets 3am", at(3, 5)),  # it just passed
                ("You've hit your weekly limit · resets Dec 24, 1am", at(1, 5)),
                ("You've hit your weekly limit · resets Thu 1am", at(1, 5)),
                ("You've hit your weekly limit · resets Wed 11:50pm", at(0, 5)),
                ("You've hit your weekly limit · resets Dec 31, 11pm", at(1, 0, day=(2027, 1, 1))),
                ("You've hit your session limit · resets 3am (Nowhere/Land)", at(23, 0)),  # no such zone on this machine
                ("You've hit your weekly limit · resets Feb 30, 1am", at(13, 45)), ("limit reached · resets Dec 1am", at(13, 45)),
                ("You've hit your weekly limit · resets tomorrow 3am", at(13, 45)), ("resets 13:99pm", at(13, 45)),
                ("Claude AI usage limit reached|1735052400", at(13, 45))):
            self.assertIsNone(stip.limit_wait(said, clock), said)


class CockpitCommandTest(FrictionTest):
    """`stip.py cockpit` (and `tui`, its first name) opens the cockpit where it is installed."""

    def setUp(self) -> None:
        super().setUp()
        self.repo = self.lab()
        self.bin = self.tmp / "bin"
        self.bin.mkdir()

    def install(self) -> None:
        tool = self.bin / "stip-cockpit"
        tool.write_text('#!/bin/sh\necho "COCKPIT $@"\n')
        tool.chmod(0o755)

    def in_a_terminal(self, *args: str) -> str:
        env = {**self.repo.env, "PATH": f"{self.bin}{os.pathsep}/usr/bin{os.pathsep}/bin", "TERM": "xterm"}
        ours, theirs = pty.openpty()
        p = subprocess.Popen([sys.executable, str(self.repo.root / ".stip/stip.py"), *args], cwd=self.repo.root, env=env,
                             stdin=theirs, stdout=theirs, stderr=theirs, start_new_session=True)
        os.close(theirs)
        out, asked = b"", time.monotonic() + 1.5
        while True:  # read while it runs: macOS drops what is left in a terminal nobody holds any more
            if select.select([ours], [], [], 0.05)[0]:
                try:
                    part = os.read(ours, 65536)
                except OSError:  # Linux ends a closed terminal with an error
                    break
                if not part:
                    break
                out += part
            elif p.poll() is not None:
                break
            if time.monotonic() > asked and p.poll() is None:  # the monitor is drawn: leave it
                os.write(ours, b"q")
                asked += 1.5
        p.wait(timeout=20)
        os.close(ours)
        return out.decode("utf-8", "replace")

    def test_it_opens_the_cockpit_on_this_project_with_this_engine(self):
        self.install()
        root = self.repo.root.resolve()
        for name in ("cockpit", "tui"):
            self.assertIn(f"COCKPIT --root {root} --engine {root}/.stip/stip.py --python {sys.executable}",
                          "".join(self.in_a_terminal(name).splitlines()), name)

    def test_one_that_does_not_start_leaves_the_simple_monitor(self):
        (self.bin / "stip-cockpit").write_bytes(b"\x00 not a program of this machine")
        (self.bin / "stip-cockpit").chmod(0o755)
        out = self.in_a_terminal("cockpit")
        self.assertIn("stip-cockpit did not start: ", out)
        self.assertIn("This was the simple monitor", out)

    def test_without_it_the_simple_monitor_opens_and_says_how_to_get_the_cockpit(self):
        out = self.in_a_terminal("cockpit")
        self.assertNotIn("COCKPIT", out)
        self.assertIn("go install github.com/BRYANN2K/stip/packages/cockpit/cmd/stip-cockpit@latest", out)

    def test_the_simple_monitor_stays_one_flag_away_and_a_snapshot_stays_text(self):
        self.install()
        self.assertNotIn("COCKPIT", self.in_a_terminal("tui", "--simple"))
        env = {**self.repo.env, "PATH": f"{self.bin}{os.pathsep}{self.repo.env['PATH']}"}
        for args in (("tui", "--once"), ("cockpit", "--once"), ("tui",)):  # no terminal here: nothing to open
            self.assertNotIn("COCKPIT", self.repo.stip(*args, env=env).stdout, args)


if __name__ == "__main__":
    unittest.main()
