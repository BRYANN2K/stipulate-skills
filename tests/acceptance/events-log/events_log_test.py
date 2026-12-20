"""Acceptance tests for events-log: .stip/state/events.ndjson and `stip.py events`."""
import json
import queue
import subprocess
import sys
import tempfile
import threading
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


RFC3339 = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$"


def stream(lab: Lab) -> list[dict]:
    p = lab.root / ".stip/state/events.ndjson"
    out = []
    for line in (p.read_text().splitlines() if p.exists() else []):
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def printed(p: subprocess.CompletedProcess) -> list[dict]:
    return [json.loads(x) for x in p.stdout.splitlines() if x.strip()]


class EventsLogTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.lab = Lab(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_ac1_each_save_appends_one_line_matching_the_history(self):
        lab = self.lab
        lab.spec("alpha")
        lab.plan(alpha=["wrong", "right"])
        lab.stip("run")
        mine = [e for e in stream(lab) if e.get("type") == "spec" and e.get("id") == "alpha"]
        history = lab.state("alpha")["history"]
        self.assertEqual([e["event"] for e in mine], [h["event"] for h in history])
        for e in mine:
            self.assertEqual(e["schema_version"], "1")
            self.assertIsInstance(e["seq"], int)
            self.assertRegex(e["ts"], RFC3339)
            self.assertIn("run_id", e)
            self.assertIn("status", e)
        self.assertEqual(mine[0]["status"], "approved")
        self.assertEqual(mine[-1]["status"], lab.state("alpha")["status"])

    def test_ac2_a_run_is_framed_and_its_lines_carry_its_id(self):
        lab = self.lab
        lab.spec("alpha")
        before = stream(lab)
        self.assertIsNone(before[-1]["run_id"], "approve runs outside a run")
        lab.plan(alpha=["right"])
        lab.stip("run")
        run = stream(lab)[len(before):]
        self.assertEqual((run[0]["type"], run[0]["status"]), ("run", "start"))
        self.assertEqual((run[-1]["type"], run[-1]["status"]), ("run", "end"))
        rid = run[0]["run_id"]
        self.assertTrue(isinstance(rid, str) and rid)
        self.assertEqual({e["run_id"] for e in run}, {rid})
        self.assertTrue(any(e.get("type") == "spec" and e.get("id") == "alpha" for e in run[1:-1]))
        lab.spec("beta")
        self.assertIsNone(stream(lab)[-1]["run_id"])

    def test_ac3_parallel_builds_keep_lines_valid_and_seq_consecutive(self):
        lab = self.lab
        for sid in ("alpha", "beta", "gamma"):
            lab.spec(sid)
        lab.plan(alpha=["right"], beta=["wrong", "right"], gamma=["right"])
        lab.stip("run")
        lines = (lab.root / ".stip/state/events.ndjson").read_text().splitlines()
        self.assertGreater(len(lines), 9)
        events = [json.loads(x) for x in lines]
        self.assertEqual([e["seq"] for e in events], list(range(len(events))))
        ids = {e.get("id") for e in events if e["type"] == "spec"}
        self.assertTrue({"alpha", "beta", "gamma"} <= ids)

    def test_ac4_events_prints_filters_by_id_and_by_seq(self):
        lab = self.lab
        lab.spec("alpha")
        lab.spec("beta")
        lab.plan(alpha=["right"], beta=["right"])
        lab.stip("run")
        everything = stream(lab)
        self.assertEqual(printed(lab.stip("events")), everything)
        only = printed(lab.stip("events", "--id", "beta"))
        self.assertTrue(only)
        self.assertEqual(only, [e for e in everything if e.get("type") == "spec" and e.get("id") == "beta"])
        cursor = everything[len(everything) // 2]["seq"]
        later = printed(lab.stip("events", "--since", str(cursor)))
        self.assertEqual(later, [e for e in everything if e["seq"] > cursor])
        self.assertEqual(printed(lab.stip("events", "--since", "-1")), everything)

    def test_ac5_follow_prints_new_lines_without_exiting(self):
        lab = self.lab
        lab.spec("alpha")
        p = subprocess.Popen([sys.executable, str(lab.root / ".stip/stip.py"), "events", "--follow"],
                             cwd=lab.root, env=lab.env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        lines: queue.Queue = queue.Queue()
        threading.Thread(target=lambda: [lines.put(x) for x in p.stdout], daemon=True).start()

        def next_event(timeout: float):
            deadline = time.time() + timeout
            while time.time() < deadline:
                try:
                    line = lines.get(timeout=0.2)
                except queue.Empty:
                    continue
                if line.strip():
                    return json.loads(line)
            return None
        try:
            first = next_event(10)
            self.assertIsNotNone(first, "events --follow printed nothing")
            self.assertEqual(first["id"], "alpha")
            lab.spec("beta")
            got = next_event(10)
            self.assertIsNotNone(got, "no new line within 10 seconds")
            self.assertEqual((got["type"], got["id"], got["event"]), ("spec", "beta", "approved"))
            self.assertIsNone(p.poll(), "events --follow exited")
        finally:
            p.kill()
            p.wait()

    def test_ac6_a_torn_line_is_skipped_and_the_next_event_is_whole(self):
        lab = self.lab
        lab.spec("alpha")
        path = lab.root / ".stip/state/events.ndjson"
        last = stream(lab)[-1]["seq"]
        with path.open("a") as f:
            f.write('{"schema_version": "1", "type": "spec", "seq": 99, "ev')
        lab.spec("beta")
        out = printed(lab.stip("events"))
        self.assertEqual([e["id"] for e in out], ["alpha", "beta"])
        tail = json.loads(path.read_text().splitlines()[-1])
        self.assertEqual((tail["id"], tail["seq"]), ("beta", last + 1))

    def test_ac7_no_events_file_prints_nothing(self):
        path = self.lab.root / ".stip/state/events.ndjson"
        if path.exists():
            path.unlink()
        p = self.lab.stip("events")
        self.assertEqual((p.returncode, p.stdout.strip()), (0, ""))


class EventsDocsTest(unittest.TestCase):
    def test_ac8_the_stream_is_documented_for_tools_and_bots(self):
        text = (ROOT / "docs" / "stip3.md").read_text()
        self.assertIn("## For tools and bots", text)
        section = text.split("## For tools and bots", 1)[1].split("\n## ", 1)[0]
        for needle in ("events.ndjson", "schema_version", "seq", "run_id", "stip.py events", "--follow", "--id", "--since"):
            self.assertIn(needle, section, needle)


if __name__ == "__main__":
    unittest.main()
