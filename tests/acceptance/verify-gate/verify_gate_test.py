"""Acceptance tests for verify-gate: `stip.py verify`, `init --ci github` and `stip.py protect`."""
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

FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FAKE_GH_LOG"], "a") as f:
    args = sys.argv[1:]
    reads = "--input" in args and args.index("--input") + 1 < len(args) and args[args.index("--input") + 1] == "-"
    f.write(json.dumps({"argv": args, "stdin": sys.stdin.read() if reads else ""}) + "\\n")
print("{}")
"""


def merged_lab(tmp: Path, **cfg) -> Lab:
    lab = Lab(tmp, **cfg)
    lab.spec("alpha")
    lab.spec("beta")
    lab.plan(alpha=["right"], beta=["right"])
    lab.stip("run")
    lab.stip("accept", "alpha")
    lab.stip("accept", "beta")
    return lab


class VerifyTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_ac1_verify_passes_every_merged_spec(self):
        lab = merged_lab(self.tmp)
        p = lab.stip("verify")
        self.assertIn("PASS alpha", p.stdout)
        self.assertIn("PASS beta", p.stdout)
        lines = [x.strip() for x in p.stdout.splitlines()]
        self.assertFalse([x for x in lines if x in ("PASS check", "FAIL check")], "no check is set")

    def test_ac2_a_broken_behaviour_fails_and_the_others_still_run(self):
        lab = merged_lab(self.tmp)
        (lab.root / "src/alpha.py").write_text("def answer():\n    return 41\n")
        lab.git("commit", "-qam", "break alpha")
        p = lab.stip("verify", check=False)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("FAIL alpha", p.stdout)
        self.assertIn("PASS beta", p.stdout)
        self.assertIn("41", p.stdout + p.stderr)
        only = lab.stip("verify", "beta")
        self.assertIn("PASS beta", only.stdout)
        self.assertNotIn("alpha", only.stdout)

    def test_ac3_the_check_runs_once_and_can_fail(self):
        lab = merged_lab(self.tmp)
        cfg_path = lab.root / ".stip/config.json"
        cfg = json.loads(cfg_path.read_text())
        cfg["check"] = "echo checked >> check.log"
        cfg_path.write_text(json.dumps(cfg))
        p = lab.stip("verify")
        self.assertIn("PASS check", p.stdout)
        self.assertEqual((lab.root / "check.log").read_text().count("checked"), 1)
        cfg["check"] = "exit 3"
        cfg_path.write_text(json.dumps(cfg))
        p = lab.stip("verify", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("FAIL check", p.stdout)
        self.assertIn("PASS alpha", p.stdout)

    def test_ac4_verify_runs_in_a_fresh_clone_without_state(self):
        lab = merged_lab(self.tmp)
        clone = self.tmp / "clone"
        subprocess.run(["git", "clone", "-q", "-b", "dev", str(lab.root), str(clone)], check=True, env=lab.env)
        self.assertFalse((clone / ".stip/state").exists())
        p = subprocess.run([sys.executable, ".stip/stip.py", "verify"], cwd=clone, env=lab.env,
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("PASS alpha", p.stdout)
        self.assertIn("PASS beta", p.stdout)

    def test_ac4_nothing_to_verify_is_a_pass(self):
        lab = Lab(self.tmp)
        p = lab.stip("verify")
        self.assertEqual(p.returncode, 0)
        self.assertIn("nothing to verify", p.stdout.lower())

    def test_ac5_verify_json_is_versioned(self):
        lab = merged_lab(self.tmp)
        out = json.loads(lab.stip("verify", "--json").stdout)
        self.assertEqual(out["schema_version"], 1)
        self.assertTrue(out["ok"])
        self.assertEqual(sorted(r["id"] for r in out["results"]), ["alpha", "beta"])
        for r in out["results"]:
            self.assertTrue(r["ok"])
            self.assertIn("command", r)
            self.assertIn("seconds", r)
        self.assertIsNone(out["check"])
        (lab.root / "src/beta.py").write_text("def answer():\n    return 0\n")
        p = lab.stip("verify", "--json", check=False)
        self.assertEqual(p.returncode, 1)
        out = json.loads(p.stdout)
        self.assertFalse(out["ok"])
        self.assertEqual({r["id"]: r["ok"] for r in out["results"]}, {"alpha": True, "beta": False})


class CiAndProtectTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.lab = Lab(self.tmp)
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        gh = bin_dir / "gh"
        gh.write_text(FAKE_GH)
        gh.chmod(0o755)
        self.gh_log = self.tmp / "gh.jsonl"
        self.env = {**self.lab.env, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
                    "FAKE_GH_LOG": str(self.gh_log)}

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def gh_calls(self) -> list[dict]:
        return [json.loads(x) for x in self.gh_log.read_text().splitlines()] if self.gh_log.exists() else []

    def test_ac6_init_ci_github_writes_the_workflow_once(self):
        lab = self.lab
        wf = lab.root / ".github/workflows/stip.yml"
        self.assertFalse(wf.exists())
        lab.stip("init", "--no-claude")
        self.assertFalse(wf.exists(), "init without --ci must not write a workflow")
        lab.stip("init", "--no-claude", "--ci", "github")
        text = wf.read_text()
        for needle in ("stip-verify", "pull_request", "python3 .stip/stip.py verify", "dev", "staging", "main"):
            self.assertIn(needle, text, needle)
        wf.write_text(text + "# edited by hand\n")
        before = wf.read_bytes()
        p = lab.stip("init", "--no-claude", "--ci", "github")
        self.assertEqual(wf.read_bytes(), before)
        self.assertIn("stip.yml", p.stdout + p.stderr)

    def test_ac7_protect_prints_the_rules_and_runs_nothing(self):
        p = self.lab.stip("protect", env=self.env)
        out = p.stdout
        for branch in ("dev", "staging", "main"):
            self.assertIn(f"repos/{{owner}}/{{repo}}/branches/{branch}/protection", out)
        self.assertIn("gh api --method PUT", out)
        self.assertIn("stip-verify", out)
        self.assertEqual(self.gh_calls(), [])

    def test_ac8_protect_apply_runs_gh_with_the_body_on_stdin(self):
        self.lab.stip("protect", "--apply", env=self.env)
        calls = [c for c in self.gh_calls() if any("/protection" in a for a in c["argv"])]
        self.assertEqual(len(calls), 3)
        branches = []
        for c in calls:
            argv = c["argv"]
            self.assertEqual(argv[0], "api")
            self.assertIn("--method", argv)
            self.assertEqual(argv[argv.index("--method") + 1], "PUT")
            self.assertEqual(argv[argv.index("--input") + 1], "-")
            path = next(a for a in argv if a.startswith("repos/"))
            branches.append(path.split("/branches/")[1].split("/")[0])
            body = json.loads(c["stdin"])
            checks = body["required_status_checks"]
            names = list(checks.get("contexts") or []) + [x.get("context") for x in checks.get("checks") or []]
            self.assertIn("stip-verify", names)
            self.assertFalse(checks["strict"])
            self.assertEqual(body["required_pull_request_reviews"]["required_approving_review_count"], 0)
            self.assertTrue(body["enforce_admins"])
            self.assertFalse(body["allow_force_pushes"])
            self.assertFalse(body["allow_deletions"])
        self.assertEqual(sorted(branches), ["dev", "main", "staging"])

    def test_ac8_an_agent_cannot_protect(self):
        p = self.lab.stip("protect", "--apply", check=False, env={**self.env, "STIP_AGENT": "1"})
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("human", p.stderr)
        self.assertEqual(self.gh_calls(), [])

    def test_ac8_init_denies_protect_to_claude_code(self):
        self.lab.stip("init")
        deny = json.loads((self.lab.root / ".claude/settings.json").read_text())["permissions"]["deny"]
        self.assertTrue(any("stip.py protect" in r for r in deny), deny)


class CiDocsTest(unittest.TestCase):
    def test_ac9_the_gate_is_documented(self):
        text = (ROOT / "docs" / "stip3.md").read_text()
        self.assertIn("## CI and branch rules", text)
        section = text.split("## CI and branch rules", 1)[1].split("\n## ", 1)[0]
        for needle in ("stip.py verify", "init --ci github", "stip.py protect", "promotion", "stip-verify"):
            self.assertIn(needle, section, needle)


if __name__ == "__main__":
    unittest.main()
