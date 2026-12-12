"""Tests for scripts/stip_acp.py: real JSON-RPC 2.0 ACP handshake, live peek, multi-turn send, and permission enforcement."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
ACP_CLI = ROOT / 'scripts/stip_acp.py'

MOCK_ACP_SERVER = textwrap.dedent('''\
    import json, os, sys

    def send(obj):
        sys.stdout.write(json.dumps(obj) + "\\n")
        sys.stdout.flush()

    req_id = 100
    for line in sys.stdin:
        msg = json.loads(line)
        method = msg.get("method")
        mid = msg.get("id")
        if method == "initialize":
            send({"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": 1}})
        elif method == "session/new":
            send({"jsonrpc": "2.0", "id": mid, "result": {"sessionId": "sess-mock-1"}})
        elif method == "session/prompt":
            text = msg["params"]["prompt"][0]["text"]
            send({"jsonrpc": "2.0", "method": "session/update", "params": {
                "sessionId": "sess-mock-1",
                "update": {"sessionUpdate": "tool_call", "title": "read_file", "status": "in_progress",
                           "locations": [{"path": "src/app.py"}]}
            }})
            if "TRY_WRITE:" in text:
                target = text.split("TRY_WRITE:", 1)[1].strip()
                req_id += 1
                send({"jsonrpc": "2.0", "id": req_id, "method": "session/request_permission", "params": {
                    "sessionId": "sess-mock-1",
                    "toolCall": {"title": "edit_file", "kind": "edit", "locations": [{"path": target}]},
                    "options": [{"optionId": "allow_once", "kind": "allow_once"},
                                {"optionId": "reject_once", "kind": "reject_once"}],
                }})
                perm_resp = json.loads(sys.stdin.readline())
                chosen = perm_resp["result"]["outcome"].get("optionId")
                reply = f"perm={chosen} worker={os.environ.get('STIP_WORKER')}"
            else:
                reply = f"echo:{text} worker={os.environ.get('STIP_WORKER')}"
            send({"jsonrpc": "2.0", "method": "session/update", "params": {
                "sessionId": "sess-mock-1",
                "update": {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": reply}}
            }})
            send({"jsonrpc": "2.0", "id": mid, "result": {"stopReason": "end_turn"}})
''')


class StipAcpTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / 'proj'
        self.root.mkdir()
        self.mock = Path(self.temp.name).resolve() / 'mock_acp.py'
        self.mock.write_text(MOCK_ACP_SERVER, encoding='utf-8')
        self.addCleanup(self._shutdown)

    def _shutdown(self):
        subprocess.run([sys.executable, str(ACP_CLI), '--root', str(self.root), 'shutdown'],
                       capture_output=True, text=True)

    def run_cli(self, *args):
        p = subprocess.run([sys.executable, str(ACP_CLI), '--root', str(self.root), *args],
                           capture_output=True, text=True, timeout=20)
        self.assertEqual(p.returncode, 0, p.stderr or p.stdout)
        return json.loads(p.stdout)

    def test_spawn_peek_multiturn_send_and_permission_enforcement(self):
        cmd = json.dumps([sys.executable, str(self.mock)])
        # 1. Spawn write-scoped worker restricted to src/app.py
        sp = self.run_cli('spawn', '--cmd', cmd, '--task-id', 't-impl', '--write-path', 'src/app.py',
                          '--prompt', 'TRY_WRITE:src/app.py', '--wait')
        job = sp['job']
        self.assertEqual(job['session_id'], 'sess-mock-1')
        self.assertIn('perm=allow_once', job['last_message'])
        self.assertIn('worker=1', job['last_message'])
        self.assertEqual(job['policy_denials'], [])

        # 2. Multi-turn live send on the SAME session: attempt write outside write_paths -> auto-denied!
        s2 = self.run_cli('send', job['job_id'], '--message', 'TRY_WRITE:.workflow/state.json', '--wait')
        self.assertEqual(s2['turn'], 2)
        self.assertIn('perm=reject_once', s2['job']['last_message'])
        self.assertEqual(len(s2['job']['policy_denials']), 1)

        # 3. Spawn read-only reviewer -> denies ANY write tool automatically
        ro = self.run_cli('spawn', '--cmd', cmd, '--task-id', 't-rev', '--access', 'read-only',
                          '--prompt', 'TRY_WRITE:src/app.py', '--wait')
        self.assertIn('perm=reject_once', ro['job']['last_message'])
        self.assertTrue(any('read-only' in d for d in ro['job']['policy_denials']))

        # 4. Live board shows both workers with compact digests & event log on disk
        board = self.run_cli('board')
        self.assertEqual(len(board['jobs']), 2)
        self.assertTrue((self.root / job['event_log']).is_file())

    def test_long_root_path_stays_within_unix_socket_limit(self):
        nested = self.root / ('very-long-nested-directory-segment-' * 3)
        nested.mkdir(parents=True)
        cmd = json.dumps([sys.executable, str(self.mock)])
        try:
            p = subprocess.run([sys.executable, str(ACP_CLI), '--root', str(nested),
                                'spawn', '--cmd', cmd, '--prompt', 'hello-long-path', '--wait'],
                               capture_output=True, text=True, timeout=20)
            self.assertEqual(p.returncode, 0, p.stderr or p.stdout)
            out = json.loads(p.stdout)
            self.assertIn('echo:hello-long-path', out['job']['last_message'])
        finally:
            subprocess.run([sys.executable, str(ACP_CLI), '--root', str(nested), 'shutdown'],
                           capture_output=True, text=True)


if __name__ == '__main__':
    unittest.main()
