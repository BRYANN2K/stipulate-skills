"""Acceptance tests for cockpit-release: cross-built archives, checksums, the signed release workflow."""
import hashlib
import platform
import re
import shutil
import subprocess
import tarfile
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
COCKPIT = ROOT / "packages" / "cockpit"
SCRIPT = COCKPIT / "scripts" / "build-release.sh"
WORKFLOW = ROOT / ".github" / "workflows" / "cockpit-release.yml"
TARGETS = [(o, a) for o in ("darwin", "linux") for a in ("amd64", "arm64")]


def host() -> tuple[str, str]:
    arch = {"x86_64": "amd64", "amd64": "amd64", "arm64": "arm64", "aarch64": "arm64"}[platform.machine().lower()]
    return platform.system().lower(), arch


class BuildReleaseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not shutil.which("go"):
            raise AssertionError("these tests need a Go toolchain")
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls._tmp.name) / "dist"
        cls.built = subprocess.run(["bash", str(SCRIPT), "1.2.3", str(cls.out)], cwd=ROOT,
                                 capture_output=True, text=True, timeout=540)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_ac1_four_archives_and_their_checksums(self):
        self.assertEqual(self.built.returncode, 0, self.built.stdout + self.built.stderr)
        names = sorted(p.name for p in self.out.glob("*.tar.gz"))
        self.assertEqual(names, sorted(f"stip-cockpit_1.2.3_{o}_{a}.tar.gz" for o, a in TARGETS))
        lines = (self.out / "checksums.txt").read_text().split("\n")
        entries = dict(reversed(re.fullmatch(r"([0-9a-f]{64})  (\S+)", x).groups()) for x in lines if x.strip())
        self.assertEqual(sorted(entries), names)
        for name, digest in entries.items():
            self.assertEqual(hashlib.sha256((self.out / name).read_bytes()).hexdigest(), digest, name)

    def test_ac2_the_host_archive_holds_a_versioned_binary_and_the_license(self):
        self.assertEqual(self.built.returncode, 0, self.built.stdout + self.built.stderr)
        o, a = host()
        unpacked = Path(self._tmp.name) / "unpacked"
        with tarfile.open(self.out / f"stip-cockpit_1.2.3_{o}_{a}.tar.gz") as tar:
            tar.extractall(unpacked)
        binary = next(p for p in unpacked.rglob("stip-cockpit") if p.is_file())
        self.assertTrue(any(p.name == "LICENSE" for p in unpacked.rglob("*")))
        p = subprocess.run([str(binary), "--version"], capture_output=True, text=True, timeout=30)
        self.assertEqual(p.stdout.strip(), "stip-cockpit 1.2.3")

    def test_ac3_a_bad_version_is_refused(self):
        for bad in ("v1.2.3", "1.2", "latest", ""):
            out = Path(self._tmp.name) / f"bad-{bad or 'empty'}"
            p = subprocess.run(["bash", str(SCRIPT), bad, str(out)], cwd=ROOT, capture_output=True, text=True,
                               timeout=120)
            self.assertEqual(p.returncode, 1, bad)
            self.assertFalse(list(out.glob("*.tar.gz")) if out.exists() else [], bad)

    def test_ac7_a_plain_build_keeps_the_dev_version(self):
        binary = Path(self._tmp.name) / "plain" / "stip-cockpit"
        subprocess.run(["go", "build", "-o", str(binary), "./cmd/stip-cockpit"], cwd=COCKPIT, check=True,
                       capture_output=True, timeout=300)
        p = subprocess.run([str(binary), "--version"], capture_output=True, text=True, timeout=30)
        self.assertEqual(p.stdout.strip(), "stip-cockpit 0.1.0-dev")


class ReleaseWorkflowTest(unittest.TestCase):
    def text(self) -> str:
        self.assertTrue(WORKFLOW.is_file(), WORKFLOW)
        return WORKFLOW.read_text()

    def test_ac4_a_cockpit_tag_builds_signs_and_releases(self):
        t = self.text()
        self.assertRegex(t, r"tags:\s*(\n\s*-\s*)?\[?\s*['\"]?cockpit-v\*")
        for other in ("pull_request", "workflow_dispatch", "schedule:", "branches:"):
            self.assertNotIn(other, t, other)
        for needle in ("build-release.sh", "cosign sign-blob", "--yes", "--bundle", "checksums.txt.sigstore.json",
                       "gh release create"):
            self.assertIn(needle, t, needle)

    def test_ac5_least_privilege_and_pinned_actions(self):
        t = self.text()
        granted = set()
        for block in re.finditer(r"^([ \t]*)permissions:[ \t]*\n((?:\1[ \t]+\S.*\n?)+)", t, re.M):
            for line in block.group(2).splitlines():
                k, _, v = line.strip().partition(":")
                granted.add((k.strip(), v.strip()))
        self.assertEqual(granted, {("contents", "write"), ("id-token", "write")})
        uses = re.findall(r"uses:\s*([^\s#]+)", t)
        self.assertTrue(uses)
        for u in uses:
            self.assertRegex(u, r"@[0-9a-f]{40}$", u)


class InstallDocsTest(unittest.TestCase):
    def test_ac6_the_readme_explains_how_to_verify_a_binary(self):
        text = (COCKPIT / "README.md").read_text()
        self.assertIn("## Install a signed binary", text)
        section = text.split("## Install a signed binary", 1)[1].split("\n## ", 1)[0]
        for needle in ("cosign verify-blob", "--bundle", "checksums.txt.sigstore.json", "--certificate-identity-regexp",
                       "BRYANN2K/stipulate-skills", "cockpit-release.yml",
                       "--certificate-oidc-issuer https://token.actions.githubusercontent.com", "git tag cockpit-v"):
            self.assertIn(needle, section, needle)
        self.assertTrue("sha256sum -c" in section or "shasum -a 256 -c" in section)


if __name__ == "__main__":
    unittest.main()
