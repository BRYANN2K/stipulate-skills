"""Acceptance tests for tokens: each agent step's tokens, per spec and in total, in status --json and status."""
import json
import re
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
from test_stip3_engine import FAKE, Lab  # noqa: E402

# Runs the usual fake agent, then adds the usage of FAKE_USAGE_<role> (JSON) to its result line.
WRAPPER = """import json, os, subprocess, sys
p = subprocess.run([sys.executable, {fake!r}, *sys.argv[1:]], input=sys.stdin.read(), capture_output=True, text=True)
usage = json.loads(os.environ.get("FAKE_USAGE_" + sys.argv[1], "null"))
lines = []
for line in p.stdout.splitlines():
    try:
        d = json.loads(line)
    except ValueError:
        lines.append(line)
        continue
    if isinstance(d, dict) and "result" in d and usage is not None:
        d["usage"] = usage
    lines.append(json.dumps(d))
sys.stdout.write("\\n".join(lines) + "\\n")
sys.stderr.write(p.stderr)
sys.exit(p.returncode)
"""


def usage(inp: int, created: int, out: int, read: int) -> str:
    return json.dumps({"input_tokens": inp, "cache_creation_input_tokens": created,
                       "output_tokens": out, "cache_read_input_tokens": read})


class TokensTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def lab(self, builder: str | None = None, reviewer: str | None = None) -> Lab:
        wrapper = self.tmp / "usage_agent.py"
        wrapper.write_text(WRAPPER.format(fake=str(FAKE)))
        lab = Lab(self.tmp, agents={"builder": [sys.executable, str(wrapper), "builder"],
                                    "reviewer": [sys.executable, str(wrapper), "reviewer"]})
        if builder:
            lab.env["FAKE_USAGE_builder"] = builder
        if reviewer:
            lab.env["FAKE_USAGE_reviewer"] = reviewer
        return lab

    @staticmethod
    def status(lab: Lab) -> dict:
        return json.loads(lab.stip("status", "--json").stdout)

    def spec_view(self, lab: Lab, sid: str) -> dict:
        return next(s for s in self.status(lab)["specs"] if s["id"] == sid)

    def test_ac1_a_step_records_its_tokens_from_the_agents_usage(self):
        lab = self.lab(builder=usage(1000, 500, 250, 4000))
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        meta = json.loads((lab.root / ".stip/state/alpha/steps/01-build-1/meta.json").read_text())
        self.assertEqual(meta.get("tokens"), {"in": 1500, "out": 250, "cache": 4000}, meta)

    def test_ac2_a_spec_adds_up_its_steps_tokens(self):
        lab = self.lab(builder=usage(1000, 500, 250, 4000), reviewer=usage(400, 100, 50, 1000))
        lab.spec("alpha")
        lab.plan(alpha=["wrong", "right"])
        lab.stip("run")
        want = {"in": 3500, "out": 550, "cache": 9000}
        self.assertEqual(lab.state("alpha").get("tokens"), want)
        self.assertEqual(self.spec_view(lab, "alpha").get("tokens"), want)

    def test_ac3_the_total_covers_every_spec(self):
        lab = self.lab(builder=usage(1000, 0, 200, 3000), reviewer=usage(100, 0, 10, 0))
        lab.spec("alpha")
        lab.spec("beta")
        lab.plan(alpha=["right"], beta=["wrong", "right"])
        lab.stip("run")
        model = self.status(lab)
        self.assertIn("tokens", model, "no total tokens at the top of status --json")
        specs = {s["id"]: s["tokens"] for s in model["specs"]}
        total = {k: specs["alpha"][k] + specs["beta"][k] for k in ("in", "out", "cache")}
        self.assertEqual(model["tokens"], total)
        self.assertEqual(model["tokens"], {"in": 3200, "out": 620, "cache": 9000})

    def test_ac4_no_usage_counts_as_zero(self):
        lab = Lab(self.tmp)
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        lab.spec("beta")  # approved, never run
        self.assertEqual(lab.state("alpha")["status"], "pr")
        zero = {"in": 0, "out": 0, "cache": 0}
        self.assertEqual(self.spec_view(lab, "alpha").get("tokens"), zero)
        self.assertEqual(self.spec_view(lab, "beta").get("tokens"), zero)
        self.assertEqual(self.status(lab).get("tokens"), zero)

    def test_ac5_the_text_status_shows_the_total_tokens(self):
        lab = self.lab(builder=usage(2_000_000, 410_000, 186_000, 1_100_000))
        lab.spec("alpha")
        lab.plan(alpha=["right"])
        lab.stip("run")
        last = lab.stip("status").stdout.strip().splitlines()[-1]
        self.assertIn("$", last, last)
        self.assertIn("tokens 2.41M in · 186k out · 1.1M cache", last)
        self.assertLess(last.index("$"), last.index("tokens"), "the tokens come after the cost")

    def test_ac6_the_docs_explain_the_tokens(self):
        doc = (ROOT / "docs" / "stip3.md").read_text()
        section = doc.split("## For tools and bots", 1)[1].split("\n## ", 1)[0]
        self.assertIn("`tokens`", section)
        for word in ("cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens"):
            self.assertIn(word, section)
        self.assertTrue(re.search(r"`in`.*`out`.*`cache`", section, re.S), "in, out and cache are not explained")


if __name__ == "__main__":
    unittest.main()
