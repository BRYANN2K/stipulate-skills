"""Unit tests for the event stream: the append, its lock, and `stip.py events` on awkward files."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import ENGINE, Lab  # noqa: E402

spec = importlib.util.spec_from_file_location("stip_engine_events", ENGINE)
stip = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stip)

WRITER = """
import importlib.util, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("stip_engine", sys.argv[1])
stip = importlib.util.module_from_spec(spec); spec.loader.exec_module(stip)
for i in range(int(sys.argv[3])):
    stip.append_event(Path(sys.argv[2]), None, "spec", id=sys.argv[4], event=f"e{i}", status="building")
"""


class AppendTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "events.ndjson"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def lines(self) -> list[dict]:
        return [json.loads(x) for x in self.path.read_text().splitlines()]

    def test_several_processes_keep_seq_consecutive(self):
        procs = [subprocess.Popen([sys.executable, "-c", WRITER, str(ENGINE), str(self.path), "60", f"p{k}"])
                 for k in range(4)]
        for p in procs:
            self.assertEqual(p.wait(timeout=60), 0)
        events = self.lines()
        self.assertEqual([e["seq"] for e in events], list(range(240)))
        for k in range(4):  # each writer's own lines stay in its order
            self.assertEqual([e["event"] for e in events if e["id"] == f"p{k}"], [f"e{i}" for i in range(60)])

    def test_seq_is_found_past_a_long_tail_of_garbage(self):
        stip.append_event(self.path, None, "spec", id="a", event="x" * 20_000, status="approved")
        stip.append_event(self.path, None, "spec", id="a", event="second", status="approved")
        with self.path.open("ab") as f:
            f.write(b"not json\n" * 3000 + b"\xff\xfe torn")
        e = stip.append_event(self.path, "r1", "run", status="start")
        self.assertEqual((e["seq"], e["run_id"]), (2, "r1"))
        self.assertEqual(json.loads(self.path.read_bytes().splitlines()[-1]), e)

    def test_a_file_without_a_valid_line_starts_at_zero(self):
        self.path.write_text('[1, 2]\n{"seq": true}\n{"seq": "7"}\n')
        self.assertEqual(stip.append_event(self.path, None, "run", status="start")["seq"], 0)


class CommandTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.lab = Lab(Path(self._tmp.name))
        self.path = self.lab.root / ".stip/state/events.ndjson"
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_a_run_that_fails_still_writes_its_end(self):
        (self.lab.root / ".stip/state/broken.json").write_text("{")
        p = self.lab.stip("run", check=False)
        self.assertNotEqual(p.returncode, 0)
        events = [json.loads(x) for x in self.path.read_text().splitlines()]
        self.assertEqual([(e["type"], e["status"]) for e in events], [("run", "start"), ("run", "end")])
        self.assertTrue(events[0]["run_id"] and events[0]["run_id"] == events[1]["run_id"])

    def test_a_dry_run_writes_nothing(self):
        self.lab.stip("run", "--dry-run")
        self.assertFalse(self.path.exists())

    def test_events_skips_what_is_not_an_event_and_keeps_non_ascii(self):
        stip.append_event(self.path, None, "spec", id="alpha", event="répondu ✓", status="resume")
        with self.path.open("ab") as f:
            f.write(b'\xff\xfe\n\n[1]\n"text"\n')
        stip.append_event(self.path, "r1", "run", status="start")
        out = [json.loads(x) for x in self.lab.stip("events").stdout.splitlines()]
        self.assertEqual([(e["type"], e["seq"]) for e in out], [("spec", 0), ("run", 1)])
        self.assertEqual(out[0]["event"], "répondu ✓")
        self.assertEqual([e["seq"] for e in map(json.loads, self.lab.stip("events", "--id", "alpha").stdout.splitlines())], [0])
        self.assertEqual(self.lab.stip("events", "--since", "1").stdout, "")


if __name__ == "__main__":
    unittest.main()
