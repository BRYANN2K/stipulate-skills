"""Acceptance tests for approve-in-chat: the human approves or rejects in the chat, builders still cannot."""
import json
import os
import re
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
ENGINE = ROOT / "scripts" / "stip.py"
sys.path.insert(0, str(ROOT / "tests"))
from test_stip3_engine import Lab  # noqa: E402

OLD_RULES = [
    "Edit(**/tests/acceptance/**)", "Write(**/tests/acceptance/**)",
    "Edit(**/.stip/specs/**)", "Write(**/.stip/specs/**)",
    "Bash(*stip.py approve*)", "Bash(*stip.py answer*)", "Bash(*stip.py reject*)",
    "Bash(*stip.py accept*)", "Bash(gh pr merge*)",
]
MINE = "Bash(rm -rf /*)"

FAKE_CLAUDE = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FAKE_CLAUDE_LOG"], "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
sys.stdin.read()
"""


def rules_for(rules: list[str], word: str) -> list[str]:
    return [r for r in rules if f"stip.py {word}" in r]


class ApproveInChatTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.lab = Lab(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def init(self) -> dict:
        p = subprocess.run([sys.executable, str(ENGINE), "init"], cwd=self.lab.root, env=self.lab.env,
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return json.loads((self.lab.root / ".claude" / "settings.json").read_text())

    def history(self, sid: str) -> list[dict]:
        model = json.loads(self.lab.stip("status", "--json").stdout)
        spec = next(s for s in model["specs"] if s["id"] == sid)
        return spec["history"]

    def test_ac1_init_does_not_deny_approve_or_reject(self) -> None:
        deny = self.init()["permissions"]["deny"]
        self.assertEqual(rules_for(deny, "approve"), [], deny)
        self.assertEqual(rules_for(deny, "reject"), [], deny)
        for word in ("answer", "accept"):
            self.assertTrue(rules_for(deny, word), f"no deny rule for {word}: {deny}")
        self.assertTrue([r for r in deny if "gh pr merge" in r], deny)

    def test_ac2_init_again_removes_only_the_old_approve_and_reject_rules(self) -> None:
        sp = self.lab.root / ".claude" / "settings.json"
        sp.parent.mkdir(exist_ok=True)
        sp.write_text(json.dumps({"permissions": {"allow": ["Bash(ls*)"], "deny": OLD_RULES + [MINE]}}, indent=2))
        settings = self.init()
        deny = settings["permissions"]["deny"]
        self.assertNotIn("Bash(*stip.py approve*)", deny)
        self.assertNotIn("Bash(*stip.py reject*)", deny)
        for rule in OLD_RULES:
            if "approve" not in rule and "reject" not in rule:
                self.assertIn(rule, deny)
        self.assertIn(MINE, deny)
        self.assertEqual(settings["permissions"]["allow"], ["Bash(ls*)"])

    def test_ac3_builders_get_deny_rules_for_the_human_commands(self) -> None:
        tmp = Path(self.tmp.name)
        bin_dir = tmp / "bin"
        bin_dir.mkdir()
        fake = bin_dir / "claude"
        fake.write_text(FAKE_CLAUDE)
        fake.chmod(0o755)
        log = tmp / "claude.jsonl"
        self.lab.env.update(PATH=f"{bin_dir}{os.pathsep}{self.lab.env['PATH']}", FAKE_CLAUDE_LOG=str(log))
        cfg_path = self.lab.root / ".stip" / "config.json"
        cfg = json.loads(cfg_path.read_text())
        cfg["agents"] = {"builder": ["claude", "-p"], "reviewer": ["claude", "-p"]}
        cfg_path.write_text(json.dumps(cfg, indent=2))
        self.lab.git("add", "-A")
        self.lab.git("commit", "-q", "-m", "chore: fake claude agents")
        self.lab.spec("alpha", max_attempts=1)
        self.lab.stip("run", check=False)
        self.assertTrue(log.exists(), "the engine never started the claude agent")
        argv = json.loads(log.read_text().splitlines()[0])
        self.assertIn("--settings", argv)
        settings = json.loads(argv[argv.index("--settings") + 1])
        self.assertIn("claudeMdExcludes", settings)
        deny = settings.get("permissions", {}).get("deny", [])
        for word in ("approve", "answer", "reject", "accept"):
            self.assertTrue(rules_for(deny, word), f"builders may run {word}: {deny}")
        self.assertTrue([r for r in deny if "gh pr merge" in r], deny)

    def test_ac4_agents_still_cannot_approve_or_reject(self) -> None:
        self.lab.spec("alpha", approve=False)
        agent = {**self.lab.env, "STIP_AGENT": "builder"}
        p = self.lab.stip("approve", "alpha", "--said", "je valide alpha", check=False, env=agent)
        self.assertNotEqual(p.returncode, 0, p.stdout)
        self.lab.stip("approve", "alpha")
        p = self.lab.stip("reject", "alpha", "not this way", "--said", "non", check=False, env=agent)
        self.assertNotEqual(p.returncode, 0, p.stdout)
        self.assertEqual(self.lab.state("alpha")["status"], "approved")

    def test_ac5_the_human_words_are_kept_in_the_history(self) -> None:
        self.lab.spec("alpha", approve=False)
        self.lab.stip("approve", "alpha", "--said", "je valide alpha")
        approved = [h for h in self.history("alpha") if h.get("event") == "approved"]
        self.assertEqual(approved[-1].get("said"), "je valide alpha", approved)
        self.lab.stip("reject", "alpha", "the scope is too wide", "--said", "non, trop large")
        rejected = [h for h in self.history("alpha") if h.get("event") == "rejected"]
        self.assertEqual(rejected[-1].get("said"), "non, trop large", rejected)
        self.lab.spec("beta")
        plain = [h for h in self.history("beta") if h.get("event") == "approved"]
        self.assertTrue(plain and "said" not in plain[-1], plain)

    def test_ac6_the_skills_say_when_the_agent_may_approve(self) -> None:
        define = (ROOT / "skills" / "stip-define" / "SKILL.md").read_text()
        build = (ROOT / "skills" / "stip-build" / "SKILL.md").read_text()
        self.assertNotIn("never yours", define)
        self.assertRegex(define, r"stip\.py approve <id> --said")
        self.assertRegex(build, r"stip\.py reject <id> .*--said")
        never = [line for line in build.splitlines() if re.search(r"\bNever\b", line)]
        self.assertTrue(any("`answer`" in x and "`accept`" in x and "`gh pr merge`" in x for x in never), never)
        self.assertFalse(any("`approve`" in x for x in never), never)

    def test_ac7_the_docs_explain_approving_in_the_chat(self) -> None:
        doc = (ROOT / "docs" / "stip3.md").read_text()
        self.assertIn("--said", doc)
        self.assertRegex(doc, r"(?i)in the chat")


if __name__ == "__main__":
    unittest.main()
