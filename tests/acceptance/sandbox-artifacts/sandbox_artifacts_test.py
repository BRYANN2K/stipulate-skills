"""Acceptance tests for sandbox-artifacts: the engine reads a sandboxed builder's work from the folder of a real burner run."""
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
RECORDED = Path(__file__).resolve().parent / "recorded-run"
sys.path.insert(0, str(ROOT / "tests"))
from test_stip3_engine import Lab  # noqa: E402

MARKER = "host-file-marker-7731"

# Copies the recorded run as its run folder, then writes the answer of the spec named by --runs-dir.
# FAKE_MODES: one mode per call, the last repeats.
#   right | noreply | nopatch (the report still lists it) | park (no change reported)
#   link-reply | link-patch | link-folder (links to FAKE_OUTSIDE)
FAKE_BURNER = r"""#!/usr/bin/env python3
import json, os, shutil, sys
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
if "--json" not in args or "--yes" not in args:
    print("usage: burner run <recipe> [flags]", file=sys.stderr)
    sys.exit(2)
log = Path(os.environ["FAKE_BURNER_LOG"])
calls = len(log.read_text().splitlines()) if log.exists() else 0
with log.open("a") as f:
    f.write(json.dumps(args) + "\n")
modes = os.environ["FAKE_MODES"].split(",")
mode = modes[min(calls, len(modes) - 1)]
runs = Path(args[args.index("--runs-dir") + 1])
sid = runs.parent.name
mod = sid.replace("-", "_")
run_dir = runs / f"20261221-22094{calls}-agent-dev"
shutil.copytree(os.environ["RECORDED"], run_dir)
art = run_dir / "workspace" / "evidence" / "artifacts"
outside = Path(os.environ["FAKE_OUTSIDE"])


def new_file(path, text):
    lines = text.splitlines()
    return (f"diff --git a/{path} b/{path}\nnew file mode 100644\n--- /dev/null\n+++ b/{path}\n"
            f"@@ -0,0 +1,{len(lines)} @@\n" + "".join(f"+{x}\n" for x in lines))


(art / "changes.patch").write_text(new_file(f"src/{mod}.py", "def answer():\n    return 42\n") + new_file(f"docs/{mod}.md", f"# {sid}\n"))
(art / "summary.md").write_text("Summary only: wrote answer().\n")
reply = {"status": "done", "decisions": [{"decision": "answer() returns 42", "why": "the contract asks for it"}]}
if mode == "park":
    reply = {"status": "park", "decisions": [], "question": "Return 42 or 43? Recommended: 42."}
    report = json.loads((run_dir / "report.json").read_text())
    report["artifacts"] = [x for x in report["artifacts"] if not x["path"].endswith("changes.patch")]
    report["metrics"]["files_changed"] = 0
    (run_dir / "report.json").write_text(json.dumps(report))
(art / "reply.json").write_text(json.dumps(reply))
if mode in ("nopatch", "park", "link-patch"):
    (art / "changes.patch").unlink()
if mode in ("noreply", "link-reply"):
    (art / "reply.json").unlink()
if mode == "link-reply":
    (art / "reply.json").symlink_to(outside / "reply.json")
if mode == "link-patch":
    (art / "changes.patch").symlink_to(outside / "changes.patch")
if mode == "link-folder":
    shutil.rmtree(art)
    art.symlink_to(outside)
print(json.dumps({"schema_version": "1", "type": "step", "seq": 0, "name": "agent"}), flush=True)
print(json.dumps({"schema_version": "1", "type": "done", "seq": 1, "exit_code": 0, "report": str(run_dir / "report.md")}), flush=True)
"""


class SandboxArtifactsTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.bin_dir = self.tmp / "bin"
        self.bin_dir.mkdir()
        (self.bin_dir / "burner").write_text(FAKE_BURNER)
        (self.bin_dir / "burner").chmod(0o755)
        self.outside = self.tmp / "outside"
        self.outside.mkdir()
        (self.outside / "reply.json").write_text(json.dumps(
            {"status": "done", "decisions": [{"decision": MARKER, "why": MARKER}]}))
        (self.outside / "changes.patch").write_text(
            f"diff --git a/src/alpha.py b/src/alpha.py\nnew file mode 100644\n--- /dev/null\n+++ b/src/alpha.py\n"
            f"@@ -0,0 +1,3 @@\n+# {MARKER}\n+def answer():\n+    return 42\n")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def build(self, modes: str, max_attempts: int = 4) -> tuple[Lab, dict]:
        lab = Lab(self.tmp, builder_sandbox="dev/agent-dev")
        lab.env.update(PATH=f"{self.bin_dir}{os.pathsep}{lab.env['PATH']}", FAKE_BURNER_LOG=str(self.tmp / "burner.jsonl"),
                       FAKE_MODES=modes, FAKE_OUTSIDE=str(self.outside), RECORDED=str(RECORDED))
        lab.spec("alpha", max_attempts=max_attempts)
        lab.stip("run", check=False)
        return lab, lab.state("alpha")

    def step(self, lab: Lab, name: str) -> Path:
        return next((lab.root / ".stip/state/alpha/steps").glob(f"*-{name}"))

    def test_ac1_the_patch_and_the_reply_of_a_real_run_folder(self):
        lab, st = self.build("right")
        self.assertEqual(st["status"], "pr", st.get("history"))
        self.assertTrue(st["proven"])
        self.assertEqual(st["attempts"], 1)
        self.assertIn("src/alpha.py", lab.git("ls-tree", "-r", "--name-only", st["branch"]))
        self.assertEqual(st["decisions"][0]["decision"], "answer() returns 42")
        meta = json.loads((self.step(lab, "build-1") / "meta.json").read_text())
        self.assertTrue(meta["sandbox"]["patch"].endswith("workspace/evidence/artifacts/changes.patch"), meta)
        self.assertIsNone(meta["sandbox"]["error"])

    def test_ac1_without_a_reply_the_summary_is_read(self):
        _, st = self.build("noreply")
        self.assertEqual(st["status"], "pr", st.get("history"))
        self.assertTrue(st["proven"])

    def test_ac2_a_reported_patch_that_is_missing_is_a_red_attempt(self):
        lab, st = self.build("nopatch,right")
        self.assertEqual(st["attempts"], 2, st.get("history"))
        self.assertTrue(st["proven"])
        meta = json.loads((self.step(lab, "build-1") / "meta.json").read_text())
        self.assertIn("the sandbox patch is missing:", meta["sandbox"]["error"] or "")
        prompt = (self.step(lab, "build-2") / "prompt.md").read_text()
        self.assertIn("the sandbox patch is missing:", prompt)
        self.assertIn("workspace/evidence/artifacts/changes.patch", prompt)

    def test_ac3_a_builder_that_parks_without_a_change(self):
        lab, st = self.build("park")
        self.assertEqual(st["status"], "parked", st.get("history"))
        self.assertIn("Return 42 or 43?", json.dumps(st))

    def check_link(self, mode: str) -> None:
        lab, st = self.build(f"{mode},right")
        self.assertEqual(st["attempts"], 2, st.get("history"))
        meta = json.loads((self.step(lab, "build-1") / "meta.json").read_text())
        self.assertIn("the sandbox left a link instead of a file:", meta["sandbox"]["error"] or "")
        self.assertIsNone(meta["sandbox"]["patch"])
        self.assertIn("the sandbox left a link instead of a file:", (self.step(lab, "build-2") / "prompt.md").read_text())
        state = lab.root / ".stip" / "state"
        seen = [p for p in state.rglob("*") if p.is_file() and not p.is_symlink() and "sandbox" not in p.relative_to(state).parts
                and MARKER in p.read_text(errors="replace")]
        self.assertEqual(seen, [])
        self.assertNotIn(MARKER, lab.git("log", "-p", st["branch"]))

    def test_ac4_a_linked_reply_is_not_read(self):
        self.check_link("link-reply")

    def test_ac4_a_linked_patch_is_not_applied(self):
        self.check_link("link-patch")

    def test_ac4_a_linked_folder_is_not_read(self):
        self.check_link("link-folder")

    def test_ac5_the_docs_give_the_paths_and_the_reasons(self):
        docs = (ROOT / "docs" / "stip3.md").read_text()
        for needle in ("workspace/evidence/artifacts/changes.patch", "the sandbox patch is missing", "the sandbox left a link instead of a file"):
            self.assertIn(needle, docs)
        self.assertNotIn("<run folder>/artifacts/", docs)


if __name__ == "__main__":
    unittest.main()
