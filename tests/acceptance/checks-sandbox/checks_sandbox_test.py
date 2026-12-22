"""Acceptance tests for checks-sandbox: with builder_sandbox, the engine runs the acceptance tests and the
checks through `burner exec`, with a fake burner."""
import importlib.util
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

# `burner run dev/agent-dev` is builder-sandbox's own fake (it returns the right patch).
_spec = importlib.util.spec_from_file_location(
    "builder_sandbox_test", ROOT / "tests" / "acceptance" / "builder-sandbox" / "builder_sandbox_test.py")
_bs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_bs)
FAKE_RUN = _bs.FAKE_BURNER

# `burner exec APP --cmd CMD ... --json`: like the real one, it runs CMD in a copy of APP (here a temp folder,
# there a sandbox), so a command naming the host worktree path is refused. FAKE_EXEC_FAIL=1: burner cannot run it.
FAKE_EXEC = r"""#!/usr/bin/env python3
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
args = sys.argv[1:]
if args[:1] != ["exec"]:
    os.execv(sys.executable, [sys.executable, os.environ["FAKE_RUN_SCRIPT"], *args])
with Path(os.environ["FAKE_BURNER_LOG"]).open("a") as f:
    f.write(json.dumps(args) + "\n")
if os.environ.get("FAKE_EXEC_FAIL"):
    print("recipe catalog updated: a \u2192 b", file=sys.stderr)
    print("sbx: not logged in", file=sys.stderr)
    sys.exit(3)
if "--json" not in args or "--cmd" not in args:
    print("usage: burner exec APP --cmd CMD [flags]", file=sys.stderr)
    sys.exit(2)
app = Path(args[1])
cmd = args[args.index("--cmd") + 1]
if str(app) in cmd or str(app.resolve()) in cmd:
    print("the command names a host path, which does not exist in the sandbox", file=sys.stderr)
    sys.exit(2)
ws = Path(tempfile.mkdtemp()) / "workspace"
shutil.copytree(app, ws, ignore=shutil.ignore_patterns(".git"))
p = subprocess.run(cmd, shell=True, cwd=ws, capture_output=True, text=True, timeout=300)
print(json.dumps({"schema_version": "1", "command": cmd, "exit_code": p.returncode, "timed_out": False,
                  "seconds": 0.1, "output_tail": (p.stdout + p.stderr)[-4000:]}))
"""


def path_without_burner() -> str:
    keep = [d for d in os.environ.get("PATH", "").split(os.pathsep) if d and not (Path(d) / "burner").exists()]
    return os.pathsep.join(keep)


class ChecksSandboxTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "burner").write_text(FAKE_EXEC)
        (bin_dir / "burner").chmod(0o755)
        self.run_script = self.tmp / "fake_run.py"
        self.run_script.write_text(FAKE_RUN)
        self.bin_dir = bin_dir
        self.log = self.tmp / "burner.jsonl"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def lab(self, sandbox: bool = True, **cfg) -> Lab:
        lab = Lab(self.tmp, **({"builder_sandbox": "dev/agent-dev"} if sandbox else {}), **cfg)
        lab.env["PATH"] = f"{self.bin_dir}{os.pathsep}{path_without_burner()}"
        lab.env["FAKE_BURNER_LOG"] = str(self.log)
        lab.env["FAKE_RUN_SCRIPT"] = str(self.run_script)
        return lab

    def calls(self, kind: str) -> list[list[str]]:
        rows = [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []
        return [r for r in rows if r[:1] == [kind]]

    def test_ac1_a_sandboxed_spec_runs_its_checks_with_burner_exec(self):
        lab = self.lab(check="echo check-ok")
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["proven"]), ("pr", True), st.get("history"))
        execs = self.calls("exec")
        cmds = [c[c.index("--cmd") + 1] for c in execs]
        self.assertIn("echo check-ok", cmds)
        self.assertTrue(any("tests/acceptance/alpha" in c for c in cmds), cmds)
        self.assertTrue(all("--json" in c for c in execs))
        ev = st["evidence"][-1]
        self.assertEqual(ev["acceptance"]["where"], "sandbox")
        self.assertEqual(ev["check"]["where"], "sandbox")
        self.assertEqual(ev["acceptance"]["code"], 0)
        self.assertIn("check-ok", ev["check"]["tail"])

    def test_ac2_a_failing_check_in_the_sandbox_is_red(self):
        lab = self.lab(check="echo check-broke; exit 1")
        lab.spec("alpha", max_attempts=2)
        lab.stip("run", check=False)
        st = lab.state("alpha")
        self.assertFalse(st.get("proven"))
        ev = st["evidence"][-1]
        self.assertEqual(ev["check"]["code"], 1)
        self.assertIn("check-broke", ev["check"]["tail"])
        self.assertEqual(ev["check"]["where"], "sandbox")
        prompt = (lab.root / ".stip/state/alpha/steps/02-build-2/prompt.md").read_text()
        self.assertIn("check-broke", prompt)

    def test_ac3_burner_cannot_run_the_checks_parks_the_spec(self):
        lab = self.lab(check="echo check-ok")
        lab.env["FAKE_EXEC_FAIL"] = "1"
        lab.spec("alpha", max_attempts=4)
        lab.stip("run", check=False)
        st = lab.state("alpha")
        self.assertEqual(st["status"], "parked", st.get("history"))
        question = st.get("question", "")
        self.assertTrue(question.startswith("the sandbox could not run the checks"), question)
        self.assertIn("sbx: not logged in", question)
        self.assertEqual(len(self.calls("run")), 1)

    def test_ac4_without_builder_sandbox_the_checks_stay_on_the_host(self):
        lab = self.lab(sandbox=False, check="echo check-ok")
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        st = lab.state("alpha")
        self.assertTrue(st["proven"])
        self.assertEqual(self.calls("exec"), [])
        ev = st["evidence"][-1]
        self.assertEqual(ev["acceptance"]["where"], "host")
        self.assertEqual(ev["check"]["where"], "host")


class Docs(unittest.TestCase):
    def test_ac5_the_docs_say_the_checks_run_in_the_sandbox(self):
        text = (ROOT / "docs" / "stip3.md").read_text()
        start = text.find("## Builders in a sandbox")
        self.assertGreaterEqual(start, 0, "the Builders in a sandbox section is missing")
        end = text.find("\n## ", start + 1)
        section = text[start:end if end > 0 else len(text)]
        self.assertIn("burner exec", section)
        self.assertNotIn("the engine runs them on the host", section)


if __name__ == "__main__":
    unittest.main()
