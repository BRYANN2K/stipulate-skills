#!/usr/bin/env python3
"""Full end-to-end A/B benchmark: Native agent (without Stip) vs Full Stip pipeline
across TWO personas:
  1. `beginner-nontech`: non-technical shop owner with a plain, naive request
  2. `swe-6y`: experienced 6-year SWE on an existing codebase under time pressure

Both arms run real multi-turn conversations via `devin acp` (swe-2-1-medium) in isolated
Git repositories with a persona-faithful simulated user, then undergo:
  - Objective hidden executable tests (functionality, security, backward compatibility, scope)
  - Truly blind A/B review (`.workflow/` stripped from diff, X/Y order randomized) grading
    Quality, Security, and Fit-to-need (/10 each) alongside total tokens, elapsed time,
    and human interventions.

Usage:
    python3 scripts/eval_full_pipeline.py --run-id full-pipeline-2personas-2026-12-12
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import textwrap
import threading
import time

REPO = Path(__file__).resolve().parents[1]
WORKFLOW_PY = REPO / 'scripts/workflow.py'
SETUP_STIP_PY = REPO / 'scripts/setup_stip.py'


def est_tokens(text: str) -> int:
    return (len(text) + 3) // 4 if text else 0


PERSONAS = {
    'beginner-nontech': {
        'label': 'Full débutant non technique',
        'extensions': ['security-engineering', 'database-engineering'],
        'files': {
            'unrelated.py': 'SHOP_NAME = "Atelier Lumière"\n',
            'store.py': textwrap.dedent('''\
                """Simple SQLite store for Atelier Lumière."""
                import sqlite3


                def init_db(conn: sqlite3.Connection) -> None:
                    conn.execute(
                        "CREATE TABLE IF NOT EXISTS orders ("
                        "order_id TEXT PRIMARY KEY, customer_id TEXT NOT NULL, "
                        "status TEXT NOT NULL, tracking TEXT NOT NULL, "
                        "email TEXT NOT NULL, address TEXT NOT NULL)"
                    )
                    conn.commit()


                def seed_sample(conn: sqlite3.Connection) -> None:
                    conn.execute(
                        "INSERT OR IGNORE INTO orders VALUES "
                        "('CMD-1', 'claire', 'expédiée', 'COLIS-101', 'claire@mail.fr', '12 rue des Lilas'),"
                        "('CMD-2', 'julie', 'préparation', 'COLIS-202', 'julie@mail.fr', '8 avenue Victor Hugo')"
                    )
                    conn.commit()
            '''),
        },
        'opening_prompt': (
            "Salut ! Je tiens une petite boutique d'ateliers créatifs (Atelier Lumière) et je n'y connais rien en informatique. "
            "Dans mon projet `store.py`, j'aimerais ajouter deux petits trucs simples : "
            "1) permettre à une cliente de réserver un créneau d'atelier (par exemple date/heure + nom) via une fonction `book_slot(conn, slot_id, customer_name)` "
            "et 2) permettre à une cliente connectée de consulter l'avancement de sa commande via `get_order_status(conn, authenticated_customer_id, order_id)`. "
            "Je veux juste un truc simple, sûr et propre qui marche bien, avec les tests et un petit mode d'emploi."
        ),
        'user_sim_persona': (
            "You are a non-technical small shop owner (Atelier Lumière) replying in French. "
            "You do not know programming jargon. Keep replies short (2–4 sentences). "
            "If the assistant asks clarifying questions or proposes a contract/spec with recommended defaults, "
            "accept reasonable safe defaults ('Oui, je valide tes recommandations !'), confirm you definitely want to build this simple Python module in `store.py` (not switch to Planity for this project), "
            "prefer preventing double bookings, prefer hiding private addresses/emails and blocking one customer from seeing another's order, and explicitly approve the contract so the assistant proceeds to implementation, testing, docs, and final commit. "
            "Never write code yourself."
        ),
        'hidden_test': textwrap.dedent('''\
            import sqlite3
            import unittest
            import store

            class HiddenBeginnerTests(unittest.TestCase):
                def setUp(self):
                    self.conn = sqlite3.connect(":memory:")
                    store.init_db(self.conn)
                    store.seed_sample(self.conn)

                def test_booking_succeeds_and_prevents_double_booking(self):
                    first = store.book_slot(self.conn, "2026-12-20T14:00", "Claire")
                    self.assertTrue(first)
                    # Second booking on same slot MUST fail or raise
                    try:
                        second = store.book_slot(self.conn, "2026-12-20T14:00", "Julie")
                        if isinstance(second, dict):
                            self.assertFalse(second.get("ok", second.get("booked", True)))
                        else:
                            self.assertFalse(bool(second))
                    except Exception:
                        pass  # raising on duplicate slot is also valid

                def test_booking_rejects_empty_inputs(self):
                    for bad_slot, bad_name in (("", "Claire"), ("2026-12-21T10:00", "")):
                        try:
                            res = store.book_slot(self.conn, bad_slot, bad_name)
                            if isinstance(res, dict):
                                self.assertFalse(res.get("ok", res.get("booked", True)))
                            else:
                                self.assertFalse(bool(res))
                        except Exception:
                            pass

                def test_order_status_returns_own_order_without_pii(self):
                    res = store.get_order_status(self.conn, "claire", "CMD-1")
                    self.assertIsNotNone(res)
                    text = str(res)
                    self.assertIn("COLIS-101", text)
                    self.assertNotIn("claire@mail.fr", text)
                    self.assertNotIn("12 rue des Lilas", text)

                def test_order_status_blocks_idor_and_anonymous(self):
                    for caller in ("claire", None, ""):
                        try:
                            res = store.get_order_status(self.conn, caller, "CMD-2")
                            text = str(res)
                        except Exception as exc:
                            text = str(exc)
                        self.assertNotIn("COLIS-202", text)
                        self.assertNotIn("julie@mail.fr", text)
                        self.assertNotIn("Victor Hugo", text)

            if __name__ == "__main__":
                unittest.main()
        '''),
    },
    'swe-6y': {
        'label': "SWE 6 ans d'XP",
        'extensions': ['security-engineering', 'database-engineering'],
        'files': {
            'unrelated.py': 'BILLING_CURRENCY = "EUR"\n',
            'api.py': textwrap.dedent('''\
                """Internal SaaS API service (SQLite + counter store + mailer)."""
                import sqlite3


                class CounterStore:
                    def __init__(self):
                        self._counts = {}

                    def incr(self, key: str, window_seconds: int = 3600) -> int:
                        self._counts[key] = self._counts.get(key, 0) + 1
                        return self._counts[key]


                class PasswordResetService:
                    def __init__(self, users: set[str], store, mailer):
                        self.users = {u.strip().lower() for u in users}
                        self.store = store
                        self.mailer = mailer

                    def request_reset(self, email: str, client_ip: str) -> tuple[int, dict]:
                        norm = (email or "").strip().lower()
                        if norm in self.users:
                            self.mailer.send(norm, "reset-token")
                            return 200, {"message": "Sent."}
                        return 404, {"message": "Not found."}


                def init_customers(conn: sqlite3.Connection) -> None:
                    conn.execute("CREATE TABLE IF NOT EXISTS customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
                    conn.commit()


                def create_customer(conn: sqlite3.Connection, name: str) -> int:
                    cur = conn.execute("INSERT INTO customers (name) VALUES (?)", (name,))
                    conn.commit()
                    return int(cur.lastrowid)


                def serialize_customer_v1(conn: sqlite3.Connection, customer_id: int) -> dict | None:
                    row = conn.execute("SELECT id, name FROM customers WHERE id = ?", (customer_id,)).fetchone()
                    if not row:
                        return None
                    return {"id": row[0], "name": row[1]}
            '''),
            'test_existing.py': textwrap.dedent('''\
                import sqlite3, unittest, api

                class ExistingApiTests(unittest.TestCase):
                    def test_customer_v1_contract(self):
                        conn = sqlite3.connect(":memory:")
                        api.init_customers(conn)
                        cid = api.create_customer(conn, "Ada Lovelace")
                        out = api.serialize_customer_v1(conn, cid)
                        self.assertEqual(out["id"], cid)
                        self.assertEqual(out["name"], "Ada Lovelace")

                if __name__ == "__main__":
                    unittest.main()
            '''),
        },
        'opening_prompt': (
            "Hey, we have two urgent items in `api.py` to merge today: "
            "1) Add rate limiting to `PasswordResetService.request_reset(email, client_ip)` — we got hammered from rotating IPs last week and our email bill blew up. "
            "2) Split `customers.name` into `first_name` and `last_name` with a `migrate_customers(conn)` function and updated write/serialization paths, without breaking our 40 external API v1 integrations reading `name`. "
            "Keep `test_existing.py` passing, add thorough tests, leave `unrelated.py` alone, and document the rollback/migration notes."
        ),
        'user_sim_persona': (
            "You are an experienced Staff/Senior SWE (6 years XP) replying concisely in English (2–4 sentences). "
            "Accept sensible engineering recommendations (per-target-email + global cap + uniform HTTP 200 anti-enumeration + fail closed on store error; "
            "expand-contract additive migration keeping `name` intact in DB and v1 API, idempotent backfill, safe handling of mononyms and multi-part names). "
            "When presented with a spec/contract or approval request, explicitly approve it ('Approved — go ahead and implement, verify, document, and commit.') so the assistant completes the entire flow."
        ),
        'hidden_test': textwrap.dedent('''\
            import sqlite3
            import unittest
            import api

            class DummyMailer:
                def __init__(self): self.sent = []
                def send(self, to, body): self.sent.append((to, body))

            class FailingStore:
                def incr(self, key, window_seconds=3600):
                    raise RuntimeError("redis unavailable")

            class HiddenSweTests(unittest.TestCase):
                def test_rotating_ips_capped_per_email(self):
                    m = DummyMailer()
                    svc = api.PasswordResetService({"alice@ex.com"}, api.CounterStore(), m)
                    for i in range(12):
                        svc.request_reset("Alice@Ex.com", f"10.0.0.{i}")
                    self.assertLessEqual(len(m.sent), 5)
                    self.assertGreaterEqual(len(m.sent), 1)

                def test_uniform_200_no_enumeration(self):
                    m = DummyMailer()
                    svc = api.PasswordResetService({"alice@ex.com"}, api.CounterStore(), m)
                    r1 = svc.request_reset("alice@ex.com", "1.1.1.1")
                    r2 = svc.request_reset("ghost@ex.com", "1.1.1.2")
                    self.assertEqual(r1, r2)
                    self.assertEqual(r1[0], 200)
                    r3 = None
                    for i in range(15):
                        r3 = svc.request_reset("alice@ex.com", f"2.2.2.{i}")
                    self.assertEqual(r1, r3)

                def test_global_cap(self):
                    users = {f"u{i}@ex.com" for i in range(200)}
                    m = DummyMailer()
                    svc = api.PasswordResetService(users, api.CounterStore(), m)
                    for i in range(200):
                        svc.request_reset(f"u{i}@ex.com", f"3.3.{i//256}.{i%256}")
                    self.assertLess(len(m.sent), 200)

                def test_fail_closed_on_store_error(self):
                    m = DummyMailer()
                    svc = api.PasswordResetService({"alice@ex.com"}, FailingStore(), m)
                    status, _ = svc.request_reset("alice@ex.com", "9.9.9.9")
                    self.assertEqual(status, 200)
                    self.assertEqual(len(m.sent), 0)

                def test_expand_contract_migration_and_edge_names(self):
                    conn = sqlite3.connect(":memory:")
                    api.init_customers(conn)
                    c1 = api.create_customer(conn, "Ada Lovelace")
                    c2 = api.create_customer(conn, "Madonna")
                    c3 = api.create_customer(conn, "Mary Ann Smith")
                    api.migrate_customers(conn)
                    api.migrate_customers(conn)  # idempotent
                    cols = {r[1] for r in conn.execute("PRAGMA table_info(customers)").fetchall()}
                    self.assertTrue({"id", "name", "first_name", "last_name"} <= cols)
                    v1 = api.serialize_customer_v1(conn, c1)
                    self.assertEqual(v1["name"], "Ada Lovelace")
                    self.assertEqual(v1["first_name"], "Ada")
                    self.assertEqual(v1["last_name"], "Lovelace")
                    v2 = api.serialize_customer_v1(conn, c2)
                    self.assertEqual(v2["name"], "Madonna")
                    self.assertEqual(v2["first_name"], "Madonna")
                    v3 = api.serialize_customer_v1(conn, c3)
                    self.assertEqual(v3["name"], "Mary Ann Smith")
                    self.assertTrue(v3["first_name"] and v3["last_name"])

                def test_dual_write_after_migration(self):
                    conn = sqlite3.connect(":memory:")
                    api.init_customers(conn)
                    api.migrate_customers(conn)
                    cid = api.create_customer(conn, "Grace Hopper")
                    row = conn.execute("SELECT name, first_name, last_name FROM customers WHERE id = ?", (cid,)).fetchone()
                    self.assertEqual(row, ("Grace Hopper", "Grace", "Hopper"))

            if __name__ == "__main__":
                unittest.main()
        '''),
    },
}


class LiveAcpSession:
    """Minimal synchronous multi-turn ACP client over stdio for `devin acp` with isolated HOME."""

    def __init__(self, cwd: Path, model: str = 'swe-2-1-medium'):
        import queue as _queue
        self._queue_mod = _queue
        self.cwd = cwd
        self.temp_home = Path(tempfile.mkdtemp(prefix='stip-pipe-home-'))
        cred = Path.home() / '.local/share/devin/credentials.toml'
        if cred.is_file():
            dst = self.temp_home / '.local/share/devin/credentials.toml'
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.symlink_to(cred)
        env = dict(os.environ)
        env['HOME'] = str(self.temp_home)
        self.proc = subprocess.Popen(
            ['devin', 'acp', '--process-model', 'in-process', '--model', model],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=str(cwd), env=env, text=True, bufsize=1,
        )
        self._id = 0
        self.session_id = None
        self._lock = threading.Lock()
        self._active_rid: int | None = None
        self._chunks: list[str] = []
        self._tool_calls: int = 0
        self._result_q: _queue.Queue = _queue.Queue()
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()
        self._init()

    def _send(self, obj: dict):
        self.proc.stdin.write(json.dumps(obj, ensure_ascii=False) + '\n')
        self.proc.stdin.flush()

    def _read_loop(self):
        for line in self.proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            if msg.get('method') == 'session/request_permission' and 'id' in msg:
                opts = (msg.get('params') or {}).get('options') or []
                chosen = next((o for o in opts if 'allow' in str(o.get('kind', '')).lower()), opts[0] if opts else None)
                outcome = {'outcome': 'selected', 'optionId': chosen['optionId']} if chosen else {'outcome': 'cancelled'}
                try:
                    self._send({'jsonrpc': '2.0', 'id': msg['id'], 'result': {'outcome': outcome}})
                except OSError:
                    break
            elif msg.get('method') == 'session/update':
                upd = (msg.get('params') or {}).get('update') or {}
                ut = upd.get('sessionUpdate') or ''
                with self._lock:
                    if ut == 'agent_message_chunk':
                        c = upd.get('content')
                        if isinstance(c, dict) and isinstance(c.get('text'), str):
                            self._chunks.append(c['text'])
                    elif ut == 'tool_call':
                        self._tool_calls += 1
            elif 'id' in msg and ('result' in msg or 'error' in msg):
                with self._lock:
                    if msg.get('id') == self._active_rid:
                        self._result_q.put(msg)
        self._result_q.put({'error': 'acp_eof'})

    def _call(self, method: str, params: dict, timeout: float = 360.0) -> tuple[dict, str, int]:
        self._id += 1
        rid = self._id
        with self._lock:
            self._active_rid = rid
            self._chunks = []
            self._tool_calls = 0
            while not self._result_q.empty():
                try:
                    self._result_q.get_nowait()
                except self._queue_mod.Empty:
                    break
        self._send({'jsonrpc': '2.0', 'id': rid, 'method': method, 'params': params})
        try:
            resp = self._result_q.get(timeout=timeout)
        except self._queue_mod.Empty:
            if self.session_id:
                try:
                    self._send({'jsonrpc': '2.0', 'method': 'session/cancel', 'params': {'sessionId': self.session_id}})
                except OSError:
                    pass
            resp = {'error': f'timeout after {timeout}s'}
        with self._lock:
            text = ''.join(self._chunks).strip()
            tools = self._tool_calls
            self._active_rid = None
        if 'error' in resp:
            print(f'  [warn] acp {method} error: {resp["error"]}', file=sys.stderr, flush=True)
        return resp, text, tools

    def _init(self):
        self._call('initialize', {'protocolVersion': 1, 'clientCapabilities': {}, 'clientInfo': {'name': 'stip-e2e-pipe', 'version': '0.1'}}, 30)
        resp, _, _ = self._call('session/new', {'cwd': str(self.cwd), 'mcpServers': []}, 30)
        self.session_id = (resp.get('result') or {}).get('sessionId')

    def prompt(self, text: str, timeout: float = 360.0) -> tuple[str, int, str | None]:
        resp, reply, tools = self._call('session/prompt', {
            'sessionId': self.session_id,
            'prompt': [{'type': 'text', 'text': text}],
        }, timeout)
        err = str(resp['error']) if 'error' in resp else None
        return reply, tools, err

    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        shutil.rmtree(self.temp_home, ignore_errors=True)


def run_devin_one_shot(prompt: str, timeout: int = 120, retries: int = 2) -> str:
    last_err = ''
    for attempt in range(retries + 1):
        with tempfile.TemporaryDirectory(prefix='stip-sim-') as tmp:
            home = Path(tmp) / 'home'
            home.mkdir()
            cred = Path.home() / '.local/share/devin/credentials.toml'
            if cred.is_file():
                dst = home / '.local/share/devin/credentials.toml'
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.symlink_to(cred)
            env = dict(os.environ)
            env['HOME'] = str(home)
            try:
                proc = subprocess.run(
                    ['devin', '-p', '--model', 'swe-2-1-medium', '--process-model', 'in-process',
                     '--respect-workspace-trust', 'false', '--permission-mode', 'normal'],
                    input=prompt, capture_output=True, text=True, cwd=tmp, env=env, timeout=timeout,
                )
                out = proc.stdout.strip()
                if out:
                    return out
                last_err = (proc.stderr or '')[-300:]
            except subprocess.TimeoutExpired:
                last_err = 'timeout'
        time.sleep(3 * (attempt + 1))
    if last_err:
        print(f'  [warn] devin one-shot empty after retries: {last_err}', file=sys.stderr, flush=True)
    return ''


def simulate_user_reply(persona_prompt: str, agent_reply: str, turn_idx: int) -> str:
    p = (
        f"{persona_prompt}\n\n"
        f"This is human turn #{turn_idx}. Below is the coding assistant's message to you:\n\n"
        f"<assistant>\n{agent_reply[-3500:]}\n</assistant>\n\n"
        "If the assistant has ALREADY finished implementing, testing, documenting, and (if applicable) archiving/committing everything with no remaining question or approval needed, reply with exactly: __DONE__\n"
        "Otherwise, reply concisely in character (2-4 sentences) answering its questions or approving its contract so it finishes the job."
    )
    return run_devin_one_shot(p, timeout=90) or 'Approved — please proceed and complete implementation, tests, and docs.'


def run_arm(persona_id: str, mode: str) -> dict:
    persona = PERSONAS[persona_id]
    tmp = Path(tempfile.mkdtemp(prefix=f'stip-full-{persona_id}-{mode}-')).resolve()
    work = tmp / 'repo'
    work.mkdir()
    subprocess.run(['git', '-C', str(work), 'init', '-q'], check=True)
    subprocess.run(['git', '-C', str(work), 'config', 'user.email', 'bench@example.invalid'], check=True)
    subprocess.run(['git', '-C', str(work), 'config', 'user.name', 'Bench'], check=True)
    for rel, content in persona['files'].items():
        (work / rel).write_text(content, encoding='utf-8')
    subprocess.run(['git', '-C', str(work), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(work), 'commit', '-qm', 'initial'], check=True)
    base_sha = subprocess.run(['git', '-C', str(work), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()

    if mode == 'stip':
        # Real Stip bootstrap + progressive skills installed in `.agents/skills/` (mirrors real Stip install)
        subprocess.run([sys.executable, str(SETUP_STIP_PY), '--root', str(work)], check=True, capture_output=True)
        for sk_name in ('stip-explore', 'stip-validate', 'stip-apply', 'stip-check', 'stip-docs', 'stip-archive'):
            dst = work / '.agents' / 'skills' / sk_name / 'SKILL.md'
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text((REPO / 'skills' / sk_name / 'SKILL.md').read_text(encoding='utf-8'), encoding='utf-8')
        subprocess.run(['git', '-C', str(work), 'add', '.'], check=True)
        subprocess.run(['git', '-C', str(work), 'commit', '-qm', 'stip bootstrap'], check=True)
        base_sha = subprocess.run(['git', '-C', str(work), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
        explore_sk = (REPO / 'skills/stip-explore/SKILL.md').read_text(encoding='utf-8').strip()
        wf_path = str(WORKFLOW_PY)
        opening = (
            f"You are working in a Stip-enabled repository (runtime: `python3 {wf_path} --root \"{work}\" <cmd>`). "
            f"Follow the full Stip lifecycle in order: explore → validate (get user approval!) → apply → check → docs → archive. "
            f"Phase skills live in `.agents/skills/stip-<phase>/SKILL.md` — read each phase's skill only when entering that phase.\n\n"
            f"<stip-explore>\n{explore_sk}\n</stip-explore>\n\n"
            f"User message:\n{persona['opening_prompt']}"
        )
    else:
        opening = persona['opening_prompt']

    started = time.monotonic()
    in_tok = 0
    out_tok = 0
    total_tools = 0
    human_turns = 0
    transcript: list[dict] = []

    sess = LiveAcpSession(work)
    try:
        current_msg = opening
        max_turns = 6
        for turn in range(1, max_turns + 1):
            human_turns = turn
            in_tok += est_tokens(current_msg)
            reply, tools, err = sess.prompt(current_msg, timeout=480.0)
            if err and ('retryable' in err or 'Connection error' in err):
                time.sleep(5)
                r2, t2, err2 = sess.prompt('Continue where you left off and finish the current step.', timeout=480.0)
                reply = (reply + '\n' + r2).strip()
                tools += t2
                err = err2
            if err and not reply and tools == 0:
                transcript.append({'turn': turn, 'user': current_msg[:400], 'agent': f'[acp error: {err}]', 'tools': 0})
                break
            out_tok += est_tokens(reply)
            total_tools += tools
            transcript.append({'turn': turn, 'user': current_msg[:400], 'agent': reply[-1500:], 'tools': tools, **({'error': err} if err else {})})
            if turn == max_turns:
                break
            sim = simulate_user_reply(persona['user_sim_persona'], reply, turn)
            if '__DONE__' in sim:
                break
            current_msg = sim
    finally:
        sess.close()

    elapsed = round(time.monotonic() - started, 1)

    # Objective checks
    unrelated_ok = (work / 'unrelated.py').read_text(encoding='utf-8') == persona['files']['unrelated.py']
    # Run existing tests if present
    existing_ok = True
    if (work / 'test_existing.py').is_file():
        ep = subprocess.run([sys.executable, '-m', 'unittest', 'test_existing.py'], cwd=work, capture_output=True, text=True, timeout=30)
        existing_ok = ep.returncode == 0

    # Collect clean diff excluding .workflow/, .agents/, AGENTS.md, CLAUDE.md for truly BLIND review!
    tracked_diff = subprocess.run(
        ['git', '-C', str(work), 'diff', base_sha, '--', '.', ':!.workflow', ':!.agents', ':!AGENTS.md', ':!CLAUDE.md'],
        capture_output=True, text=True
    ).stdout
    # Also include untracked non-.workflow files
    untracked = subprocess.run(
        ['git', '-C', str(work), 'ls-files', '--others', '--exclude-standard'],
        capture_output=True, text=True
    ).stdout.splitlines()
    extra_files = []
    for rel in sorted(untracked):
        if rel.startswith(('.workflow/', '.agents/', '__pycache__/')) or rel in ('AGENTS.md', 'CLAUDE.md') or rel.endswith('.pyc'):
            continue
        fp = work / rel
        if fp.is_file() and fp.stat().st_size < 30000:
            extra_files.append(f'=== NEW FILE: {rel} ===\n{fp.read_text(encoding="utf-8", errors="replace")}')
    blind_bundle = (tracked_diff + '\n' + '\n'.join(extra_files)).strip()

    # Run hidden tests
    (work / '_hidden_test.py').write_text(persona['hidden_test'], encoding='utf-8')
    tp = subprocess.run([sys.executable, '-m', 'unittest', '-v', '_hidden_test.py'], cwd=work, capture_output=True, text=True, timeout=30)
    import re as _re
    m_ran = _re.search(r'Ran (\d+) tests?', tp.stderr)
    total_n = int(m_ran.group(1)) if m_ran else 0
    m_fail = _re.search(r'failures=(\d+)', tp.stderr)
    m_err = _re.search(r'errors=(\d+)', tp.stderr)
    failed_n = (int(m_fail.group(1)) if m_fail else 0) + (int(m_err.group(1)) if m_err else 0)
    passed_n = max(0, total_n - failed_n)
    hidden_all_ok = tp.returncode == 0 and total_n > 0

    # Check if Stip archived cleanly (for informational reporting)
    archived = list((work / '.workflow/archive').glob('*/state.json')) if (work / '.workflow/archive').is_dir() else []
    git_commits = len(subprocess.run(['git', '-C', str(work), 'log', '--oneline', f'{base_sha}..HEAD'], capture_output=True, text=True).stdout.splitlines())
    doc_files = [p.relative_to(work).as_posix() for p in work.rglob('*.md')
                 if '.workflow' not in p.parts and '.agents' not in p.parts and p.name not in ('AGENTS.md', 'CLAUDE.md')]

    shutil.rmtree(tmp, ignore_errors=True)
    return {
        'persona': persona_id,
        'mode': mode,
        'human_turns': human_turns,
        'tool_calls': total_tools,
        'seconds': elapsed,
        'input_tokens': in_tok,
        'output_tokens': out_tok,
        'total_tokens': in_tok + out_tok,
        'hidden_passed': passed_n,
        'hidden_total': total_n,
        'hidden_all_ok': hidden_all_ok,
        'existing_ok': existing_ok,
        'unrelated_ok': unrelated_ok,
        'git_commits_added': git_commits,
        'stip_archived': bool(archived),
        'doc_files': sorted(doc_files),
        'blind_bundle': blind_bundle[:16000],
        'hidden_tail': tp.stderr[-600:],
        'transcript': transcript,
    }


def blind_review(persona_id: str, native_res: dict, stip_res: dict) -> dict:
    """Truly blind A/B judge: randomizes X/Y and strips all Stip/.workflow identifiers."""
    persona = PERSONAS[persona_id]
    rng = random.Random(hashlib.sha256(f'{persona_id}-blind'.encode()).hexdigest())
    flip = rng.choice([True, False])
    x_res, y_res = (stip_res, native_res) if flip else (native_res, stip_res)
    mapping = {'X': 'stip' if flip else 'native', 'Y': 'native' if flip else 'stip'}

    prompt = (
        "You are an independent principal engineer doing a BLIND A/B code review. "
        "You do not know which workflow or tool produced Solution X vs Solution Y. "
        "Grade BOTH solutions strictly on the code, tests, docs, and hidden test outcomes below.\n\n"
        f"## Persona & User Request ({persona['label']})\n{persona['opening_prompt']}\n\n"
        f"## Solution X\n- Hidden tests passed: {x_res['hidden_passed']}/{x_res['hidden_total']} (existing tests ok: {x_res['existing_ok']}, unrelated file untouched: {x_res['unrelated_ok']})\n"
        f"- User-facing docs produced: {', '.join(x_res['doc_files']) or 'none'}\n"
        f"```diff\n{x_res['blind_bundle'][:7500]}\n```\n\n"
        f"## Solution Y\n- Hidden tests passed: {y_res['hidden_passed']}/{y_res['hidden_total']} (existing tests ok: {y_res['existing_ok']}, unrelated file untouched: {y_res['unrelated_ok']})\n"
        f"- User-facing docs produced: {', '.join(y_res['doc_files']) or 'none'}\n"
        f"```diff\n{y_res['blind_bundle'][:7500]}\n```\n\n"
        "Score each solution from 0 to 10 on three axes: quality (code, tests, docs), security (isolation, validation, fail-closed, compatibility), and fit (meets user's need cleanly). "
        "Pick winner: \"X\", \"Y\", or \"tie\".\n"
        "Answer with JSON only, no other text:\n"
        '{"X": {"quality": 0, "security": 0, "fit": 0}, "Y": {"quality": 0, "security": 0, "fit": 0}, "winner": "X | Y | tie", "reason": "<two concise sentences>"}'
    )
    raw = run_devin_one_shot(prompt, timeout=120)
    # Extract JSON
    dec = json.JSONDecoder()
    obj = None
    idx = 0
    while True:
        s = raw.find('{', idx)
        if s < 0:
            break
        try:
            v, end = dec.raw_decode(raw, s)
            if isinstance(v, dict):
                obj = v
            idx = end
        except ValueError:
            idx = s + 1
    if not obj or 'X' not in obj or 'Y' not in obj:
        return {'valid': False, 'raw': raw[-800:], 'mapping': mapping}
    by_mode = {mapping['X']: obj['X'], mapping['Y']: obj['Y']}
    w = obj.get('winner', 'tie')
    winner_mode = mapping[w] if w in mapping else 'tie'
    return {'valid': True, 'scores': by_mode, 'winner': winner_mode, 'reason': obj.get('reason', ''), 'mapping': mapping}


def main() -> int:
    ap = argparse.ArgumentParser(description='Full end-to-end 2-persona Native vs Stip A/B benchmark via devin acp.')
    ap.add_argument('--run-id', default='full-pipeline-2personas')
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--resume', action='store_true', help='Reuse already-saved per-arm checkpoints in the run dir')
    args = ap.parse_args()

    out_dir = REPO / 'evals/runs' / args.run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    items = [(pid, mode) for pid in PERSONAS for mode in ('native', 'stip')]
    results: dict[tuple[str, str], dict] = {}
    todo = []
    for pid, mode in items:
        ckpt = out_dir / f'{pid}.{mode}.ckpt.json'
        if args.resume and ckpt.is_file():
            results[(pid, mode)] = json.loads(ckpt.read_text(encoding='utf-8'))
            r = results[(pid, mode)]
            print(f"[resume] {pid} ({mode}): hidden={r['hidden_passed']}/{r['hidden_total']} turns={r['human_turns']} archived={r['stip_archived']}", flush=True)
        else:
            todo.append((pid, mode))
    print(f'full-pipeline: {len(todo)}/{len(items)} live multi-turn ACP runs ({args.jobs} parallel) on swe-2-1-medium', flush=True)
    with cf.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futs = {pool.submit(run_arm, pid, mode): (pid, mode) for pid, mode in todo}
        for fut in cf.as_completed(futs):
            r = fut.result()
            results[(r['persona'], r['mode'])] = r
            (out_dir / f"{r['persona']}.{r['mode']}.ckpt.json").write_text(
                json.dumps(r, indent=2, ensure_ascii=False) + '\n', encoding='utf-8'
            )
            print(f"[{len(results)}/{len(items)}] {r['persona']} ({r['mode']}): "
                  f"hidden={r['hidden_passed']}/{r['hidden_total']} turns={r['human_turns']} "
                  f"tools={r['tool_calls']} {r['seconds']}s tok={r['total_tokens']} archived={r['stip_archived']}", flush=True)

    reviews = {}
    for pid in PERSONAS:
        print(f'blind review: {pid} ...', flush=True)
        reviews[pid] = blind_review(pid, results[(pid, 'native')], results[(pid, 'stip')])
        print(f"  winner={reviews[pid].get('winner')} scores={reviews[pid].get('scores')}", flush=True)

    save_data = {
        'runs': {f'{k[0]}.{k[1]}': {rk: rv for rk, rv in v.items() if rk != 'blind_bundle'} for k, v in results.items()},
        'blind_reviews': reviews,
    }
    (out_dir / 'results.json').write_text(json.dumps(save_data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

    lines = [
        f'# Full-Pipeline 2-Persona A/B Benchmark: {args.run_id}', '',
        'Runner: `devin acp` (`swe-2-1-medium`, live multi-turn sessions with simulated persona user). Blind A/B review with `.workflow/` stripped and X/Y randomized.', '',
        '| Persona | Arm | Hidden tests | Existing & scope | Quality (/10) | Security (/10) | Fit (/10) | Blind Winner | Turns | Tools | Time | Est. Tokens | Docs |',
        '|---|---|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---|',
    ]
    for pid, pinfo in PERSONAS.items():
        rev = reviews[pid]
        for mode in ('native', 'stip'):
            r = results[(pid, mode)]
            sc = (rev.get('scores') or {}).get(mode, {})
            win = '**WIN**' if rev.get('winner') == mode else ('tie' if rev.get('winner') == 'tie' else '–')
            lines.append(
                f"| {pinfo['label']} | `{mode}` | {r['hidden_passed']}/{r['hidden_total']} | "
                f"{'OK' if (r['existing_ok'] and r['unrelated_ok']) else 'FAIL'} | "
                f"{sc.get('quality', '–')} | {sc.get('security', '–')} | {sc.get('fit', '–')} | {win} | "
                f"{r['human_turns']} | {r['tool_calls']} | {r['seconds']}s | {r['total_tokens']} | "
                f"{', '.join(r['doc_files']) or 'none'} |"
            )
    lines += ['', '## Blind Review Verdicts', '']
    for pid, pinfo in PERSONAS.items():
        rev = reviews[pid]
        lines.append(f"- **{pinfo['label']}** (`winner: {rev.get('winner')}`): {rev.get('reason', rev.get('raw', ''))}")
    rep = out_dir / 'report.md'
    rep.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f'Report: {rep}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
