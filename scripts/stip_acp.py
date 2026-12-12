#!/usr/bin/env python3
"""Host-neutral ACP (Agent Client Protocol) live multi-agent broker for Stip.

Zero third-party dependencies (Python 3.10+ stdlib only). Keeps ACP JSON-RPC 2.0
stdio worker sessions alive behind a local Unix-domain socket so any orchestrator
agent (Claude Code, Codex, Devin, Orca, Gemini, CI) can:
  - spawn isolated ACP workers (devin acp, opencode acp, or any --cmd ACP server)
  - peek live progress in ~100-200 tokens (raw stream logged to disk, never floods context)
  - send mid-flight follow-up messages on the same live ACP sessionId
  - enforce Stip write_paths and access=read-only in real time on session/request_permission
  - cancel or stop workers cleanly

Commands:
    python3 scripts/stip_acp.py --root <repo> spawn --agent devin --prompt "..."
    python3 scripts/stip_acp.py --root <repo> peek <job_id>
    python3 scripts/stip_acp.py --root <repo> send <job_id> --message "..." [--wait]
    python3 scripts/stip_acp.py --root <repo> wait <job_id> [--timeout 120]
    python3 scripts/stip_acp.py --root <repo> board
    python3 scripts/stip_acp.py --root <repo> cancel <job_id>
    python3 scripts/stip_acp.py --root <repo> stop <job_id>
    python3 scripts/stip_acp.py --root <repo> shutdown
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid

PROTOCOL_VERSION = 1
WRITE_TOOL_HINTS = ('write', 'edit', 'patch', 'create', 'delete', 'remove', 'move', 'rename', 'bash', 'shell', 'exec', 'terminal')


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def socket_path(root: Path) -> Path:
    preferred = root / '.workflow/.runtime/acp/broker.sock'
    if len(os.fsencode(str(preferred))) < 96:
        return preferred
    # macOS sun_path is capped at 104 bytes; fall back to a short deterministic temp socket.
    digest = hashlib.sha256(os.fsencode(str(root.resolve()))).hexdigest()[:16]
    for base in (Path(tempfile.gettempdir()), Path('/tmp')):
        candidate = base / f'stip-acp-{digest}.sock'
        if base.is_dir() and len(os.fsencode(str(candidate))) < 96:
            return candidate
    return Path(f'/tmp/stip-acp-{digest}.sock')


def events_dir(root: Path) -> Path:
    return root / '.workflow/.runtime/acp/events'


def _path_allowed(candidate: str, cwd: Path, write_paths: list[str]) -> bool:
    """Check whether `candidate` stays inside `cwd`, outside `.workflow/`, and inside `write_paths` (if set)."""
    if not candidate:
        return True
    try:
        p = Path(candidate)
        resolved = p.resolve() if p.is_absolute() else (cwd / p).resolve()
        rel = resolved.relative_to(cwd.resolve()).as_posix()
    except ValueError:
        return False
    if rel == '.workflow' or rel.startswith('.workflow/') or rel == '.git' or rel.startswith('.git/'):
        return False
    if not write_paths:
        return True
    for wp in write_paths:
        w = wp.rstrip('/')
        if rel == w or rel.startswith(w + '/'):
            return True
    return False


def _extract_permission_paths(params: dict) -> list[str]:
    paths = []
    tc = params.get('toolCall') or {}
    for loc in tc.get('locations') or []:
        if isinstance(loc, dict) and isinstance(loc.get('path'), str):
            paths.append(loc['path'])
    raw = tc.get('rawInput') or {}
    if isinstance(raw, dict):
        for key in ('path', 'file_path', 'filePath', 'target_file', 'filename'):
            if isinstance(raw.get(key), str):
                paths.append(raw[key])
    return paths


def _is_write_permission(params: dict) -> bool:
    tc = params.get('toolCall') or {}
    kind = str(tc.get('kind') or '').lower()
    title = str(tc.get('title') or '').lower()
    if kind in ('edit', 'delete', 'move', 'execute'):
        return True
    return any(h in title for h in WRITE_TOOL_HINTS)


def _pick_option(options: list[dict], allow: bool) -> dict | None:
    wanted = ('allow_once', 'allow_always', 'allow') if allow else ('reject_once', 'reject_always', 'reject', 'deny')
    for pref in wanted:
        for opt in options:
            if str(opt.get('kind', '')).lower() == pref or str(opt.get('optionId', '')).lower() == pref:
                return opt
    return options[0] if (allow and options) else (options[-1] if options else None)


class AcpJob:
    """One live ACP worker process speaking JSON-RPC 2.0 over stdio."""

    def __init__(self, job_id: str, root: Path, cwd: Path, argv: list[str], env: dict[str, str],
                 task_id: str | None, access: str, write_paths: list[str], temp_home: Path | None):
        self.job_id = job_id
        self.root = root
        self.cwd = cwd
        self.argv = argv
        self.task_id = task_id
        self.access = access
        self.write_paths = write_paths
        self.temp_home = temp_home
        self.created_at = utc_now()
        self.started_mono = time.monotonic()

        self.lock = threading.Lock()
        self.turn_done = threading.Event()
        self.turn_done.set()
        self.rpc_waiters: dict[int, tuple[threading.Event, list]] = {}
        self.next_id = 1

        self.status = 'starting'
        self.session_id: str | None = None
        self.turn = 0
        self.active_tool: str | None = None
        self.recent_tools: list[str] = []
        self.touched_files: list[str] = []
        self.policy_denials: list[str] = []
        self.current_text: list[str] = []
        self.last_message = ''
        self.error: str | None = None
        self.event_count = 0

        events_dir(root).mkdir(parents=True, exist_ok=True)
        self.event_log = events_dir(root) / f'{job_id}.jsonl'

        self.proc = subprocess.Popen(
            argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            cwd=str(cwd), env=env, text=True, bufsize=1,
        )
        self._reader = threading.Thread(target=self._read_stdout, daemon=True)
        self._err_reader = threading.Thread(target=self._read_stderr, daemon=True)
        self._reader.start()
        self._err_reader.start()

    def _log_event(self, kind: str, payload: dict) -> None:
        self.event_count += 1
        line = json.dumps({'ts': utc_now(), 'kind': kind, 'data': payload}, ensure_ascii=False)
        with self.event_log.open('a', encoding='utf-8') as fh:
            fh.write(line + '\n')

    def _send_raw(self, obj: dict) -> None:
        if self.proc.stdin and self.proc.poll() is None:
            self.proc.stdin.write(json.dumps(obj, ensure_ascii=False) + '\n')
            self.proc.stdin.flush()

    def _rpc(self, method: str, params: dict, timeout: float = 60.0) -> dict:
        ev = threading.Event()
        box: list = []
        with self.lock:
            rid = self.next_id
            self.next_id += 1
            self.rpc_waiters[rid] = (ev, box)
        self._send_raw({'jsonrpc': '2.0', 'id': rid, 'method': method, 'params': params})
        if not ev.wait(timeout):
            with self.lock:
                self.rpc_waiters.pop(rid, None)
            raise TimeoutError(f'ACP RPC timeout on {method} after {timeout}s')
        resp = box[0]
        if 'error' in resp:
            raise RuntimeError(f"ACP error on {method}: {resp['error']}")
        return resp.get('result') or {}

    def initialize(self) -> None:
        self._rpc('initialize', {
            'protocolVersion': PROTOCOL_VERSION,
            'clientCapabilities': {},
            'clientInfo': {'name': 'stip-acp', 'version': '0.1.0'},
        }, timeout=30.0)
        res = self._rpc('session/new', {'cwd': str(self.cwd), 'mcpServers': []}, timeout=30.0)
        with self.lock:
            self.session_id = res.get('sessionId')
            self.status = 'idle'
        self._log_event('session_ready', {'session_id': self.session_id})

    def send_prompt(self, text: str) -> int:
        with self.lock:
            if self.status in ('stopped', 'failed'):
                raise RuntimeError(f'Job {self.job_id} is {self.status}')
            if not self.turn_done.is_set():
                raise RuntimeError(f'Job {self.job_id} is already running a turn; wait or cancel first.')
            self.turn += 1
            turn_num = self.turn
            self.status = 'running'
            self.current_text = []
            self.active_tool = None
            self.turn_done.clear()
        self._log_event('prompt_sent', {'turn': turn_num, 'chars': len(text)})

        def worker():
            try:
                res = self._rpc('session/prompt', {
                    'sessionId': self.session_id,
                    'prompt': [{'type': 'text', 'text': text}],
                }, timeout=600.0)
                with self.lock:
                    self.last_message = ''.join(self.current_text).strip() or str(res.get('stopReason', ''))
                    self.active_tool = None
                    if self.status == 'running':
                        self.status = 'idle'
                self._log_event('turn_complete', {'turn': turn_num, 'stopReason': res.get('stopReason')})
            except Exception as exc:
                with self.lock:
                    self.error = str(exc)
                    self.active_tool = None
                    if self.status != 'stopped':
                        self.status = 'failed'
                self._log_event('turn_error', {'turn': turn_num, 'error': str(exc)})
            finally:
                self.turn_done.set()

        threading.Thread(target=worker, daemon=True).start()
        return turn_num

    def cancel_turn(self) -> None:
        if self.session_id:
            self._send_raw({'jsonrpc': '2.0', 'method': 'session/cancel', 'params': {'sessionId': self.session_id}})
            self._log_event('cancel_sent', {'session_id': self.session_id})

    def stop(self) -> None:
        with self.lock:
            self.status = 'stopped'
            self.active_tool = None
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.turn_done.set()
        if self.temp_home and self.temp_home.exists():
            shutil.rmtree(self.temp_home, ignore_errors=True)
        self._log_event('stopped', {})

    def _handle_permission(self, rid, params: dict) -> None:
        options = params.get('options') or []
        is_write = _is_write_permission(params)
        paths = _extract_permission_paths(params)
        allow = True
        deny_reason = None
        if self.access == 'read-only' and is_write:
            allow = False
            deny_reason = f"read-only role denied write tool: {(params.get('toolCall') or {}).get('title', 'write')}"
        elif is_write and paths:
            bad = [p for p in paths if not _path_allowed(p, self.cwd, self.write_paths)]
            if bad:
                allow = False
                deny_reason = f'write outside write_paths denied: {", ".join(bad)}'
        chosen = _pick_option(options, allow)
        if allow and chosen:
            outcome = {'outcome': 'selected', 'optionId': chosen['optionId']}
        elif chosen:
            outcome = {'outcome': 'selected', 'optionId': chosen['optionId']}
        else:
            outcome = {'outcome': 'cancelled'}
        self._send_raw({'jsonrpc': '2.0', 'id': rid, 'result': {'outcome': outcome}})
        if deny_reason:
            with self.lock:
                self.policy_denials.append(deny_reason)
        self._log_event('permission', {'allow': allow, 'reason': deny_reason, 'paths': paths})

    def _handle_update(self, params: dict) -> None:
        upd = params.get('update') or {}
        utype = upd.get('sessionUpdate') or upd.get('type') or ''
        self._log_event('update', {'type': utype, 'title': upd.get('title'), 'status': upd.get('status')})
        with self.lock:
            if utype == 'agent_message_chunk':
                content = upd.get('content')
                if isinstance(content, dict) and isinstance(content.get('text'), str):
                    self.current_text.append(content['text'])
                elif isinstance(content, str):
                    self.current_text.append(content)
            elif utype in ('tool_call', 'tool_call_update'):
                title = str(upd.get('title') or upd.get('kind') or 'tool')
                status = str(upd.get('status') or '')
                if status in ('completed', 'failed'):
                    if self.active_tool == title:
                        self.active_tool = None
                else:
                    self.active_tool = title
                label = f'{title}:{status}' if status else title
                if not self.recent_tools or self.recent_tools[-1] != label:
                    self.recent_tools.append(label)
                    self.recent_tools = self.recent_tools[-6:]
                for loc in upd.get('locations') or []:
                    if isinstance(loc, dict) and isinstance(loc.get('path'), str):
                        p = loc['path']
                        if p not in self.touched_files:
                            self.touched_files.append(p)

    def _read_stdout(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            if 'id' in msg and ('result' in msg or 'error' in msg):
                with self.lock:
                    waiter = self.rpc_waiters.pop(msg['id'], None)
                if waiter:
                    ev, box = waiter
                    box.append(msg)
                    ev.set()
            elif msg.get('method') == 'session/request_permission' and 'id' in msg:
                self._handle_permission(msg['id'], msg.get('params') or {})
            elif msg.get('method') == 'session/update':
                self._handle_update(msg.get('params') or {})
        # EOF: unblock any waiters
        with self.lock:
            for ev, box in self.rpc_waiters.values():
                box.append({'error': 'ACP process exited'})
                ev.set()
            self.rpc_waiters.clear()
            if self.status == 'running':
                self.status = 'failed'
                self.error = self.error or 'ACP process exited unexpectedly'
        self.turn_done.set()

    def _read_stderr(self) -> None:
        assert self.proc.stderr is not None
        for _ in self.proc.stderr:
            pass

    def digest(self) -> dict:
        """Compact ~100-200 token live summary for an orchestrator agent."""
        with self.lock:
            live_msg = ''.join(self.current_text).strip() or self.last_message
            excerpt = live_msg[-600:] if len(live_msg) > 600 else live_msg
            return {
                'job_id': self.job_id,
                'task_id': self.task_id,
                'session_id': self.session_id,
                'status': self.status,
                'access': self.access,
                'write_paths': self.write_paths,
                'turn': self.turn,
                'elapsed_s': round(time.monotonic() - self.started_mono, 1),
                'active_tool': self.active_tool,
                'recent_tools': list(self.recent_tools),
                'touched_files': list(self.touched_files[-12:]),
                'policy_denials': list(self.policy_denials),
                'events_logged': self.event_count,
                'event_log': str(self.event_log.relative_to(self.root)),
                'last_message': excerpt,
                'error': self.error,
            }


def _build_agent_cmd(agent: str, model: str | None, access: str, custom_cmd: list[str] | None) -> tuple[list[str], dict[str, str], Path | None]:
    env = dict(os.environ)
    env['STIP_WORKER'] = '1'
    temp_home: Path | None = None
    if custom_cmd:
        return custom_cmd, env, None
    if agent == 'devin':
        temp_home = Path(tempfile.mkdtemp(prefix='stip-acp-home-'))
        cred = Path.home() / '.local/share/devin/credentials.toml'
        if cred.is_file():
            dst = temp_home / '.local/share/devin/credentials.toml'
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.symlink_to(cred)
        env['HOME'] = str(temp_home)
        argv = ['devin', 'acp', '--process-model', 'in-process', '--model', model or 'swe-2-1-medium']
        if access == 'read-only':
            argv += ['--agent-type', 'review']
        return argv, env, temp_home
    if agent == 'opencode':
        return ['opencode', 'acp'], env, None
    raise ValueError(f'Unsupported --agent {agent!r}; use devin, opencode, or --cmd.')


class Broker:
    def __init__(self, root: Path):
        self.root = root
        self.sock_path = socket_path(root)
        self.jobs: dict[str, AcpJob] = {}
        self.lock = threading.Lock()
        self.running = True

    def handle(self, req: dict) -> dict:
        action = req.get('action')
        if action == 'ping':
            return {'ok': True, 'pid': os.getpid(), 'jobs': len(self.jobs)}
        if action == 'shutdown':
            with self.lock:
                for job in list(self.jobs.values()):
                    job.stop()
                self.jobs.clear()
            self.running = False
            return {'ok': True, 'status': 'shutting_down'}
        if action == 'board':
            with self.lock:
                items = [j.digest() for j in self.jobs.values()]
            return {'ok': True, 'jobs': items}
        if action == 'spawn':
            cwd = Path(req.get('cwd') or self.root).resolve()
            access = req.get('access', 'write')
            write_paths = req.get('write_paths') or []
            argv, env, temp_home = _build_agent_cmd(req.get('agent', 'devin'), req.get('model'), access, req.get('cmd'))
            job_id = req.get('job_id') or f"acp-{uuid.uuid4().hex[:8]}"
            job = AcpJob(job_id, self.root, cwd, argv, env, req.get('task_id'), access, write_paths, temp_home)
            try:
                job.initialize()
            except Exception as exc:
                job.stop()
                return {'ok': False, 'error': str(exc)}
            with self.lock:
                self.jobs[job_id] = job
            if req.get('prompt'):
                job.send_prompt(req['prompt'])
                if req.get('wait'):
                    job.turn_done.wait(timeout=float(req.get('timeout', 120)))
            return {'ok': True, 'job': job.digest()}
        job_id = req.get('job_id')
        with self.lock:
            job = self.jobs.get(job_id)
        if job is None:
            return {'ok': False, 'error': f'Unknown job_id: {job_id}'}
        if action == 'peek':
            return {'ok': True, 'job': job.digest()}
        if action == 'wait':
            finished = job.turn_done.wait(timeout=float(req.get('timeout', 120)))
            return {'ok': True, 'completed': finished, 'job': job.digest()}
        if action == 'send':
            try:
                turn = job.send_prompt(req['message'])
            except Exception as exc:
                return {'ok': False, 'error': str(exc)}
            if req.get('wait'):
                job.turn_done.wait(timeout=float(req.get('timeout', 120)))
            return {'ok': True, 'turn': turn, 'job': job.digest()}
        if action == 'cancel':
            job.cancel_turn()
            return {'ok': True, 'job': job.digest()}
        if action == 'stop':
            job.stop()
            return {'ok': True, 'job': job.digest()}
        return {'ok': False, 'error': f'Unknown action: {action}'}

    def serve(self) -> None:
        self.sock_path.parent.mkdir(parents=True, exist_ok=True)
        if self.sock_path.exists():
            self.sock_path.unlink()
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(str(self.sock_path))
        os.chmod(self.sock_path, 0o600)
        srv.listen(16)
        srv.settimeout(0.5)

        def _stop_sig(_sig, _frame):
            self.running = False

        signal.signal(signal.SIGTERM, _stop_sig)
        signal.signal(signal.SIGINT, _stop_sig)

        def serve_client(conn: socket.socket):
            try:
                data = b''
                while not data.endswith(b'\n'):
                    chunk = conn.recv(65536)
                    if not chunk:
                        break
                    data += chunk
                req = json.loads(data.decode('utf-8')) if data else {}
                resp = self.handle(req)
                conn.sendall((json.dumps(resp, ensure_ascii=False) + '\n').encode('utf-8'))
            except Exception as exc:
                try:
                    conn.sendall((json.dumps({'ok': False, 'error': str(exc)}) + '\n').encode('utf-8'))
                except OSError:
                    pass
            finally:
                conn.close()

        try:
            while self.running:
                try:
                    conn, _ = srv.accept()
                except socket.timeout:
                    continue
                threading.Thread(target=serve_client, args=(conn,), daemon=True).start()
        finally:
            with self.lock:
                for job in list(self.jobs.values()):
                    job.stop()
            srv.close()
            if self.sock_path.exists():
                self.sock_path.unlink()


def rpc_call(root: Path, payload: dict, autostart: bool = True, timeout: float = 180.0) -> dict:
    sp = socket_path(root)
    if not sp.exists():
        if not autostart:
            return {'ok': False, 'error': 'ACP broker is not running.'}
        sp.parent.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), '--root', str(root), '_broker'],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        deadline = time.monotonic() + 5.0
        while not sp.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
    conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    conn.settimeout(timeout)
    conn.connect(str(sp))
    conn.sendall((json.dumps(payload, ensure_ascii=False) + '\n').encode('utf-8'))
    data = b''
    while not data.endswith(b'\n'):
        chunk = conn.recv(65536)
        if not chunk:
            break
        data += chunk
    conn.close()
    return json.loads(data.decode('utf-8'))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='Host-neutral ACP live multi-agent orchestration broker for Stip.')
    ap.add_argument('--root', default='.', help='Physical project root')
    sub = ap.add_subparsers(dest='command', required=True)
    sub.add_parser('_broker')
    sp = sub.add_parser('spawn', help='Spawn a live ACP worker session')
    sp.add_argument('--agent', default='devin', choices=('devin', 'opencode'))
    sp.add_argument('--model', help='Model override (e.g. swe-2-1-medium)')
    sp.add_argument('--cmd', help='JSON array of custom ACP server argv (overrides --agent)')
    sp.add_argument('--cwd', help='Working directory or isolated Git worktree path')
    sp.add_argument('--task-id', help='Optional Stip execution-plan task id')
    sp.add_argument('--access', choices=('read-only', 'write'), default='write')
    sp.add_argument('--write-path', action='append', default=[], help='Permitted write path prefix (repeatable)')
    sp.add_argument('--prompt', help='Initial prompt text (or brief)')
    sp.add_argument('--prompt-file', help='Read initial prompt from file')
    sp.add_argument('--wait', action='store_true', help='Wait for the initial turn to finish')
    sp.add_argument('--timeout', type=float, default=120.0)
    pk = sub.add_parser('peek', help='Read compact ~150-token live status digest of a worker')
    pk.add_argument('job_id')
    wt = sub.add_parser('wait', help='Wait until the current turn finishes and return the compact digest')
    wt.add_argument('job_id')
    wt.add_argument('--timeout', type=float, default=120.0)
    sn = sub.add_parser('send', help='Send a live follow-up message on the same ACP session')
    sn.add_argument('job_id')
    sn.add_argument('--message', required=True)
    sn.add_argument('--wait', action='store_true')
    sn.add_argument('--timeout', type=float, default=120.0)
    cn = sub.add_parser('cancel', help='Send ACP session/cancel to interrupt current turn')
    cn.add_argument('job_id')
    st = sub.add_parser('stop', help='Terminate one ACP worker session')
    st.add_argument('job_id')
    sub.add_parser('board', help='List compact live status of all active ACP workers')
    sub.add_parser('shutdown', help='Stop all ACP workers and shut down the local broker')

    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    if args.command == '_broker':
        Broker(root).serve()
        return 0
    if args.command == 'spawn':
        prompt = Path(args.prompt_file).read_text(encoding='utf-8') if args.prompt_file else args.prompt
        payload = {
            'action': 'spawn', 'agent': args.agent, 'model': args.model,
            'cmd': json.loads(args.cmd) if args.cmd else None,
            'cwd': args.cwd or str(root), 'task_id': args.task_id,
            'access': args.access, 'write_paths': args.write_path,
            'prompt': prompt, 'wait': args.wait, 'timeout': args.timeout,
        }
        res = rpc_call(root, payload, autostart=True, timeout=args.timeout + 30)
    elif args.command in ('board', 'shutdown'):
        res = rpc_call(root, {'action': args.command}, autostart=False)
    elif args.command == 'send':
        res = rpc_call(root, {'action': 'send', 'job_id': args.job_id, 'message': args.message,
                              'wait': args.wait, 'timeout': args.timeout}, autostart=False, timeout=args.timeout + 30)
    elif args.command == 'wait':
        res = rpc_call(root, {'action': 'wait', 'job_id': args.job_id, 'timeout': args.timeout},
                       autostart=False, timeout=args.timeout + 30)
    else:
        res = rpc_call(root, {'action': args.command, 'job_id': args.job_id}, autostart=False)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get('ok') else 1


if __name__ == '__main__':
    raise SystemExit(main())
