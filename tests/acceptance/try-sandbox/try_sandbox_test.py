"""Acceptance tests for try-sandbox: `stip.py try --run` through `burner preview`, with a fake burner."""
import json
import os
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

URL = "http://127.0.0.1:18080"
FAKE_BURNER = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FAKE_BURNER_LOG"], "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
code = int(os.environ.get("FAKE_BURNER_EXIT", "0"))
if code:
    print("the app did not answer on http://localhost:8000/", file=sys.stderr)
    sys.exit(code)
print(json.dumps({"schema_version": "1", "sandbox": "lab-preview-120000", "url": "%s",
                  "stop": ["sbx", "rm", "--force", "lab-preview-120000"], "run_dir": "/tmp/run"}))
""" % URL


def path_without_burner() -> str:
    keep = [d for d in os.environ.get("PATH", "").split(os.pathsep) if d and not (Path(d) / "burner").exists()]
    return os.pathsep.join(keep)


class TrySandboxTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.lab = Lab(tmp)
        self.lab.env["PATH"] = path_without_burner()
        bin_dir = tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "burner").write_text(FAKE_BURNER)
        (bin_dir / "burner").chmod(0o755)
        self.log = tmp / "burner.jsonl"
        self.with_burner = {**self.lab.env, "PATH": f"{bin_dir}{os.pathsep}{self.lab.env['PATH']}",
                            "FAKE_BURNER_LOG": str(self.log)}
        self.without_burner = {**self.lab.env, "FAKE_BURNER_LOG": str(self.log)}

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def build(self, sid: str, **try_fields) -> None:
        lab = self.lab
        lab.spec(sid, approve=False)
        p = lab.root / ".stip/drafts" / sid / "spec.json"
        data = json.loads(p.read_text())
        data["try"] = {"command": "python3 -c \"print('local try ran')\"", "scenarios": ["open the page"], **try_fields}
        p.write_text(json.dumps(data))
        lab.stip("approve", sid)
        time.sleep(1.1)
        lab.plan(**{sid: ["right"]})
        lab.stip("run")

    def calls(self) -> list[list[str]]:
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def tries(self, sid: str) -> list[str]:
        return [h["event"] for h in self.lab.state(sid)["history"] if h["event"] == "tried by the human"]

    def test_ac1_a_web_try_runs_in_a_burner_preview(self):
        self.build("alpha", port=8000)
        p = self.lab.stip("try", "alpha", "--run", env=self.with_burner)
        self.assertIn(URL, p.stdout)
        self.assertIn("sbx rm --force lab-preview-120000", p.stdout)
        self.assertNotIn("local try ran", p.stdout)
        calls = self.calls()
        self.assertEqual(len(calls), 1)
        argv = calls[0]
        self.assertEqual(argv[0], "preview")
        self.assertEqual(Path(argv[1]).resolve(), Path(self.lab.state("alpha")["worktree"]).resolve())
        self.assertEqual(argv[argv.index("--app-port") + 1], "8000")
        self.assertIn("local try ran", argv[argv.index("--app-cmd") + 1])
        self.assertIn("--json", argv)
        self.assertIn("--runs-dir", argv)
        self.assertNotIn("--app-health", argv)
        self.assertEqual(len(self.tries("alpha")), 1)
        last = self.lab.state("alpha")["last_try"]
        self.assertEqual((last["where"], last["url"], last["sandbox"]), ("sandbox", URL, "lab-preview-120000"))

    def test_ac2_the_health_path_is_passed(self):
        self.build("alpha", port=8000, health="/healthz")
        self.lab.stip("try", "alpha", "--run", env=self.with_burner)
        argv = self.calls()[0]
        self.assertEqual(argv[argv.index("--app-health") + 1], "/healthz")

    def test_ac3_a_failed_preview_records_no_try(self):
        self.build("alpha", port=8000)
        p = self.lab.stip("try", "alpha", "--run", check=False, env={**self.with_burner, "FAKE_BURNER_EXIT": "4"})
        self.assertEqual(p.returncode, 4)
        self.assertIn("did not answer", p.stdout + p.stderr)
        self.assertEqual(self.tries("alpha"), [])
        self.assertNotIn("last_try", self.lab.state("alpha"))

    def test_ac4_without_burner_the_try_runs_locally_and_says_so(self):
        self.build("alpha", port=8000)
        p = self.lab.stip("try", "alpha", "--run", env=self.without_burner)
        self.assertIn("burner not found", p.stdout + p.stderr)
        self.assertIn("local try ran", p.stdout)
        self.assertEqual(len(self.tries("alpha")), 1)
        self.assertEqual(self.lab.state("alpha")["last_try"]["where"], "local")
        self.assertEqual(self.calls(), [])

    def test_ac5_no_port_or_local_never_calls_burner(self):
        self.build("alpha")
        p = self.lab.stip("try", "alpha", "--run", env=self.with_burner)
        self.assertIn("local try ran", p.stdout)
        self.assertNotIn("burner not found", p.stdout + p.stderr)
        self.build("beta", port=8000)
        p = self.lab.stip("try", "beta", "--run", "--local", env=self.with_burner)
        self.assertIn("local try ran", p.stdout)
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.lab.state("beta")["last_try"]["where"], "local")

    def test_ac6_sandbox_is_refused_when_it_cannot_happen(self):
        self.build("alpha")
        p = self.lab.stip("try", "alpha", "--run", "--sandbox", check=False, env=self.with_burner)
        self.assertEqual(p.returncode, 1)
        self.assertIn("port", p.stdout + p.stderr)
        self.build("beta", port=8000)
        p = self.lab.stip("try", "beta", "--run", "--sandbox", check=False, env=self.without_burner)
        self.assertEqual(p.returncode, 1)
        self.assertIn("burner", p.stdout + p.stderr)
        self.assertNotIn("local try ran", p.stdout)
        self.assertEqual(self.tries("alpha") + self.tries("beta"), [])

    def test_ac7_an_agent_never_starts_a_sandbox(self):
        self.build("alpha", port=8000)
        self.lab.stip("try", "alpha", "--run", check=False, env={**self.with_burner, "STIP_AGENT": "1"})
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.tries("alpha"), [])

    def test_ac8_status_json_shows_the_last_try(self):
        self.build("alpha", port=8000)
        spec = lambda: next(v for v in json.loads(self.lab.stip("status", "--json").stdout)["specs"] if v["id"] == "alpha")
        self.assertIsNone(spec()["try"]["last_try"])
        self.lab.stip("try", "alpha", "--run", env=self.with_burner)
        model = json.loads(self.lab.stip("status", "--json").stdout)
        self.assertEqual(model["schema_version"], 1)
        self.assertEqual(spec()["try"]["last_try"]["url"], URL)


class TrySandboxDocsTest(unittest.TestCase):
    def test_ac9_the_sandboxed_try_is_documented(self):
        doc = (ROOT / "docs" / "stip3.md").read_text()
        for needle in ("try.port", "burner preview", "--local", "--sandbox"):
            self.assertIn(needle, doc, needle)
        skill = (ROOT / "skills" / "stip-define" / "SKILL.md").read_text()
        self.assertIn("try.port", skill)
        self.assertIn("burner", skill)


if __name__ == "__main__":
    unittest.main()
