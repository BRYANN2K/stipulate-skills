"""Acceptance tests for builder-sandbox: builder steps run through `burner run dev/agent-dev`, with a fake burner."""
import json
import os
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

# A fake `burner run dev/agent-dev`: logs its argv, then writes a run dir with
# workspace/evidence/artifacts/changes.patch
# (the right answer for the spec named by --runs-dir .stip/state/<id>/sandbox), reply.json and the report,
# and prints the events. FAKE_SANDBOX_BAD=all gives a patch that never applies; =first only on the first call.
FAKE_BURNER = r"""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
# `burner exec APP --cmd CMD --json`, which runs the checks of a sandboxed spec: like the real one, CMD runs in a
# copy of APP and the result is one JSON object. These calls are not logged: the tests count the `run` calls.
if args[:1] == ["exec"]:
    import shutil, subprocess, tempfile
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "workspace"
        shutil.copytree(args[1], ws, ignore=shutil.ignore_patterns(".git"))
        p = subprocess.run(["sh", "-c", args[args.index("--cmd") + 1]], cwd=ws, capture_output=True, text=True, timeout=300)
    print(json.dumps({"schema_version": "1", "exit_code": p.returncode, "timed_out": False,
                      "output_tail": (p.stdout + p.stderr)[-4000:]}))
    sys.exit(0)
# like the public burner CLI: --events is not one of its flags, and a machine run needs --yes and --json
if "--events" in args or "--json" not in args or "--yes" not in args:
    print("flag provided but not defined: -events" if "--events" in args else "usage: burner run <recipe> [flags]", file=sys.stderr)
    sys.exit(2)
log = Path(os.environ["FAKE_BURNER_LOG"])
calls = len(log.read_text().splitlines()) if log.exists() else 0
with log.open("a") as f:
    f.write(json.dumps(args) + "\n")
runs = Path(args[args.index("--runs-dir") + 1])
sid = runs.parent.name
mod = sid.replace("-", "_")
run_dir = runs / f"run-{calls + 1}"
art = run_dir / "workspace" / "evidence" / "artifacts"  # where a real burner run leaves them
art.mkdir(parents=True, exist_ok=True)
bad = os.environ.get("FAKE_SANDBOX_BAD", "")
if bad == "all" or (bad == "first" and calls == 0):
    patch = "diff --git a/nope.py b/nope.py\n--- a/nope.py\n+++ b/nope.py\n@@ -1 +1 @@\n-x = 1\n+x = 2\n"
else:
    patch = (f"diff --git a/src/{mod}.py b/src/{mod}.py\nnew file mode 100644\n--- /dev/null\n+++ b/src/{mod}.py\n"
             "@@ -0,0 +1,2 @@\n+def answer():\n+    return 42\n"
             f"diff --git a/docs/{mod}.md b/docs/{mod}.md\nnew file mode 100644\n--- /dev/null\n+++ b/docs/{mod}.md\n"
             f"@@ -0,0 +1 @@\n+# {sid}\n")
(art / "changes.patch").write_text(patch)
(art / "summary.md").write_text("Wrote answer().\n")
(art / "reply.json").write_text(json.dumps({"status": "done", "decisions": [
    {"decision": "answer() returns 42", "why": "the contract asks for it"}]}))
(run_dir / "report.json").write_text(json.dumps({"schema_version": "1", "metrics": {"cost_usd": 0.5},
    "counts": {"findings": 0, "hypotheses": 0, "by_severity": {}}, "findings": [],
    "artifacts": [{"path": f"artifacts/{n}"} for n in ("changes.patch", "summary.md", "reply.json")]}))
(run_dir / "report.md").write_text("# Lab report: dev/agent-dev\n")
print(json.dumps({"schema_version": "1", "type": "step", "seq": 0, "ts": "2026-12-20T10:00:00Z", "name": "agent"}), flush=True)
print(json.dumps({"schema_version": "1", "type": "done", "seq": 1, "ts": "2026-12-20T10:00:01Z", "run_id": "r",
                  "exit_code": 0, "report": str(run_dir / "report.md")}), flush=True)
"""


def path_without_burner() -> str:
    keep = [d for d in os.environ.get("PATH", "").split(os.pathsep) if d and not (Path(d) / "burner").exists()]
    return os.pathsep.join(keep)


class BuilderSandboxTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "burner").write_text(FAKE_BURNER)
        (bin_dir / "burner").chmod(0o755)
        self.bin_dir = bin_dir
        self.log = self.tmp / "burner.jsonl"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def lab(self, sandbox: bool = True, burner: bool = True) -> Lab:
        lab = Lab(self.tmp, **({"builder_sandbox": "dev/agent-dev"} if sandbox else {}))
        path = path_without_burner()
        lab.env["PATH"] = f"{self.bin_dir}{os.pathsep}{path}" if burner else path
        lab.env["FAKE_BURNER_LOG"] = str(self.log)
        return lab

    def calls(self) -> list[list[str]]:
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def test_ac1_ac2_a_build_runs_in_the_sandbox_and_its_patch_is_applied(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["status"], "pr", st.get("history"))
        self.assertTrue(st["proven"])
        calls = self.calls()
        self.assertTrue(calls, "burner was not called")
        argv = calls[0]
        self.assertEqual(argv[:2], ["run", "dev/agent-dev"])
        self.assertEqual(Path(argv[argv.index("--target") + 1]).resolve(), Path(st["worktree"]).resolve())
        prompt = Path(argv[argv.index("--prompt-file") + 1])
        self.assertEqual(prompt.name, "prompt.md")
        self.assertIn("alpha", prompt.read_text())
        self.assertIn("--json", argv)
        self.assertIn("--yes", argv)
        self.assertNotIn("--events", argv)
        self.assertIn("--runs-dir", argv)
        self.assertEqual([c for c in lab.calls() if c.get("role") == "builder"], [], "agents.builder was called")
        branch_files = lab.git("ls-tree", "-r", "--name-only", st["branch"])
        self.assertIn("src/alpha.py", branch_files)
        self.assertEqual(st["decisions"][0]["decision"], "answer() returns 42")
        self.assertGreaterEqual(st.get("cost_usd", 0), 0.5)

    def test_ac3_no_burner_no_build(self):
        lab = self.lab(burner=False)
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        p = lab.stip("run", check=False)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("builder_sandbox is set but burner is not found", p.stdout + p.stderr)
        self.assertEqual(lab.calls(), [])
        self.assertEqual(lab.git("branch", "--list", "bot/alpha"), "")

    def test_ac4_a_patch_that_does_not_apply_is_a_red_attempt(self):
        lab = self.lab()
        lab.env["FAKE_SANDBOX_BAD"] = "first"
        lab.spec("alpha")
        lab.plan(alpha=["right", "right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["attempts"], 2)
        self.assertTrue(st["proven"])
        self.assertFalse(st["evidence"][0]["acceptance"]["code"] == 0)
        second = next((lab.root / ".stip/state/alpha/steps").glob("*-build-2"))
        self.assertIn("the sandbox patch did not apply", (second / "prompt.md").read_text())
        self.assertNotIn("nope.py", lab.git("ls-tree", "-r", "--name-only", st["branch"]))

    def test_ac5_without_the_setting_builders_run_as_today(self):
        lab = self.lab(sandbox=False)
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["status"], "pr")
        self.assertEqual(self.calls(), [])
        self.assertTrue([c for c in lab.calls() if c.get("role") == "builder"])

    def test_ac6_status_json_names_the_sandbox(self):
        lab = self.lab()
        self.assertEqual(json.loads(lab.stip("status", "--json").stdout)["builder_sandbox"], "dev/agent-dev")

    def test_ac6_status_json_without_a_sandbox(self):
        lab = self.lab(sandbox=False)
        self.assertIsNone(json.loads(lab.stip("status", "--json").stdout)["builder_sandbox"])

    def test_ac7_docs_explain_the_sandbox(self):
        docs = (ROOT / "docs" / "stip3.md").read_text()
        for needle in ("builder_sandbox", "dev/agent-dev", "changes.patch", "burner is not found"):
            self.assertIn(needle, docs)


if __name__ == "__main__":
    unittest.main()
