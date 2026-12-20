"""`stip.py verify`, `init --ci github` and `stip.py protect`: the paths the acceptance tests leave out."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import Lab, stip  # noqa: E402


def merged(root: Path, sid: str, body: str = "print('ok')\n", tests: bool = True, spec: dict | None = None) -> None:
    """A spec as a merge leaves it: its contract folder and its acceptance tests."""
    d = root / ".stip/specs" / sid
    d.mkdir(parents=True)
    (d / "spec.json").write_text(json.dumps(spec or {"id": sid}))
    if tests:
        t = root / "tests/acceptance" / sid
        t.mkdir(parents=True)
        (t / f"{sid}_test.py").write_text(body)


class VerifyUnitTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.lab = Lab(self.tmp)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_an_unknown_id_is_an_error_and_runs_nothing(self):
        merged(self.lab.root, "alpha")
        p = self.lab.stip("verify", "ghost", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("ghost", p.stderr)
        self.assertNotIn("PASS", p.stdout)

    def test_a_spec_without_tests_fails(self):
        merged(self.lab.root, "alpha", tests=False)
        merged(self.lab.root, "beta")
        p = self.lab.stip("verify", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("FAIL alpha", p.stdout)
        self.assertIn("PASS beta", p.stdout)

    def test_the_spec_command_wins_over_the_config_and_state_is_not_created(self):
        merged(self.lab.root, "alpha", spec={"id": "alpha", "acceptance": "echo {dir} > seen.txt"})
        state = self.lab.root / ".stip/state"
        self.assertFalse(state.exists())
        out = json.loads(self.lab.stip("verify", "--json").stdout)
        self.assertEqual((self.lab.root / "seen.txt").read_text().strip(), "tests/acceptance/alpha")
        self.assertEqual(out["results"][0]["command"], "echo tests/acceptance/alpha > seen.txt")
        self.assertFalse(state.exists())

    def test_verify_runs_in_the_checkout_it_is_called_from(self):
        lab = self.lab
        merged(lab.root, "alpha", body="import sys\nsys.exit(1)\n")
        lab.git("add", "-A")
        lab.git("commit", "-qm", "red alpha")
        wt = self.tmp / "wt"
        lab.git("worktree", "add", "-q", "-b", "fix", str(wt))
        (wt / "tests/acceptance/alpha/alpha_test.py").write_text("print('ok')\n")
        p = subprocess.run([sys.executable, ".stip/stip.py", "verify"], cwd=wt, env=lab.env,
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(lab.stip("verify", check=False).returncode, 1)

    def test_json_keeps_stdout_parseable_on_a_failure(self):
        merged(self.lab.root, "alpha", body="import sys\nprint('boom-7')\nsys.exit(1)\n")
        p = self.lab.stip("verify", "--json", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertFalse(json.loads(p.stdout)["ok"])
        self.assertIn("boom-7", p.stderr)


class BranchRulesUnitTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def fake_gh(self, script: str) -> dict:
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        gh = bin_dir / "gh"
        gh.write_text("#!/bin/sh\n" + script)
        gh.chmod(0o755)
        return {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}

    def test_promotion_is_configurable_and_never_repeats_the_base(self):
        lab = Lab(self.tmp, base="main", promotion=["main", "prod"])
        out = lab.stip("protect").stdout
        self.assertEqual(out.count("gh api --method PUT"), 2)
        self.assertIn("branches/prod/protection", out)
        self.assertNotIn("staging", out)
        lab.stip("init", "--no-claude", "--ci", "github")
        text = (lab.root / ".github/workflows/stip.yml").read_text()
        self.assertIn('branches: ["main", "prod"]', text)
        self.assertIn('branches: ["main"]', text)

    def test_apply_reports_each_branch_and_exits_1_when_one_fails(self):
        lab = Lab(self.tmp)
        env = {**lab.env, **self.fake_gh('cat >/dev/null\ncase "$*" in *staging*) echo denied >&2; exit 1;; esac\n')}
        p = lab.stip("protect", "--apply", check=False, env=env)
        self.assertEqual(p.returncode, 1)
        self.assertIn("dev: protected", p.stdout)
        self.assertIn("staging: FAILED", p.stdout)
        self.assertIn("denied", p.stdout)
        self.assertIn("main: protected", p.stdout)

    def test_apply_says_what_to_do_about_a_branch_missing_on_github(self):
        lab = Lab(self.tmp)
        env = {**lab.env, **self.fake_gh(
            'cat >/dev/null\ncase "$*" in *branches/dev/*) exit 0;; esac\n'
            'echo \'{"message":"Branch not found","status":"404"}\'\necho "gh: Branch not found (HTTP 404)" >&2\nexit 1\n')}
        p = lab.stip("protect", "--apply", check=False, env=env)
        self.assertEqual(p.returncode, 1)
        self.assertIn("dev: protected", p.stdout)
        for branch in ("staging", "main"):
            self.assertIn(f"{branch}: FAILED", p.stdout)
            self.assertIn(f"{branch} does not exist on GitHub", p.stdout)
        self.assertIn('"promotion"', p.stdout)
        self.assertIn("Not protected: staging, main", p.stdout)

    def test_apply_gives_no_missing_branch_hint_for_another_failure(self):
        lab = Lab(self.tmp)
        env = {**lab.env, **self.fake_gh('cat >/dev/null\necho "gh: Must have admin rights (HTTP 403)" >&2\nexit 1\n')}
        p = lab.stip("protect", "--apply", check=False, env=env)
        self.assertEqual(p.returncode, 1)
        self.assertNotIn("does not exist on GitHub", p.stdout)
        self.assertIn("Not protected: dev, staging, main", p.stdout)

    def test_the_printed_body_is_the_one_applied(self):
        body = stip.protection_body()
        self.assertEqual(body["required_status_checks"], {"strict": False, "contexts": ["stip-verify"]})
        self.assertIsNone(body["restrictions"])
        lab = Lab(self.tmp)
        self.assertIn(json.dumps(body, indent=2), lab.stip("protect").stdout)


if __name__ == "__main__":
    unittest.main()
