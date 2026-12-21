"""Acceptance tests for promote-qa: `stip.py promote <target> --qa` runs the promotion QA through a fake burner."""
import json
import os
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
sys.path.insert(0, str(ROOT / "tests"))
from test_stip3_engine import Lab  # noqa: E402

# A fake `burner run`: logs its argv and the HEAD of --target-app, writes a report and prints the events.
# FAKE_QA_FAIL="qa/a11y,..." makes those recipes report one failure on every run.
# FAKE_QA_NO_REPORT=1 ends with a done event without a report.
FAKE_BURNER = r"""#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path
args = sys.argv[1:]
# like the public burner CLI: --events is not one of its flags, and a machine run needs --yes and --json
if "--events" in args or "--json" not in args or "--yes" not in args:
    print("flag provided but not defined: -events" if "--events" in args else "usage: burner run <recipe> [flags]", file=sys.stderr)
    sys.exit(2)
log = Path(os.environ["FAKE_BURNER_LOG"])
calls = len(log.read_text().splitlines()) if log.exists() else 0
app = args[args.index("--target-app") + 1]
head = subprocess.run(["git", "-C", app, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
with log.open("a") as f:
    f.write(json.dumps({"argv": args, "head": head}) + "\n")
def event(kind, **fields):
    print(json.dumps({"schema_version": "1", "type": kind, "seq": 0, "ts": "2026-12-20T10:00:00Z", **fields}), flush=True)
if os.environ.get("FAKE_QA_NO_REPORT"):
    print("sbx: not logged in", file=sys.stderr)
    event("done", run_id="r0", exit_code=3, report=None)
    sys.exit(3)
failed = 1 if args[1] in os.environ.get("FAKE_QA_FAIL", "").split(",") else 0
run_dir = Path(args[args.index("--runs-dir") + 1]) / f"run-{calls + 1}"
run_dir.mkdir(parents=True, exist_ok=True)
(run_dir / "report.json").write_text(json.dumps({"schema_version": "1", "metrics": {},
    "counts": {"findings": failed, "hypotheses": 0, "by_severity": {}}, "findings": []}))
(run_dir / "report.md").write_text("# Lab report\n")
event("done", run_id=f"r{calls + 1}", exit_code=0, report=str(run_dir / "report.md"))
"""

QA_PROMOTE = {"recipes": ["qa/a11y", "ux/persona-walkthrough"], "command": "python3 -m http.server 8000",
              "port": 8000, "health": "/"}


def path_without_burner() -> str:
    keep = [d for d in os.environ.get("PATH", "").split(os.pathsep) if d and not (Path(d) / "burner").exists()]
    return os.pathsep.join(keep)


class PromoteQaTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        lab = self.lab = Lab(self.tmp)
        lab.env["PATH"] = path_without_burner()
        lab.git("branch", "staging", "main")
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        lab.stip("accept", "alpha", "--reason", "a test spec")
        (lab.root / "PRODUCT.md").write_text("# Product: lab\n\n## Users\n\n### Persona: Léa\n\n- Goal: answer.\n\n## MVP\n\n### Answer\n\n- Steps: ask.\n")
        lab.git("add", "PRODUCT.md")
        lab.git("commit", "-q", "-m", "docs: product")
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "burner").write_text(FAKE_BURNER)
        (bin_dir / "burner").chmod(0o755)
        self.log = self.tmp / "burner.jsonl"
        self.env = {**lab.env, "PATH": f"{bin_dir}{os.pathsep}{lab.env['PATH']}", "FAKE_BURNER_LOG": str(self.log)}

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def configure(self, qa_promote) -> None:
        p = self.lab.root / ".stip/config.json"
        cfg = json.loads(p.read_text())
        if qa_promote is None:
            cfg.pop("qa_promote", None)
        else:
            cfg["qa_promote"] = qa_promote
        p.write_text(json.dumps(cfg, indent=2))
        self.lab.git("add", ".stip/config.json")
        self.lab.git("commit", "-q", "--allow-empty", "-m", "chore: qa_promote")

    def promote(self, *args: str, env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:
        return self.lab.stip("promote", "staging", *args, env=env or self.env, check=check)

    def calls(self) -> list[dict]:
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def qa_section(self, out: str) -> str:
        self.assertIn("## QA at promotion", out)
        return out.split("## QA at promotion", 1)[1].split("## Before you merge", 1)[0]

    def test_ac1_each_recipe_runs_on_the_frozen_source_commit(self):
        self.configure(QA_PROMOTE)
        dev = self.lab.git("rev-parse", "dev")
        self.promote("--qa", "--dry-run")
        calls = self.calls()
        self.assertEqual([c["argv"][:2] for c in calls], [["run", "qa/a11y"], ["run", "ux/persona-walkthrough"]])
        for c in calls:
            argv = c["argv"]
            self.assertEqual(c["head"], dev)
            self.assertNotEqual(Path(argv[argv.index("--target-app") + 1]).resolve(), self.lab.root.resolve())
            self.assertEqual(argv[argv.index("--app-cmd") + 1], QA_PROMOTE["command"])
            self.assertEqual(argv[argv.index("--app-port") + 1], "8000")
            self.assertIn("--json", argv)
            self.assertIn("--yes", argv)
            self.assertNotIn("--events", argv)
            prompts = [Path(argv[i + 1]).name for i, x in enumerate(argv) if x == "--prompt-file"]
            self.assertEqual(prompts, ["PRODUCT.md"], "DESIGN.md does not exist at that commit")

    def test_ac2_the_body_reports_each_recipe_and_its_effect(self):
        self.configure(QA_PROMOTE)
        out = self.promote("--qa", "--dry-run").stdout
        section = self.qa_section(out)
        self.assertIn(self.lab.git("rev-parse", "--short", "dev")[:7], section)
        self.assertIn("| Recipe | Result | Counts | Effect |", section)
        rows = {line.split("|")[1].strip(): line for line in section.splitlines() if line.startswith("| ") and "/" in line.split("|")[1]}
        self.assertIn("can block", rows["qa/a11y"])
        self.assertIn("passed", rows["qa/a11y"])
        self.assertIn("informs", rows["ux/persona-walkthrough"])
        self.assertIn("No QA recipe that can block has failed", out)
        self.assertLess(out.index("## QA at promotion"), out.index("## Before you merge"))

    def test_ac3_a_reproduced_failure_and_a_missing_burner(self):
        self.configure(QA_PROMOTE)
        out = self.promote("--qa", "--dry-run", env={**self.env, "FAKE_QA_FAIL": "qa/a11y"}).stdout
        row = next(line for line in self.qa_section(out).splitlines() if line.startswith("| qa/a11y"))
        self.assertIn("failed", row)
        self.assertEqual([c["argv"][1] for c in self.calls()].count("qa/a11y"), 2, "a failure is run a second time")
        without = {**self.env, "PATH": path_without_burner()}
        out = self.promote("--qa", "--dry-run", env=without).stdout
        section = self.qa_section(out)
        self.assertEqual(section.count("unavailable"), 2, section)
        self.assertIn("promote: dev → staging", out)

    def test_ac4_qa_without_a_usable_config_is_refused(self):
        for cfg in (None, {**QA_PROMOTE, "recipes": []}, {k: v for k, v in QA_PROMOTE.items() if k != "port"}):
            self.configure(cfg)
            p = self.promote("--qa", "--dry-run", check=False)
            self.assertEqual(p.returncode, 1, f"{cfg}: {p.stdout}{p.stderr}")
            self.assertIn("qa_promote", p.stdout + p.stderr)
        self.assertEqual(self.calls(), [])

    def test_ac5_without_qa_nothing_changes(self):
        self.configure(QA_PROMOTE)
        out = self.promote("--dry-run").stdout
        self.assertNotIn("QA at promotion", out)
        self.assertEqual(self.calls(), [])
        data = json.loads(self.promote("--dry-run", "--json").stdout)
        self.assertEqual(data["qa"], [])
        self.assertIsNone(data["qa_commit"])

    def test_ac6_the_frozen_worktree_is_removed(self):
        self.configure(QA_PROMOTE)
        for env in (self.env, {**self.env, "FAKE_QA_NO_REPORT": "1"}):
            self.promote("--qa", "--dry-run", env=env)
            frozen = {Path(c["argv"][c["argv"].index("--target-app") + 1]) for c in self.calls()}
            for path in frozen:
                self.assertFalse(path.exists(), f"{path} is still there")
            listed = self.lab.git("worktree", "list")
            self.assertNotIn("promote-staging", listed)

    def test_ac7_json_carries_the_qa(self):
        self.configure(QA_PROMOTE)
        data = json.loads(self.promote("--qa", "--dry-run", "--json").stdout)
        self.assertEqual(data["qa_commit"], self.lab.git("rev-parse", "dev"))
        self.assertEqual([(x["recipe"], x["state"], x["effect"]) for x in data["qa"]],
                         [("qa/a11y", "passed", "can block"), ("ux/persona-walkthrough", "passed", "informs")])

    def test_ac8_docs_and_templates(self):
        docs = (ROOT / "docs" / "stip3.md").read_text()
        for needle in ("qa_promote", "promote staging --qa", "informs", "can block"):
            self.assertIn(needle, docs)
        not_built = next((line for line in docs.splitlines() if line.startswith("**Not yet built:**")), "")
        self.assertNotIn("QA at promotion", not_built)
        template = (ROOT / "skills" / "stip-define" / "assets" / "PRODUCT.md").read_text()
        users = template.split("## Users", 1)[1].split("\n## ", 1)[0]
        self.assertIn("### Persona:", users)
        for field in ("Goal", "Digital ease", "Device", "Accessibility", "Patience", "Language"):
            self.assertIn(field, users)
        self.assertIn("Persona", (ROOT / "skills" / "stip-define" / "SKILL.md").read_text())


if __name__ == "__main__":
    unittest.main()
