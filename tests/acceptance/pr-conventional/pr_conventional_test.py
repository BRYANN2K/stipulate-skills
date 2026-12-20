"""Acceptance tests for pr-conventional: Conventional Commits titles, a public PR body, private notes, a conventional merge subject."""
import json
import os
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
sys.path.insert(0, str(ROOT / "tests"))
from test_stip3_engine import Lab  # noqa: E402

FAKE_GH = r'''#!/usr/bin/env python3
"""A gh that logs its calls, numbers the PRs it creates from 1, and keeps each body it was given."""
import json, os, sys
from pathlib import Path
d, a = Path(os.environ["PRC_GH_DIR"]), sys.argv[1:]
body = None
if "--body-file" in a:
    src = a[a.index("--body-file") + 1]
    body = sys.stdin.read() if src == "-" else Path(src).read_text()
elif "--body" in a:
    body = a[a.index("--body") + 1]
with open(d / "gh.jsonl", "a") as f:
    f.write(json.dumps({"argv": a, "body": body}) + "\n")
if a[:2] == ["repo", "view"]:
    print(json.dumps({"name": "lab", "mergeCommitAllowed": True, "squashMergeAllowed": True,
                      "rebaseMergeAllowed": True}))
elif a[:2] == ["pr", "create"]:
    counter = d / "count"
    n = int(counter.read_text()) + 1 if counter.exists() else 1
    counter.write_text(str(n))
    print(f"https://github.com/o/lab/pull/{n}")
elif a[:2] == ["pr", "view"]:
    print(json.dumps({"isDraft": True}))
elif a[:2] == ["pr", "list"]:
    print("[]")
elif a[:2] == ["pr", "checks"]:
    sys.exit("no checks reported on this branch")
'''

CONTRACT = """# {sid}: return 42 from answer

## Why
Callers need the answer to everything, computed in one place.

## Scope
- answer() returns 42.
- The docs say how to call it.

## Out of scope
- Other answers.

## Acceptance criteria (EARS)
- AC-1: When a caller asks for the answer, the system shall return 42.

## Builders' latitude
- Decide alone: internal structure.

## Risks and rollback
- A caller that expects 43 breaks: none is known.
- Rollback: revert the merge.
"""

SCENARIOS = ["answer() returns 42", "Failure case: a wrong import is explained"]
ENGINE_NOTES = ("## Evidence", "## Decisions made without you", "## Fresh review", "## Cost", "## Contract")


class PrConventionalTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def lab(self, github: bool = True, **cfg) -> Lab:
        lab = Lab(self.tmp, ci_poll_s=0.1, ci_wait_s=0.3, **cfg)
        if github:
            self.gh_dir = self.tmp / "gh"
            (self.gh_dir / "bin").mkdir(parents=True)
            gh = self.gh_dir / "bin" / "gh"
            gh.write_text(FAKE_GH)
            gh.chmod(0o755)
            origin = self.tmp / "origin.git"
            subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
            lab.git("remote", "add", "origin", str(origin))
            lab.git("push", "-q", "origin", "main", "dev")
            lab.env.update(PATH=f"{self.gh_dir / 'bin'}{os.pathsep}{lab.env['PATH']}", PRC_GH_DIR=str(self.gh_dir))
        return lab

    def draft(self, lab: Lab, sid: str, approve: bool = True, try_kit: bool = False, depends_on=(), **fields) -> None:
        """A spec with a full contract; fields set or (with None) remove spec.json keys."""
        lab.spec(sid, depends_on=depends_on, approve=False)
        d = lab.root / ".stip/drafts" / sid
        (d / "contract.md").write_text(CONTRACT.format(sid=sid))
        p = d / "spec.json"
        data = json.loads(p.read_text())
        for k, v in fields.items():
            if v is None:
                data.pop(k, None)
            else:
                data[k] = v
        if try_kit:
            data["try"] = {"command": "python3 -c 'import answer'", "scenarios": list(SCENARIOS)}
        p.write_text(json.dumps(data, indent=2))
        if approve:
            lab.stip("approve", sid)
            time.sleep(1.1)  # approval order is by timestamp

    def gh(self, *prefix: str) -> list[dict]:
        log = self.gh_dir / "gh.jsonl"
        calls = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        return [c for c in calls if c["argv"][:len(prefix)] == list(prefix)]

    def created(self, sid: str) -> dict:
        found = [c for c in self.gh("pr", "create") if self.arg(c, "--head") == f"bot/{sid}"]
        self.assertEqual(len(found), 1, f"{sid}: expected one gh pr create")
        return found[0]

    @staticmethod
    def arg(call: dict, flag: str) -> str:
        return call["argv"][call["argv"].index(flag) + 1]

    @staticmethod
    def section(body: str, heading: str) -> str:
        return body.split(heading + "\n", 1)[1].split("\n## ", 1)[0]

    def test_ac1_the_title_follows_conventional_commits(self):
        lab = self.lab()
        self.draft(lab, "alpha", type="fix", scope="api", title="return 42 from answer")
        self.draft(lab, "beta", type=None, scope=None)
        self.draft(lab, "gamma", type="fix", scope="api", title="return 42 from answer",
                   breaking="answer() now returns an int")
        lab.plan(alpha=["right"], beta=["right"], gamma=["right"])
        lab.stip("run")
        self.assertEqual(self.arg(self.created("alpha"), "--title"), "fix(api): return 42 from answer")
        self.assertEqual(self.arg(self.created("beta"), "--title"), "feat(beta): answer beta")
        self.assertEqual(self.arg(self.created("gamma"), "--title"), "fix(api)!: return 42 from answer")
        self.assertIn("## Breaking change", self.created("gamma")["body"])
        self.assertIn("answer() now returns an int", self.created("gamma")["body"])

    def test_ac2_the_body_is_the_public_description(self):
        lab = self.lab()
        self.draft(lab, "alpha", try_kit=True, type="fix", scope="api", title="return 42 from answer", risk="medium")
        self.draft(lab, "beta", depends_on=["alpha"])
        lab.plan(alpha=["right"], beta=["right"], **{"review:alpha": "ok-low"})
        lab.stip("run")
        body = self.created("alpha")["body"]
        order = ["## Why", "## What changes", "## How to test", "## Risk", "Spec: .stip/specs/alpha/contract.md"]
        at = [body.find(h) for h in order]
        self.assertTrue(all(i >= 0 for i in at), f"missing {[h for h, i in zip(order, at) if i < 0]}:\n{body}")
        self.assertEqual(at, sorted(at), f"sections out of order:\n{body}")
        self.assertNotIn("## Breaking change", body)
        self.assertIn("Callers need the answer to everything", self.section(body, "## Why"))
        changes = self.section(body, "## What changes")
        self.assertIn("answer() returns 42.", changes)
        self.assertIn("The docs say how to call it.", changes)
        test = self.section(body, "## How to test")
        self.assertIn("python3 -c 'import answer'", test)
        self.assertIn("1. answer() returns 42", test)
        self.assertIn("2. Failure case: a wrong import is explained", test)
        self.assertIn("alpha_test.py", test, "the acceptance command is missing")
        risk = self.section(body, "## Risk")
        self.assertIn("medium", risk)
        self.assertIn("Rollback: revert the merge.", risk)
        for heading in ENGINE_NOTES:
            self.assertNotIn(heading, body)
        self.assertNotIn("magic number", body, "the review's findings are the engine's notes")
        self.assertIn("Stacked on #1", self.created("beta")["body"])
        self.assertNotIn("Stacked on", body)

    def test_ac3_a_spec_that_is_not_proven_says_so_first(self):
        lab = self.lab()
        self.draft(lab, "alpha", type="fix", scope="api", title="return 42 from answer", max_attempts=2)
        lab.plan(alpha=["wrong"])
        lab.stip("run")
        self.assertFalse(lab.state("alpha")["proven"])
        call = self.created("alpha")
        first = next(x for x in call["body"].splitlines() if x.strip())
        self.assertTrue(first.startswith("> **NOT PROVEN**:"), first)
        self.assertEqual(self.arg(call, "--title"), "fix(api): return 42 from answer")

    def test_ac4_the_notes_stay_private_in_the_state(self):
        lab = self.lab(github=False)
        self.draft(lab, "alpha", type="fix", scope="api", title="return 42 from answer")
        lab.plan(alpha=["right"], **{"review:alpha": "ok-low"})
        lab.stip("run")
        notes_path = lab.root / ".stip/state/alpha/notes.md"
        self.assertTrue(notes_path.is_file(), "no notes.md")
        notes = notes_path.read_text()
        for word in ("answer() returns 42", "the contract asks for it", "magic number", "$0.0"):
            self.assertIn(word, notes)
        public = (lab.root / lab.state("alpha")["pr"]).read_text()
        self.assertNotIn("the contract asks for it", public)
        model = json.loads(lab.stip("status", "--json").stdout)
        spec = next(s for s in model["specs"] if s["id"] == "alpha")
        self.assertTrue(str(spec.get("notes_path", "")).endswith(".stip/state/alpha/notes.md"), spec.get("notes_path"))
        ev = spec.get("evidence")
        self.assertIsInstance(ev, dict, "no evidence in status --json")
        lab.git("merge-base", "--is-ancestor", ev["head"], "bot/alpha")
        self.assertEqual(ev["acceptance"]["code"], 0)
        self.assertIn("alpha_test.py", ev["acceptance"]["cmd"])
        self.assertIsNone(ev["check"])
        self.assertEqual(ev["docs"], [{"path": "docs/alpha.md", "ok": True}])

    def test_ac5_the_merge_subject_is_conventional(self):
        lab = self.lab(merge_method="merge")
        self.draft(lab, "alpha", type="fix", scope="api", title="return 42 from answer")
        lab.plan(alpha=["right"])
        lab.stip("run")
        lab.stip("accept", "alpha")
        merge = self.gh("pr", "merge")
        self.assertEqual(len(merge), 1)
        self.assertIn("--subject", merge[0]["argv"], merge[0]["argv"])
        self.assertEqual(self.arg(merge[0], "--subject"), "fix(api): return 42 from answer (#1)")
        self.assertIn("Callers need the answer to everything", self.arg(merge[0], "--body"))

    def test_ac5_rebase_passes_no_subject(self):
        lab = self.lab(merge_method="rebase")
        self.draft(lab, "alpha", type="fix", scope="api", title="return 42 from answer")
        lab.plan(alpha=["right"])
        lab.stip("run")
        lab.stip("accept", "alpha")
        merge = self.gh("pr", "merge")
        self.assertEqual(len(merge), 1)
        self.assertNotIn("--subject", merge[0]["argv"])
        self.assertNotIn("--body", merge[0]["argv"])

    def test_ac5_a_local_merge_takes_the_pr_title(self):
        lab = self.lab(github=False)
        self.draft(lab, "alpha", type="fix", scope="api", title="return 42 from answer")
        lab.plan(alpha=["right"])
        lab.stip("run")
        lab.stip("accept", "alpha")
        self.assertEqual(lab.git("log", "-1", "--format=%s", "dev"), "fix(api): return 42 from answer")

    def test_ac6_new_writes_the_fields_and_approve_checks_them(self):
        lab = self.lab(github=False)
        lab.stip("new", "zeta", "--title", "a new one")
        data = json.loads((lab.root / ".stip/drafts/zeta/spec.json").read_text())
        self.assertEqual((data.get("type"), data.get("scope"), data.get("breaking")), ("feat", "", ""))
        bad = {"alpha": ({"type": "feature"}, "type"), "beta": ({"scope": "API"}, "scope"),
               "gamma": ({"title": "return the answer to everything, computed in one place, for every caller"}, "72")}
        for sid, (fields, word) in bad.items():
            self.draft(lab, sid, approve=False, **fields)
            p = lab.stip("approve", sid, check=False)
            out = p.stdout + p.stderr
            self.assertEqual(p.returncode, 1, f"{sid} was approved:\n{out}")
            self.assertIn(word, out)
            self.assertFalse((lab.root / ".stip/state" / f"{sid}.json").exists(), f"{sid} has a state")
        self.draft(lab, "delta", type="fix", scope="api-v2", title="return 42 from answer")
        self.assertEqual(lab.state("delta")["status"], "approved")

    def test_ac7_the_template_the_docs_and_the_skill(self):
        template = ROOT / ".github" / "pull_request_template.md"
        self.assertTrue(template.is_file(), "no .github/pull_request_template.md")
        text = template.read_text()
        for word in ("Why", "What changes", "How to test", "Risk"):
            self.assertIn(word, text)
        doc = (ROOT / "docs" / "stip3.md").read_text()
        self.assertIn("\n## The PR\n", doc)
        section = doc.split("\n## The PR\n", 1)[1].split("\n## ", 1)[0]
        for word in ("`type`", "`scope`", "`breaking`", "notes.md", "subject"):
            self.assertIn(word, section)
        skill = (ROOT / "skills" / "stip-define" / "SKILL.md").read_text()
        for word in ("`type`", "`scope`", "imperative"):
            self.assertIn(word, skill)


if __name__ == "__main__":
    unittest.main()
