#!/usr/bin/env python3
"""stip: the Stip 3 engine. Python 3.10+ standard library only.

The human is the tech lead. They approve a contract: acceptance criteria and
the acceptance tests that prove them, locked together by a hash. The engine
then runs the build itself. Each spec gets its own branch and worktree. Each
attempt is one fresh agent process. The engine runs the tests and counts the
attempts, has a fresh reviewer read the diff, and opens a draft pull request
with the evidence. Independent specs are built in parallel. Nobody has to be
there: a question outside the contract parks the spec and the run moves on.

Human commands: init, approve, answer, reject, try, accept, protect, status, tui.
For tools and bots: status --json, log, events.
For CI: verify.
Promotion (opens or updates a pull request, never merges): promote.
Define step (an agent may run these): new, draft-test, check.
Build: run.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

try:
    import fcntl
except ImportError:  # not POSIX: appends are still serialized inside one process
    fcntl = None

VERSION = "3.0.0-preview"
TAIL = 4000
DIFF_LIMIT = 60_000
PRINT_LOCK = threading.Lock()
BEAT_SECONDS = 3
EVENTS_SCHEMA = "1"  # bump when a field of an events.ndjson line changes meaning or goes away
EVENTS_LOCK = threading.Lock()
FOLLOW_SECONDS = 0.5
BAD_DEP = {"parked", "rejected", "error", "changed"}
HUMAN_ONLY = {"approve", "answer", "reject", "accept", "protect"}
TEST_SUFFIXES = (".test.js", ".test.mjs", ".test.ts", "_test.py", "_test.go", ".spec.ts", ".spec.js")

# Builders run isolated from the user's personal settings, hooks and MCP servers,
# so a night run behaves the same on every machine.
CLAUDE = ["claude", "-p", "--permission-mode", "auto", "--output-format", "stream-json", "--verbose",
          "--setting-sources", "project,local", "--strict-mcp-config"]

# The tech lead's files: only the tech lead changes them, the agents read them.
DEFAULT_INPUTS = ["PRODUCT.md", "DESIGN.md", "ARCHITECTURE.md", "AGENTS.md", "CLAUDE.md", "design/"]

DEFAULT_CONFIG = {
    "base": "dev",
    "promotion": ["staging", "main"],
    "project_inputs": DEFAULT_INPUTS,
    "acceptance": "node --test {tests}",
    "check": "",
    "max_parallel": 3,
    "max_attempts": 6,
    "max_cost_usd": 10.0,
    "max_diff_lines": 400,
    "step_timeout_s": 1800,
    "test_timeout_s": 600,
    "agents": {"builder": CLAUDE, "reviewer": CLAUDE + ["--model", "sonnet"]},
}

CLAUDE_DENY = [
    "Edit(**/tests/acceptance/**)", "Write(**/tests/acceptance/**)",
    "Edit(**/.stip/specs/**)", "Write(**/.stip/specs/**)",
    "Bash(*stip.py answer*)", "Bash(*stip.py accept*)", "Bash(gh pr merge*)", "Bash(*stip.py protect*)",
]
# The human may approve or reject by saying so in the chat, so the project no longer denies these two:
# `init` removes them where an older version wrote them. Agents started by the engine still get them.
CHAT_DECISIONS = ["Bash(*stip.py approve*)", "Bash(*stip.py reject*)"]
AGENT_DENY = CHAT_DECISIONS + [r for r in CLAUDE_DENY if r.startswith("Bash(")]

GITIGNORE = [".stip/state/", ".stip/drafts/", ".stip/worktrees/", ".stip/run.lock", ".stip/__pycache__/"]


class StipError(Exception):
    pass


# ---------- processes --------------------------------------------------------

class Result:
    def __init__(self, code: int, out: str, err: str, timed_out: bool, seconds: float) -> None:
        self.code, self.out, self.err, self.timed_out, self.seconds = code, out, err, timed_out, seconds


def kill_group(pid: int) -> None:
    """Stop a process group: TERM, then KILL if it is still there."""
    if os.name != "posix":
        return
    for sig, pause in ((signal.SIGTERM, 2.0), (signal.SIGKILL, 0.0)):
        try:
            os.killpg(pid, sig)
        except (ProcessLookupError, PermissionError):
            return
        deadline = time.time() + pause
        while time.time() < deadline:
            try:
                os.killpg(pid, 0)
            except (ProcessLookupError, PermissionError):
                return
            time.sleep(0.1)


def run(cmd, cwd: Path, timeout: float | None = None, shell: bool = False,
        stdin_text: str | None = None, env: dict | None = None, on_line=None) -> Result:
    """Run a command in its own process group. When it ends or times out, the
    group is stopped, so a server an agent or a test started cannot outlive
    it, and nothing outside the group is touched. `on_line` receives each
    stdout line as it arrives."""
    t0 = time.time()
    p = subprocess.Popen(cmd, cwd=str(cwd), shell=shell, text=True, env=env,
                         stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         start_new_session=os.name == "posix")
    out_lines: list[str] = []
    err_chunks: list[str] = []

    def pump_out() -> None:
        for line in p.stdout:
            out_lines.append(line)
            if on_line:
                try:
                    on_line(line)
                except Exception:  # noqa: BLE001 - a display hook must never break a step
                    pass

    pumps = [threading.Thread(target=pump_out, daemon=True),
             threading.Thread(target=lambda: err_chunks.append(p.stderr.read()), daemon=True)]
    for th in pumps:
        th.start()
    if stdin_text is not None:
        try:
            p.stdin.write(stdin_text)
            p.stdin.close()
        except (BrokenPipeError, OSError):
            pass
    timed_out = False
    try:
        p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        if os.name == "posix":
            kill_group(p.pid)
        else:
            p.kill()
        p.wait()
    finally:
        if os.name == "posix":
            kill_group(p.pid)
    for th in pumps:
        th.join(timeout=10)
    code = 124 if timed_out else p.returncode
    return Result(code, "".join(out_lines), "".join(err_chunks), timed_out, time.time() - t0)


def git(cwd: Path, *args: str, check: bool = True) -> str:
    r = run(["git", *args], cwd)
    if check and r.code != 0:
        raise StipError(f"git {' '.join(args)} failed:\n{r.err.strip()}")
    return r.out.strip()


def main_root() -> Path:
    r = run(["git", "worktree", "list", "--porcelain"], Path.cwd())
    if r.code != 0:
        raise StipError("Not inside a git repository.")
    for line in r.out.splitlines():
        if line.startswith("worktree "):
            return Path(line[len("worktree "):])
    raise StipError("Repository not found.")


def checkout_root() -> Path:
    """The checkout the command is called from: a worktree is its own checkout."""
    r = run(["git", "rev-parse", "--show-toplevel"], Path.cwd())
    if r.code != 0 or not r.out.strip():
        raise StipError("Not inside a git repository.")
    return Path(r.out.strip())


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def tail(text: str, n: int = TAIL) -> str:
    return text if len(text) <= n else "…" + text[-n:]


def say(msg: str) -> None:
    with PRINT_LOCK:
        print(f"[{time.strftime('%H:%M')}] {msg}", flush=True)


def last_json(text: str, key: str) -> dict | None:
    """The last JSON object in `text` that has `key`. Agents end their reply
    with one; a reply without it is treated as having said nothing."""
    dec = json.JSONDecoder()
    i = len(text)
    while True:
        i = text.rfind("{", 0, i)
        if i < 0:
            return None
        try:
            obj, _ = dec.raw_decode(text[i:])
        except ValueError:
            continue
        if isinstance(obj, dict) and key in obj:
            return obj


def overlaps(a: list[str], b: list[str]) -> bool:
    """Two specs collide when they own the same path, or one owns a parent of
    the other's path. A glob claims the directory it starts in. A spec that
    lists no files collides with everything."""
    if not a or not b:
        return True

    def norm(x: str) -> str:
        x = x.strip().removeprefix("./")
        cut = min((i for i, ch in enumerate(x) if ch in "*?["), default=len(x))
        if cut < len(x):
            x = x[:cut].rsplit("/", 1)[0] if "/" in x[:cut] else ""
        return x.rstrip("/")

    for x in map(norm, a):
        for y in map(norm, b):
            if not x or not y or x == y or x.startswith(y + "/") or y.startswith(x + "/"):
                return True
    return False


AC_LINE = re.compile(r"^\s*[-*]\s*\**(AC-\d+)\**\s*[:.)\u2014-]?\s*(.*)$")
TAP_AC = re.compile(r"^\s*(not ok|ok)\s+\d+\s+-\s+(AC-\d+)\b", re.M)
PYTEST_AC = re.compile(r"(AC[-_]\d+)\S*\s+(PASSED|FAILED|ERROR)", re.I)
GO_AC = re.compile(r"--- (PASS|FAIL): \S*?(AC_?\d+)", re.I)


def contract_criteria(text: str) -> list[dict]:
    """The acceptance criteria of a contract: lines such as `- AC-1: When ...`."""
    out, seen = [], set()
    for line in text.splitlines():
        m = AC_LINE.match(line)
        if m and m.group(1) not in seen:
            seen.add(m.group(1))
            out.append({"id": m.group(1), "text": m.group(2).strip()})
    return out


def criteria_results(output: str, code: int, ids: list[str]) -> dict[str, bool]:
    """Which criteria passed, read from the test runner's output (TAP, pytest
    -v, go test -v; tests are named after their criterion). When the runner
    names none, an exit code of 0 proves them all and anything else proves
    nothing."""
    res: dict[str, bool] = {}

    def mark(ac: str, ok: bool) -> None:
        ac = ac.upper().replace("_", "-")
        if not ac.startswith("AC-"):
            ac = "AC-" + ac[2:]
        res[ac] = res.get(ac, True) and ok

    for verdict, ac in TAP_AC.findall(output):
        mark(ac, verdict == "ok")
    for ac, verdict in PYTEST_AC.findall(output):
        mark(ac, verdict.upper() == "PASSED")
    for verdict, ac in GO_AC.findall(output):
        mark(ac, verdict.upper() == "PASS")
    if not res and code == 0:
        res = {i: True for i in ids}
    return res


def activity_of(event: dict, cwd: Path) -> str | None:
    """One line saying what a streaming agent is doing, from one of its events."""
    if event.get("type") != "assistant":
        return None
    for item in reversed((event.get("message") or {}).get("content") or []):
        if item.get("type") == "tool_use":
            inp = item.get("input") or {}
            target = str(inp.get("file_path") or inp.get("path") or inp.get("command") or inp.get("pattern")
                         or inp.get("description") or inp.get("url") or "")
            if target.startswith(str(cwd) + "/"):
                target = target[len(str(cwd)) + 1:]
            return f"{item.get('name', 'tool')} {' '.join(target.split())}"[:160]
        if item.get("type") == "text" and str(item.get("text", "")).strip():
            return "says: " + str(item["text"]).strip().splitlines()[0][:150]
    return None


def write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    os.replace(tmp, path)


# ---------- event stream -------------------------------------------------------
# .stip/state/events.ndjson: one JSON line per state change, in sbx-burner's
# envelope (schema_version, type, seq, ts, run_id). `seq` counts the lines from
# 0 and serves as a cursor.

def event_of(line: bytes | str) -> dict | None:
    """The event on one line of the stream, or None when the line is not one (torn, empty, not an object)."""
    try:
        obj = json.loads(line)
    except ValueError:  # includes bytes that are not UTF-8
        return None
    return obj if isinstance(obj, dict) else None


def event_seq(event: dict | None) -> int | None:
    seq = (event or {}).get("seq")
    return seq if isinstance(seq, int) and not isinstance(seq, bool) else None


def next_seq(fd: int, size: int) -> int:
    """The seq after the last valid line, read from the end of the file."""
    chunk = 8192
    while size:
        start = max(0, size - chunk)
        data = os.pread(fd, size - start, start)
        lines = data.split(b"\n")
        if start:  # the first piece may be the end of a line cut by the chunk
            lines = lines[1:]
        for line in reversed(lines):
            seq = event_seq(event_of(line)) if line.strip() else None
            if seq is not None:
                return seq + 1
        if not start:
            break
        chunk *= 4
    return 0


def append_event(path: Path, run_id: str | None, kind: str, **fields) -> dict:
    """Append one line to the event stream. The file lock keeps `seq`
    consecutive across threads and processes, and the line goes out in a
    single write, on a new line even when a crash left a torn one behind."""
    with EVENTS_LOCK:
        fd = os.open(path, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            if fcntl:
                fcntl.flock(fd, fcntl.LOCK_EX)
            size = os.fstat(fd).st_size
            event = {"schema_version": EVENTS_SCHEMA, "type": kind, "seq": next_seq(fd, size),
                     "ts": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                     "run_id": run_id, **fields}
            torn = bool(size) and os.pread(fd, 1, size - 1) != b"\n"
            os.write(fd, (("\n" if torn else "") + json.dumps(event, ensure_ascii=False) + "\n").encode())
            return event
        finally:
            os.close(fd)  # closing releases the lock


def outside_instructions(root: Path) -> list[str]:
    """Instruction files Claude Code would load from the folders above the
    repository (a home folder's .claude/CLAUDE.md, for instance). A night run
    must follow the repository's instructions only."""
    names = ("CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md", "AGENTS.md")
    found = [anc / n for anc in root.parents for n in names]
    found.append(Path.home() / ".claude" / "CLAUDE.md")
    return sorted({str(f) for f in found if f.is_file()})


# ---------- project inputs -----------------------------------------------------
# A spec cites the project inputs it relies on in spec.json "inputs": "FILE" for
# a whole file, "FILE#anchor" for one section. The engine reads cited texts from
# the base branch, records their hashes at approval, passes them to the agents,
# and holds a spec whose cited text changed since.

HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_BLOBS: dict[tuple[str, str], str | None] = {}  # (commit, path) -> text: a commit never changes


def anchor(title: str) -> str:
    """GitHub's anchor for a heading: lowercase, punctuation dropped, spaces turned into hyphens."""
    return re.sub(r"[^\w\- ]", "", title.strip().lower()).replace(" ", "-")


def split_frontmatter(text: str) -> tuple[str, str]:
    """(frontmatter, body): the YAML frontmatter, fences included, when the file opens with one."""
    lines = text.splitlines(keepends=True)
    if lines and lines[0].rstrip() == "---":
        for i in range(1, len(lines)):
            if lines[i].rstrip() in ("---", "..."):
                return "".join(lines[:i + 1]), "".join(lines[i + 1:])
    return "", text


def sections(body: str) -> list[tuple[str, str]]:
    """(anchor, text) for each heading outside code fences. A section runs to the
    next heading of the same or a higher level."""
    lines = body.splitlines(keepends=True)
    heads, fence = [], ""
    for i, line in enumerate(lines):
        m = FENCE.match(line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) \
                    and not line.strip().strip(fence[0]):
                fence = ""
            continue
        if m:
            fence = m.group(1)
            continue
        h = HEADING.match(line.rstrip("\r\n"))
        if h:
            heads.append((len(h.group(1)), anchor(h.group(2)), i))
    out = []
    for k, (level, a, start) in enumerate(heads):
        end = next((i for lv, _, i in heads[k + 1:] if lv <= level), len(lines))
        out.append((a, "".join(lines[start:end])))
    return out


def blob(root: Path, commit: str, path: str) -> str | None:
    """A file's text at a commit, or None when it is not a file there."""
    key = (commit, path)
    if key not in _BLOBS:
        r = subprocess.run(["git", "cat-file", "blob", f"{commit}:{path}"], cwd=root, capture_output=True)
        _BLOBS[key] = r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None
    return _BLOBS[key]


def cited_text(text: str, frag: str) -> tuple[str | None, str]:
    """(text, problem): the whole file, or the cited section plus the file's frontmatter."""
    if not frag:
        return text, ""
    front, body = split_frontmatter(text)
    hits = [sec for a, sec in sections(body) if a == frag]
    if not hits:
        return None, "no heading has this anchor"
    if len(hits) > 1:
        return None, f"{len(hits)} headings share this anchor"
    return front + hits[0], ""


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def changed_note(stale: list[str], base: str) -> str:
    return f"{', '.join(stale)} changed on {base} since approval: read it, then approve the spec again"


# ---------- project ----------------------------------------------------------

class Stip:
    def __init__(self, root: Path | None = None, state: bool = True) -> None:
        """`root` is the main checkout unless given. `state=False` leaves
        .stip/state alone, for commands that run in a fresh clone."""
        self.root = root or main_root()
        self.dir = self.root / ".stip"
        cfg_path = self.dir / "config.json"
        if not cfg_path.exists():
            raise StipError("No .stip/config.json here. Run: python3 <path-to>/stip.py init")
        user = json.loads(cfg_path.read_text())
        self.cfg = {**DEFAULT_CONFIG, **user,
                    "agents": {**DEFAULT_CONFIG["agents"], **user.get("agents", {})}}
        self.base = self.cfg["base"]
        self.max_parallel = int(self.cfg["max_parallel"])
        self.state_dir = self.dir / "state"
        if state:
            self.state_dir.mkdir(parents=True, exist_ok=True)
        self.events_path = self.state_dir / "events.ndjson"
        self.run_id: str | None = None  # set by `run`, so the lines it writes carry it

    def draft(self, sid: str) -> Path:
        return self.dir / "drafts" / sid

    def worktree(self, sid: str) -> Path:
        return self.dir / "worktrees" / sid

    def state_path(self, sid: str) -> Path:
        return self.state_dir / f"{sid}.json"

    def load(self, sid: str, must: bool = True) -> dict:
        p = self.state_path(sid)
        if not p.exists():
            if must:
                raise StipError(f"Unknown spec, or not approved yet: {sid}")
            return {}
        return json.loads(p.read_text())

    def save(self, sid: str, st: dict, event: str, said: str | None = None) -> None:
        """Add one history entry and write the state. `said` keeps the human's own words behind a decision."""
        st.setdefault("history", []).append({"at": now(), "event": event, **({"said": said} if said else {})})
        write_json(self.state_path(sid), st)
        self.emit("spec", id=sid, event=event, status=st.get("status"))

    def emit(self, kind: str, **fields) -> None:
        """One line on the event stream. The stream reports the state, it never
        decides it: a failed append is reported and the engine goes on."""
        try:
            append_event(self.events_path, self.run_id, kind, **fields)
        except OSError as e:
            print(f"stip: event not written to {self.events_path}: {e}", file=sys.stderr)

    def contract_text(self, sid: str, st: dict | None = None) -> str:
        """The contract as approved: from the spec's worktree, the base branch, or the draft."""
        st = st or {}
        for p in ([Path(st["worktree"]) / ".stip" / "specs" / sid / "contract.md"] if st.get("worktree") else []) + [
                self.dir / "specs" / sid / "contract.md", self.draft(sid) / "contract.md"]:
            if p.exists():
                return p.read_text()
        return ""

    def all_states(self) -> list[dict]:
        return [json.loads(p.read_text()) for p in sorted(self.state_dir.glob("*.json"))]

    # The contract is the same set of files in the draft and in the worktree.
    def contract_files(self, sid: str, wt: Path | None = None) -> list[tuple[str, Path]]:
        if wt is None:
            d = self.draft(sid)
            spec_dir, tdir = d, d / "tests"
        else:
            spec_dir, tdir = wt / ".stip" / "specs" / sid, wt / "tests" / "acceptance" / sid
        files = [("contract.md", spec_dir / "contract.md"), ("spec.json", spec_dir / "spec.json")]
        if tdir.exists():
            files += [(f"tests/{p.relative_to(tdir).as_posix()}", p)
                      for p in sorted(tdir.rglob("*")) if p.is_file() and "__pycache__" not in p.parts]
        return files

    @staticmethod
    def digest(files: list[tuple[str, Path]]) -> str:
        h = hashlib.sha256()
        for name, path in files:
            h.update(name.encode() + b"\0")
            h.update(path.read_bytes() if path.exists() else b"<missing>")
            h.update(b"\0")
        return h.hexdigest()

    def spec_json(self, sid: str, wt: Path | None = None) -> dict:
        p = (wt / ".stip" / "specs" / sid / "spec.json") if wt else (self.draft(sid) / "spec.json")
        try:
            return json.loads(p.read_text())
        except (OSError, ValueError) as e:
            raise StipError(f"Cannot read {p}: {e}") from e

    # Project inputs -----------------------------------------------------------
    def project_inputs(self) -> list[str]:
        return [str(p) for p in self.cfg.get("project_inputs", DEFAULT_INPUTS) if str(p).strip()]

    @staticmethod
    def citations(spec: dict) -> list[str]:
        return [str(c).strip() for c in spec.get("inputs") or [] if str(c).strip()]

    def read_citations(self, citations: list[str], commit: str) -> tuple[dict[str, str], dict[str, str]]:
        """({citation: text}, {citation: problem}), read at `commit`."""
        texts, problems = {}, {}
        for c in citations:
            path, _, frag = c.partition("#")
            raw = blob(self.root, commit, path)
            if raw is None:
                problems[c] = f"{path} is not on {self.base}"
                continue
            text, why = cited_text(raw, frag)
            if text is None:
                problems[c] = why
            else:
                texts[c] = text
        return texts, problems

    def stale_inputs(self, st: dict) -> list[str]:
        """The citations whose text on the base branch no longer matches the approval."""
        recorded = st.get("inputs") or {}
        if not recorded:
            return []
        try:
            commit = git(self.root, "rev-parse", "--verify", "-q", self.base)
        except StipError:
            return []
        texts, _ = self.read_citations(list(recorded), commit)
        return [c for c, h in recorded.items() if c not in texts or text_hash(texts[c]) != h]

    def cited_block(self, spec: dict, commit: str) -> str:
        """The cited texts for an agent's prompt, read at the commit the spec started from."""
        texts, _ = self.read_citations(self.citations(spec), commit)
        if not texts:
            return ""
        parts = [f"===== {c} =====\n{t.rstrip()}\n" for c, t in texts.items()]
        return ("The project inputs this spec relies on (written by the tech lead; follow them):\n\n"
                + "\n".join(parts) + "===== end of the project inputs =====\n")

    def acceptance_cmd(self, spec: dict, tests_dir: Path, cwd: Path) -> str:
        """`{tests}` expands to the test files (runners such as `node --test`
        take files, not directories), `{dir}` to the directory, both relative
        to cwd."""
        cmd = spec.get("acceptance") or self.cfg["acceptance"]
        files = sorted(p for p in tests_dir.rglob("*") if p.is_file() and p.name.endswith(TEST_SUFFIXES))
        rel = lambda p: shlex.quote(os.path.relpath(p, cwd))
        return (cmd.replace("{tests}", " ".join(rel(p) for p in files or [tests_dir]))
                   .replace("{dir}", rel(tests_dir)))

    def branches(self) -> list[str]:
        """The base, then the promotion branches above it, each once."""
        promotion = self.cfg.get("promotion")
        if isinstance(promotion, str):
            promotion = [promotion]
        return list(dict.fromkeys(str(b).strip() for b in [self.base, *(promotion or [])] if str(b).strip()))

    # Agents ---------------------------------------------------------------
    def agent(self, role: str, prompt: str, cwd: Path, sid: str, kind: str) -> dict:
        """Start one agent process for one step and keep a record of it:
        prompt, command, output, duration, cost."""
        cmd = list(self.cfg["agents"][role])
        steps = self.state_dir / sid / "steps"
        steps.mkdir(parents=True, exist_ok=True)
        sdir = steps / f"{len(list(steps.iterdir())) + 1:02d}-{kind}"
        sdir.mkdir()
        (sdir / "prompt.md").write_text(prompt)
        if Path(cmd[0]).name == "claude":
            # an agent never decides for the human: denied here, and refused again under STIP_AGENT
            cmd = with_agent_deny(cmd, cwd, role,
                                  outside_instructions(self.root) if self.cfg.get("isolate", True) else None)
        via_file = any("{prompt_file}" in c for c in cmd)
        cmd = [c.replace("{prompt_file}", str(sdir / "prompt.md")) for c in cmd]
        (sdir / "command.txt").write_text(shlex.join(cmd) + ("" if via_file else " < prompt.md") + "\n")
        if not shutil.which(cmd[0]):
            raise StipError(f"Agent command not found: {cmd[0]} (agents.{role} in .stip/config.json)")
        env = {**os.environ, "STIP_AGENT": role, "STIP_SPEC": sid}
        started = now()
        live_path = self.state_dir / sid / "live.json"
        live = {"step": sdir.name, "role": role, "kind": kind, "started": started, "activity": "starting",
                "at": started, "events": 0, "ended": None}
        write_json(live_path, live)

        def on_line(line: str) -> None:
            try:
                event = json.loads(line)
            except ValueError:
                return
            live["events"] += 1
            what = activity_of(event, cwd) if isinstance(event, dict) else None
            if what:
                live.update(activity=what, at=now())
                write_json(live_path, live)

        r = run(cmd, cwd, timeout=float(self.cfg["step_timeout_s"]),
                stdin_text=None if via_file else prompt, env=env, on_line=on_line)
        live.update(ended=now(), activity="timed out" if r.timed_out else "finished")
        write_json(live_path, live)
        (sdir / "output.txt").write_text(r.out + (f"\n--- stderr ---\n{r.err}" if r.err.strip() else ""))
        text, cost, session = r.out, 0.0, None
        candidates = [r.out] + [ln for ln in reversed(r.out.splitlines()) if '"result"' in ln]
        for blob in candidates:
            try:
                d = json.loads(blob)
            except ValueError:
                continue
            if isinstance(d, dict) and "result" in d:
                text, cost, session = str(d.get("result") or ""), float(d.get("total_cost_usd") or 0), d.get("session_id")
                break
        meta = {"role": role, "kind": kind, "started": started, "seconds": round(r.seconds, 1),
                "exit": r.code, "timed_out": r.timed_out, "cost_usd": cost, "session_id": session}
        (sdir / "meta.json").write_text(json.dumps(meta, indent=2))
        return {"text": text, "code": r.code, "timed_out": r.timed_out, "cost": cost,
                "seconds": r.seconds, "err": r.err, "step": sdir.name}


def with_agent_deny(cmd: list[str], cwd: Path, role: str, excludes: list[str] | None) -> list[str]:
    """The claude command with the deny rules for the human's commands in its
    `--settings`. Settings the command already carries (JSON or a file, as
    `--settings X` or `--settings=X`) are kept and the rules are added to
    them, so an agent with its own settings is no less blocked. `excludes`
    is only set when the engine writes the settings itself."""
    at = next((i for i, c in enumerate(cmd) if c == "--settings" or c.startswith("--settings=")), None)
    if at is None:
        settings: dict = {"permissions": {"deny": list(AGENT_DENY)}}
        if excludes is not None:
            settings["claudeMdExcludes"] = excludes
        return cmd + ["--settings", json.dumps(settings)]
    split = cmd[at] == "--settings"
    value = (cmd[at + 1] if at + 1 < len(cmd) else "") if split else cmd[at].split("=", 1)[1]
    why = f"agents.{role} in .stip/config.json: cannot add the deny rules for the human's commands to --settings"
    try:
        settings = json.loads(value if value.lstrip().startswith("{") else (cwd / value).read_text())
    except (OSError, ValueError) as e:
        raise StipError(f"{why} {value!r} ({e}). Give it as JSON or as a readable JSON file.")
    perms = settings.setdefault("permissions", {}) if isinstance(settings, dict) else None
    if not isinstance(perms, dict) or not isinstance(perms.setdefault("deny", []), list):
        raise StipError(f"{why} {value!r}: it must be a JSON object whose permissions.deny is a list.")
    perms["deny"] += [r for r in AGENT_DENY if r not in perms["deny"]]
    return cmd[:at] + ["--settings", json.dumps(settings)] + cmd[at + (2 if split else 1):]


# ---------- define ------------------------------------------------------------

CONTRACT_TEMPLATE = """# {sid}: {title}

## Why
<the real problem, for whom, and what happens if we do nothing>

## Scope
- <what this spec delivers>

## Out of scope
- <what it deliberately does not do>

## Acceptance criteria (EARS)
- AC-1: When <trigger>, the system shall <observable response>.
- AC-2: If <failure condition>, then the system shall <response>.

## Builders' latitude
- Decide alone: <naming, internal structure, reversible choices inside the owned files>
- Park: <scope, public API, data migration, new dependency, security>

## Risks and rollback
- <risk>: <mitigation>
- Rollback: <revert the merge, flag, etc.>
"""


def cmd_new(s: Stip, a) -> None:
    d = s.draft(a.id)
    if d.exists():
        raise StipError(f"Draft already exists: {d.relative_to(s.root)}")
    (d / "tests").mkdir(parents=True)
    (d / "contract.md").write_text(CONTRACT_TEMPLATE.format(sid=a.id, title=a.title))
    spec = {"id": a.id, "title": a.title, "acceptance": s.cfg["acceptance"], "depends_on": [],
            "files": [], "docs": ["README.md"], "risk": "low", "max_attempts": s.cfg["max_attempts"],
            "max_cost_usd": s.cfg["max_cost_usd"], "questions": [], "try": {"command": "", "scenarios": []}}
    (d / "spec.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n")
    print(f"Draft created: {d.relative_to(s.root)} (contract.md, spec.json, tests/)")


def run_draft_tests(s: Stip, sid: str) -> tuple[Result, str]:
    cmd = s.acceptance_cmd(s.spec_json(sid), s.draft(sid) / "tests", s.root)
    return run(cmd, s.root, timeout=float(s.cfg["test_timeout_s"]), shell=True), cmd


def cmd_draft_test(s: Stip, a) -> None:
    r, cmd = run_draft_tests(s, a.id)
    print(tail(r.out + r.err))
    print(f"\n[draft-test] {cmd} -> exit {r.code}")
    sys.exit(r.code)


def cmd_approve(s: Stip, a) -> None:
    d = s.draft(a.id)
    if not d.exists():
        raise StipError(f"No draft for {a.id}.")
    spec = s.spec_json(a.id)
    contract = (d / "contract.md").read_text()
    problems = []
    if len(contract.strip()) < 80:
        problems.append("contract.md is empty")
    if "<trigger>" in contract or "<observable response>" in contract:
        problems.append("contract.md still holds the template")
    if not any(p.is_file() for p in (d / "tests").rglob("*")):
        problems.append("no acceptance test in tests/")
    if spec.get("questions"):
        problems.append(f"open questions: {spec['questions']}")
    for dep in spec.get("depends_on", []):
        if not s.state_path(dep).exists() and not s.draft(dep).exists():
            problems.append(f"unknown dependency: {dep}")
    st = s.load(a.id, must=False)
    if st.get("status") in {"building", "pr", "merged"}:
        problems.append(f"{a.id} is already {st['status']}")
    inputs = s.project_inputs()
    owned = [e for e in list(spec.get("files") or []) + list(spec.get("docs") or [])
             if inputs and overlaps([e], inputs)]
    if owned:
        problems.append("only the tech lead changes the project inputs (" + ", ".join(inputs) + "): remove "
                        + ", ".join(owned) + " from files and docs")
    cites, recorded = s.citations(spec), {}
    if cites:
        commit = git(s.root, "rev-parse", "--verify", "-q", s.base, check=False)
        texts, bad = s.read_citations(cites, commit) if commit else ({}, {c: f"no {s.base} branch" for c in cites})
        for c, why in bad.items():
            local = s.root / c.partition("#")[0]
            hint = f": commit it to {s.base} first" if why.endswith(f"is not on {s.base}") and local.is_file() else ""
            problems.append(f"citation {c}: {why}{hint}")
        for path in dict.fromkeys(c.partition("#")[0] for c in cites):
            on_base, local = blob(s.root, commit, path) if commit else None, s.root / path
            if on_base is not None and local.is_file() and local.read_text(errors="replace") != on_base:
                problems.append(f"{path} has changes that are not on {s.base}: commit it to {s.base} first, "
                                "since the builders read it from there")
        recorded = {c: text_hash(t) for c, t in texts.items()}
    if not problems:
        r, cmd = run_draft_tests(s, a.id)
        if r.code == 0:
            problems.append(f"the acceptance tests already pass ({cmd}): there is nothing to build")
    if problems:
        raise StipError("Approval refused:\n- " + "\n- ".join(problems))
    st.update({"id": a.id, "title": spec.get("title", a.id), "status": "approved",
               "hash": s.digest(s.contract_files(a.id)), "approved_at": now(),
               "attempts": 0, "cost_usd": 0.0, "depends_on": spec.get("depends_on", []),
               # docs are written too, so they are claimed like code; no files listed means "runs alone"
               "files": sorted(set(spec.get("files", [])) | set(spec.get("docs", []))) if spec.get("files") else [],
               "max_attempts": int(spec.get("max_attempts", s.cfg["max_attempts"])),
               "max_cost_usd": float(spec.get("max_cost_usd", s.cfg["max_cost_usd"])),
               "criteria": contract_criteria(contract), "group": spec.get("group") or a.id,
               "inputs": recorded})
    st.pop("changed_inputs", None)
    s.save(a.id, st, "approved", a.said)
    alone = "" if spec.get("files") else " It lists no files, so it will be built alone."
    print(f"Contract {a.id} approved. The next run builds it.{alone}")
    if recorded:
        print(f"Citations recorded, read on {s.base}:\n" + "\n".join(f"- {c}" for c in recorded))


def cmd_answer(s: Stip, a) -> None:
    st = s.load(a.id)
    st.setdefault("answers", []).append({"at": now(), "text": a.text})
    if st.get("status") == "parked":
        st["status"] = "resume"
    s.save(a.id, st, "answered")
    print(f"Answer recorded for {a.id} (status: {st['status']}).")


def cmd_reject(s: Stip, a) -> None:
    st = s.load(a.id)
    st["status"] = "rejected"
    st["rejection"] = a.reason
    s.save(a.id, st, "rejected", a.said)
    print(f"{a.id} sent back to the contract: {a.reason}")


# ---------- schedule -----------------------------------------------------------

def dep_ready(st: dict) -> bool:
    return st.get("status") == "merged" or (st.get("status") == "pr" and bool(st.get("proven")))


def chain_below(states: dict, sid: str) -> set[str]:
    """Every spec this one depends on, directly or through its dependencies."""
    seen: set[str] = set()
    todo = list(states.get(sid, {}).get("depends_on", []))
    while todo:
        d = todo.pop()
        if d not in seen:
            seen.add(d)
            todo += states.get(d, {}).get("depends_on", [])
    return seen


def schedule(s: Stip, running: set[str] = frozenset()) -> tuple[list[str], dict[str, str]]:
    """Specs that can start now, in order, and why the others wait. Resumed
    specs come first, then approved ones by approval time. A spec starts when
    its dependencies are proven, when it touches no file owned by another
    unmerged branch, and when a slot is free."""
    states = {st["id"]: st for st in s.all_states()}
    busy = {sid for sid, st in states.items() if st["status"] == "building"} | set(running)
    slots = s.max_parallel - len(busy)
    claimed = [(sid, st.get("files", [])) for sid, st in states.items()
               if st.get("branch") and st["status"] not in {"merged", "rejected"}]
    resumed = [st for st in states.values() if st["status"] == "resume" and st["id"] not in running]
    approved = sorted((st for st in states.values() if st["status"] == "approved"),
                      key=lambda x: x.get("approved_at", ""))
    ready: list[str] = []
    waiting: dict[str, str] = {}
    for st in resumed + approved:
        sid, deps = st["id"], st.get("depends_on", [])
        if st["status"] == "approved":
            stale = s.stale_inputs(st)
            if stale:
                waiting[sid] = changed_note(stale, s.base)
                continue
            pending =[d for d in deps if not dep_ready(states.get(d, {}))]
            if pending:
                stuck = [d for d in pending if states.get(d, {}).get("status") in BAD_DEP
                         or (states.get(d, {}).get("status") == "pr" and not states[d].get("proven"))]
                label = "blocked by " if stuck else "waits for "
                waiting[sid] = label + ", ".join(
                    f"{d} ({states.get(d, {}).get('status', 'not approved')}"
                    f"{', not proven' if states.get(d, {}).get('status') == 'pr' else ''})" for d in (stuck or pending))
                continue
            unmerged = [d for d in deps if states[d]["status"] != "merged"]
            if len(unmerged) > 1:
                waiting[sid] = f"stacks on one unmerged dependency at most: merge {', '.join(unmerged[1:])}"
                continue
            below = chain_below(states, sid)  # a stacked branch already holds their work
            clash = [owner for owner, files in claimed
                     if owner != sid and owner not in below and overlaps(st.get("files", []), files)]
            if clash:
                waiting[sid] = f"shares files with {', '.join(clash)}: starts once that is merged"
                continue
        if len(ready) >= slots:
            waiting[sid] = "no free slot"
            continue
        ready.append(sid)
        claimed.append((sid, st.get("files", [])))
    return ready, waiting


# ---------- build ----------------------------------------------------------------

BUILDER_PROMPT = """You are a builder on an unattended Stip run. Nobody can answer a question before the morning, so never wait for one.

Spec: {sid} ({title})
Worktree: {wt}
Work only in this worktree, on branch {branch}. Do not push or merge.

The contract is .stip/specs/{sid}/contract.md and the acceptance tests are in tests/acceptance/{sid}/. Both are locked: the engine checks their hash and restores them if they change.
Acceptance command: {acceptance}
Repository checks: {check}
Files this spec owns: {files}
Docs to update: {docs}
Project inputs, locked (only the tech lead changes them; the engine undoes any change): {locked}

{cited}{situation}

What to do:
1. Read the contract and the acceptance tests.
2. Build test-first, in small commits with conventional messages. Fix the code, never the acceptance tests.
3. Run the acceptance command and the repository checks yourself until both pass.
4. Update the docs listed above so a user can use the feature, then commit everything.
5. Inside the contract's latitude, decide. Outside it (scope, public API, data migration, new dependency, security), stop and park with your question.

Stay inside this repository: do not contact people or outside services. Stop the processes you start, by their PID; never use pkill or killall.

End your reply with this JSON object, alone on the last lines:
{{"status": "done" or "park", "decisions": [{{"decision": "what you chose", "why": "one short reason"}}], "question": "only when parking: the question and your recommended answer"}}
Keep each decision to one line.
"""

REVIEWER_PROMPT = """You are a fresh reviewer: you did not write this code. Read the contract and the diff, then report the real problems.

Spec: {sid} ({title})
Worktree: {wt}

Contract:
{contract}

{cited}Diff against {base} ({lines} changed lines outside the contract and its tests):
```diff
{diff}
```

You may read files in the worktree for context. Do not change any file.
Look for behaviour that breaks a criterion, unhandled failure paths, security holes, data loss, and code a maintainer would struggle with. Give file:line evidence, worst first, with at most five style nits.

End your reply with this JSON object, alone on the last lines:
{{"verdict": "ok" or "changes", "findings": [{{"where": "file:line", "problem": "what is wrong and why", "severity": "high, medium, low or nit"}}]}}
"""


def start_spec(s: Stip, sid: str) -> dict:
    """Create the spec's branch and worktree with the approved contract and
    tests committed, or reopen a resumed spec. Runs in the main thread."""
    st = s.load(sid)
    if st["status"] == "resume":
        st["status"] = "building"
        s.save(sid, st, "resumed")
        return st
    if s.digest(s.contract_files(sid)) != st["hash"]:
        st["status"] = "changed"
        s.save(sid, st, "draft changed since approval")
        raise StipError(f"{sid}: the draft changed since approval. Review it, then approve it again.")
    states = {x["id"]: x for x in s.all_states()}
    unmerged = [d for d in st.get("depends_on", []) if states.get(d, {}).get("status") != "merged"]
    base = f"bot/{unmerged[0]}" if unmerged else s.base
    branch, wt = f"bot/{sid}", s.worktree(sid)
    if git(s.root, "branch", "--list", branch):
        raise StipError(f"{sid}: branch {branch} already exists. Delete it or reject the spec.")
    git(s.root, "worktree", "add", "-q", "-b", branch, str(wt), base)
    spec_dir = wt / ".stip" / "specs" / sid
    spec_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(s.draft(sid) / "contract.md", spec_dir / "contract.md")
    shutil.copy2(s.draft(sid) / "spec.json", spec_dir / "spec.json")
    shutil.copytree(s.draft(sid) / "tests", wt / "tests" / "acceptance" / sid, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
    git(wt, "add", "-A")
    git(wt, "commit", "-q", "-m", f"chore({sid}): approved contract and acceptance tests")
    st.update({"status": "building", "branch": branch, "base": base, "worktree": str(wt),
               "base_commit": git(wt, "rev-parse", base), "spec_commit": git(wt, "rev-parse", "HEAD"),
               "started_at": now()})
    s.save(sid, st, f"started on {base}")
    return st


def contract_paths(sid: str) -> list[str]:
    return [f".stip/specs/{sid}", f"tests/acceptance/{sid}"]


def restore_contract(s: Stip, sid: str, st: dict) -> bool:
    """Put the approved contract and tests back if an agent changed them.
    Returns True when something had to be restored."""
    wt = Path(st["worktree"])
    if s.digest(s.contract_files(sid, wt)) == st["hash"]:
        return False
    git(wt, "checkout", st["spec_commit"], "--", *contract_paths(sid))
    added = git(wt, "diff", "--name-only", "--diff-filter=A", st["spec_commit"], "--", *contract_paths(sid))
    untracked = git(wt, "ls-files", "--others", "--exclude-standard", "--", *contract_paths(sid))
    for rel in set(added.splitlines()) | set(untracked.splitlines()):
        if rel:
            (wt / rel).unlink(missing_ok=True)
    git(wt, "add", "-A", "--", *contract_paths(sid))
    if git(wt, "status", "--porcelain", "--", *contract_paths(sid)):
        git(wt, "commit", "-q", "-m", f"revert({sid}): restore the approved contract and acceptance tests")
    return True


def restore_inputs(s: Stip, sid: str, st: dict) -> bool:
    """Put the project inputs back as they were when the spec started, if an
    agent changed, added or deleted any. Returns True when something was restored."""
    wt, start = Path(st["worktree"]), st["spec_commit"]
    paths = [p.rstrip("/") for p in s.project_inputs() if p.strip("/")]
    if not paths:
        return False
    touched = sorted({rel for rel in git(wt, "diff", "--name-only", start, "--", *paths).splitlines()
                      + git(wt, "ls-files", "--others", "--exclude-standard", "--", *paths).splitlines() if rel})
    if not touched:
        return False
    for rel in touched:
        if run(["git", "cat-file", "-e", f"{start}:{rel}"], wt).code == 0:
            git(wt, "checkout", start, "--", rel)
        else:
            (wt / rel).unlink(missing_ok=True)
    staged = [rel for rel in touched if (wt / rel).exists() or git(wt, "ls-files", "--", rel)]
    if staged:
        git(wt, "add", "-A", "--", *staged)
        if git(wt, "status", "--porcelain", "--", *staged):
            git(wt, "commit", "-q", "-m", f"revert({sid}): restore the project inputs")
    return True


def commit_leftovers(wt: Path, sid: str, label: str) -> None:
    if git(wt, "status", "--porcelain"):
        git(wt, "add", "-A")
        git(wt, "commit", "-q", "-m", f"chore({sid}): uncommitted work from {label}")


def clean_tree(wt: Path) -> None:
    """Drop changes from a step that must not change files (the review)."""
    if git(wt, "status", "--porcelain"):
        git(wt, "reset", "-q", "--hard", "HEAD")
        git(wt, "clean", "-q", "-fd")


def evaluate(s: Stip, sid: str, st: dict) -> tuple[bool, dict]:
    """Run the acceptance tests and the repository checks on the worktree's
    HEAD, and check that the listed docs changed. The engine's own evidence."""
    wt = Path(st["worktree"])
    spec = s.spec_json(sid, wt)
    timeout = float(s.cfg["test_timeout_s"])
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    acc_cmd = s.acceptance_cmd(spec, wt / "tests" / "acceptance" / sid, wt)
    acc = run(acc_cmd, wt, timeout=timeout, shell=True, env=env)
    chk = None
    if s.cfg.get("check"):
        c = run(s.cfg["check"], wt, timeout=timeout, shell=True, env=env)
        chk = {"cmd": s.cfg["check"], "code": c.code, "tail": tail(c.out + c.err)}
    changed = set(git(wt, "diff", "--name-only", st["spec_commit"], "HEAD").splitlines())
    docs_missing = [d for d in spec.get("docs", []) if d not in changed]
    ids = [c["id"] for c in st.get("criteria") or contract_criteria(s.contract_text(sid, st))]
    ev = {"at": now(), "head": git(wt, "rev-parse", "HEAD"),
          "acceptance": {"cmd": acc_cmd, "code": acc.code, "tail": tail(acc.out + acc.err)},
          "criteria": criteria_results(acc.out + acc.err, acc.code, ids),
          "check": chk, "docs_missing": docs_missing}
    ok = acc.code == 0 and (chk is None or chk["code"] == 0) and not docs_missing
    return ok, ev


def failure_text(ev: dict) -> str:
    parts = []
    if ev["acceptance"]["code"] != 0:
        parts.append(f"$ {ev['acceptance']['cmd']}  (exit {ev['acceptance']['code']})\n{ev['acceptance']['tail']}")
    if ev["check"] and ev["check"]["code"] != 0:
        parts.append(f"$ {ev['check']['cmd']}  (exit {ev['check']['code']})\n{ev['check']['tail']}")
    if ev["docs_missing"]:
        parts.append("These docs were not updated: " + ", ".join(ev["docs_missing"]))
    return "\n\n".join(parts)


def diff_lines(wt: Path, st: dict, sid: str) -> int:
    out = git(wt, "diff", "--numstat", st["spec_commit"], "HEAD", "--", ".",
              f":(exclude)tests/acceptance/{sid}", ":(exclude).stip")
    total = 0
    for line in out.splitlines():
        added, deleted = line.split("\t")[:2]
        total += (int(added) if added.isdigit() else 0) + (int(deleted) if deleted.isdigit() else 0)
    return total


def builder_prompt(s: Stip, sid: str, st: dict, situation: str) -> str:
    wt = Path(st["worktree"])
    spec = s.spec_json(sid, wt)
    return BUILDER_PROMPT.format(
        sid=sid, title=st.get("title", sid), wt=wt, branch=st["branch"],
        acceptance=s.acceptance_cmd(spec, wt / "tests" / "acceptance" / sid, wt),
        check=s.cfg.get("check") or "(none)", files=", ".join(spec.get("files", [])) or "(not listed)",
        docs=", ".join(spec.get("docs", [])) or "(none)", locked=", ".join(s.project_inputs()) or "(none)",
        cited=with_gap(s.cited_block(spec, st["base_commit"])), situation=situation)


def with_gap(block: str) -> str:
    return block + "\n" if block else ""


def record_agent(s: Stip, sid: str, st: dict, res: dict, label: str) -> dict:
    st["cost_usd"] = round(st.get("cost_usd", 0.0) + res["cost"], 4)
    verdict = last_json(res["text"], "status") or {}
    for d in verdict.get("decisions", []) or []:
        if isinstance(d, dict) and d.get("decision"):
            st.setdefault("decisions", []).append({"decision": str(d["decision"]), "why": str(d.get("why", "")),
                                                   "at": label})
    s.save(sid, st, f"{label}: agent exit {res['code']}{' (timeout)' if res['timed_out'] else ''}")
    return verdict


def build_spec(s: Stip, sid: str) -> None:
    """One spec, from its first attempt to its draft PR. Runs in a worker thread."""
    st = s.load(sid)
    wt = Path(st["worktree"])
    answers = [x["text"] for x in st.get("answers", [])]
    situation = (f"This is attempt 1 of {st['max_attempts']}." if not answers else
                 "You are resuming this spec. The tech lead answered the question you parked:\n- "
                 + "\n- ".join(answers) + f"\nAttempts used so far: {st['attempts']} of {st['max_attempts']}.")
    ok, ev, reason = False, None, ""
    while True:
        if st["attempts"] >= st["max_attempts"]:
            reason = f"the attempt budget ({st['max_attempts']}) ran out"
            break
        if st.get("cost_usd", 0) >= st["max_cost_usd"]:
            reason = f"the cost budget (${st['max_cost_usd']}) ran out"
            break
        st["attempts"] += 1
        n = st["attempts"]
        say(f"{sid}: attempt {n}/{st['max_attempts']}")
        res = s.agent("builder", builder_prompt(s, sid, st, situation), wt, sid, f"build-{n}")
        verdict = record_agent(s, sid, st, res, f"attempt {n}")
        tampered = restore_contract(s, sid, st)
        tampered = restore_inputs(s, sid, st) or tampered
        commit_leftovers(wt, sid, f"attempt {n}")
        if verdict.get("status") == "park" and not tampered:
            st["status"] = "parked"
            st["question"] = str(verdict.get("question") or "(the builder parked without a question)")
            s.save(sid, st, "parked")
            say(f"{sid}: parked: {st['question']}")
            return
        ok, ev = evaluate(s, sid, st)
        st.setdefault("evidence", []).append(ev)
        s.save(sid, st, f"attempt {n}: {'green' if ok and not tampered else 'red'}")
        if tampered:
            ok = False
            situation = (f"This is attempt {n + 1} of {st['max_attempts']}. Your last attempt changed the locked "
                         "contract, acceptance tests or project inputs, so the engine restored them. Fix the "
                         "code instead, or park with your question if a test or a project input looks wrong.")
            continue
        if ok:
            break
        timeout_note = "Your last attempt hit the step timeout. " if res["timed_out"] else ""
        situation = (f"This is attempt {n + 1} of {st['max_attempts']}. {timeout_note}After your last attempt the "
                     f"engine ran the checks and they failed:\n```\n{failure_text(ev)}\n```\nFix the cause.")
    if ok:
        say(f"{sid}: green after {st['attempts']} attempt(s)")
    else:
        say(f"{sid}: not proven: {reason}")
        st["unproven_reason"] = reason
    review_spec(s, sid, st, proven=ok)
    if ok:
        ok, ev = evaluate(s, sid, st)  # evidence on the final commit
        st.setdefault("evidence", []).append(ev)
        if not ok:
            st["unproven_reason"] = "the final commit failed the checks"
    open_pr(s, sid, st, ev, proven=ok)


SEVERITIES = ("high", "medium", "low", "nit")


def finding_counts(findings: list) -> str:
    """'1 medium, 3 low', most severe first, or 'no finding'."""
    sev: dict = {}
    for f in findings:
        k = str(f.get("severity", "?")).lower()
        sev[k] = sev.get(k, 0) + 1
    order = sorted(sev, key=lambda k: SEVERITIES.index(k) if k in SEVERITIES else len(SEVERITIES))
    return ", ".join(f"{sev[k]} {k}" for k in order) or "no finding"


def review_spec(s: Stip, sid: str, st: dict, proven: bool) -> None:
    """A fresh reviewer reads the engine-computed diff. When the build is
    green, its findings get one fix round; a round that breaks the tests or
    changes a locked file is undone."""
    wt = Path(st["worktree"])
    lines = diff_lines(wt, st, sid)
    st["diff_lines"] = lines
    diff = git(wt, "diff", st["base_commit"], "HEAD")
    contract = (wt / ".stip" / "specs" / sid / "contract.md").read_text()
    prompt = REVIEWER_PROMPT.format(sid=sid, title=st.get("title", sid), wt=wt, contract=contract,
                                    cited=with_gap(s.cited_block(s.spec_json(sid, wt), st["base_commit"])),
                                    base=st["base"], lines=lines, diff=tail(diff, DIFF_LIMIT))
    say(f"{sid}: fresh review ({lines} changed lines)")
    res = s.agent("reviewer", prompt, wt, sid, "review")
    st["cost_usd"] = round(st.get("cost_usd", 0.0) + res["cost"], 4)
    clean_tree(wt)
    v = last_json(res["text"], "verdict") or {"verdict": "none", "findings": []}
    findings = [f for f in v.get("findings", []) or [] if isinstance(f, dict)]
    review = {"at": now(), "verdict": str(v.get("verdict")), "findings": findings, "fixed": False}
    real = [f for f in findings if str(f.get("severity", "")).lower() in {"high", "medium"}]
    st["review"] = review
    s.save(sid, st, f"review {review['verdict']}: {finding_counts(findings)}")
    if proven and real:
        before = git(wt, "rev-parse", "HEAD")
        listing = "\n".join(f"- [{f.get('severity', '?')}] {f.get('where', '?')}: {f.get('problem', '')}"
                            for f in real)
        situation = ("The build is green. A fresh reviewer read the diff and reported the findings below. "
                     "Fix the ones that hold up, in one round, and keep the acceptance tests passing. Record "
                     f"each finding you reject as a decision, with the reason.\n{listing}")
        say(f"{sid}: fixing {len(real)} review finding(s)")
        res = s.agent("builder", builder_prompt(s, sid, st, situation), wt, sid, "fix")
        record_agent(s, sid, st, res, "review fix")
        tampered = restore_contract(s, sid, st)
        tampered = restore_inputs(s, sid, st) or tampered
        commit_leftovers(wt, sid, "the review fix")
        ok, _ = evaluate(s, sid, st)
        if ok and not tampered:
            review["fixed"] = True
        else:
            git(wt, "reset", "-q", "--hard", before)
            review["fixed"] = False
            broke = "changed locked files" if tampered else "broke the checks"
            review["undone"] = f"it {broke}"
            review["note"] = f"the fix round {broke}, so the engine undid it"
        st["diff_lines"] = diff_lines(wt, st, sid)
        s.save(sid, st, "review fix kept" if review["fixed"] else f"review fix undone: {review['undone']}")


def cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def pr_body(s: Stip, sid: str, st: dict, ev: dict | None, proven: bool) -> str:
    wt = Path(st["worktree"])
    spec = s.spec_json(sid, wt)
    contract = (wt / ".stip" / "specs" / sid / "contract.md").read_text()
    out = [f"# {sid}: {st.get('title', sid)}", ""]
    if not proven:
        out += [f"> **NOT PROVEN**: {st.get('unproven_reason', 'the checks fail')}. The evidence below shows what fails.", ""]
    limit = int(s.cfg["max_diff_lines"])
    if st.get("diff_lines", 0) > limit:
        out += [f"> **Large diff**: {st['diff_lines']} changed lines outside the contract, over the {limit} target.", ""]
    out += ["## Evidence (run by the engine on this commit)", ""]
    if ev:
        acc = ev["acceptance"]
        out += [f"- Commit: `{ev['head'][:10]}`", f"- `{acc['cmd']}` → exit **{acc['code']}**"]
        if ev["check"]:
            out.append(f"- `{ev['check']['cmd']}` → exit **{ev['check']['code']}**")
        docs = spec.get("docs", [])
        if docs:
            out.append("- Docs: " + ", ".join(f"{d} {'✗' if d in ev['docs_missing'] else '✓'}" for d in docs))
        out += ["", "<details><summary>Acceptance output</summary>", "", "```", acc["tail"].strip(), "```",
                "</details>", ""]
    out += ["## Decisions made without you", ""]
    decisions = st.get("decisions", [])
    if decisions:
        out += ["| Decision | Why |", "|---|---|"] + [f"| {cell(d['decision'])} | {cell(d['why'])} |" for d in decisions]
    else:
        out.append("None.")
    rv = st.get("review") or {}
    out += ["", "## Fresh review", "", f"Verdict: **{rv.get('verdict', 'none')}**"
            + (", findings fixed in one round." if rv.get("fixed") else ".")]
    if rv.get("note"):
        out.append(f"Note: {rv['note']}.")
    out += [f"- [{f.get('severity', '?')}] `{f.get('where', '?')}`: {cell(f.get('problem', ''))}"
            for f in rv.get("findings", [])]
    t = spec.get("try", {})
    out += ["", "## Try it", "", f"`python3 .stip/stip.py try {sid}`"]
    if t.get("command"):
        out.append(f"Command: `{t['command']}`")
    out += [f"{i}. {sc}" for i, sc in enumerate(t.get("scenarios", []), 1)]
    minutes = ""
    if st.get("started_at"):
        minutes = f", {round((time.time() - time.mktime(time.strptime(st['started_at'], '%Y-%m-%dT%H:%M:%S'))) / 60)} min"
    out += ["", "## Cost", "", f"{st['attempts']} attempt(s), ${st.get('cost_usd', 0):.2f}{minutes}.",
            "", "## Contract", "", contract]
    return "\n".join(out)


def on_github(s: Stip) -> bool:
    return bool(shutil.which("gh")) and run(["gh", "repo", "view", "--json", "name"], s.root).code == 0


def prs_based_on(s: Stip, branch: str) -> list[str]:
    """URLs of the open PRs whose base is branch."""
    p = run(["gh", "pr", "list", "--base", branch, "--state", "open", "--json", "url"], s.root)
    if p.code != 0:
        raise StipError(f"gh pr list --base {branch} failed:\n{p.err.strip()}")
    try:
        return [x["url"] for x in json.loads(p.out or "[]")]
    except (ValueError, TypeError, KeyError) as e:
        raise StipError(f"gh pr list --base {branch} gave unreadable output: {e}") from e


def open_pr(s: Stip, sid: str, st: dict, ev: dict | None, proven: bool) -> None:
    below = st["base"][len("bot/"):] if st["base"].startswith("bot/") else ""
    if below and s.load(below, must=False).get("status") == "merged":
        st["base"] = s.base  # the spec below was merged while this one built: its branch is gone
    wt = Path(st["worktree"])
    commit_leftovers(wt, sid, "the end of the build")
    body = pr_body(s, sid, st, ev, proven)
    out_dir = s.state_dir / sid
    out_dir.mkdir(exist_ok=True)
    (out_dir / "PR.md").write_text(body)
    url = None
    if on_github(s):
        p = run(["git", "push", "-q", "-u", "origin", st["branch"]], wt)
        if p.code == 0:
            title = f"{'' if proven else '[NOT PROVEN] '}{sid}: {st.get('title', sid)}"
            q = run(["gh", "pr", "create", "--draft", "--base", st["base"], "--head", st["branch"],
                     "--title", title, "--body-file", str(out_dir / "PR.md")], wt)
            if q.code == 0:
                url = q.out.strip().splitlines()[-1]
            else:
                st["pr_error"] = tail(q.err.strip(), 500)
        else:
            st["pr_error"] = tail(p.err.strip(), 500)
    st["pr"] = url or str((out_dir / "PR.md").relative_to(s.root))
    st["proven"] = proven
    st["status"] = "pr"
    st["finished_at"] = now()
    s.save(sid, st, "draft pr")
    say(f"{sid}: draft PR {st['pr']}{'' if proven else ' (NOT PROVEN)'}")


def safe_build(s: Stip, sid: str) -> None:
    try:
        build_spec(s, sid)
    except Exception as e:  # noqa: BLE001 - a failed spec must not stop the night
        st = s.load(sid, must=False)
        if st:
            st["status"] = "error"
            st["error"] = f"{type(e).__name__}: {e}"
            s.save(sid, st, "error")
        say(f"{sid}: error: {e}")


def take_lock(s: Stip) -> Path:
    lock = s.dir / "run.lock"
    if lock.exists():
        try:
            pid = int(lock.read_text().strip() or 0)
            os.kill(pid, 0)
            raise StipError(f"Another run is active (pid {pid}).")
        except (ValueError, ProcessLookupError, PermissionError):
            pass
    lock.write_text(str(os.getpid()))
    return lock


def hold_changed_inputs(s: Stip, only: list[str] | None = None) -> None:
    """An approved spec whose cited text changed on the base waits for the tech lead."""
    for st in s.all_states():
        if st.get("status") != "approved" or (only and st["id"] not in only):
            continue
        stale = s.stale_inputs(st)
        if stale:
            st["status"], st["changed_inputs"] = "changed", stale
            s.save(st["id"], st, "cited text changed since approval: " + ", ".join(stale))
            say(f"{st['id']}: {changed_note(stale, s.base)}")


def cmd_run(s: Stip, a) -> None:
    if a.dry_run:
        ready, waiting = schedule(s)
        print("Ready now: " + (", ".join(ready) or "none"))
        for sid, why in waiting.items():
            print(f"- {sid}: {why}")
        return
    lock = take_lock(s)
    s.run_id = f"{time.strftime('%Y%m%dT%H%M%S')}-{os.urandom(3).hex()}"
    s.emit("run", status="start")
    try:
        for st in s.all_states():  # this run owns the specs: anything still building was interrupted
            if st["status"] == "building":
                st["status"] = "resume"
                s.save(st["id"], st, "previous run interrupted")
        say(f"stip run: up to {s.max_parallel} specs in parallel")
        running: dict[str, object] = {}
        beat_path, stop = s.state_dir / "run.beat", threading.Event()
        beat = {"pid": os.getpid(), "started": now(), "beat": now(), "running": [], "ended": None}

        def heartbeat() -> None:
            while not stop.is_set():
                beat.update(beat=now(), running=sorted(running))
                write_json(beat_path, beat)
                stop.wait(BEAT_SECONDS)

        threading.Thread(target=heartbeat, daemon=True).start()
        with ThreadPoolExecutor(max_workers=s.max_parallel) as pool:
            while True:
                hold_changed_inputs(s, a.only)
                ready, _ = schedule(s, set(running))
                for sid in ready:
                    if a.only and sid not in a.only:
                        continue
                    try:
                        start_spec(s, sid)
                    except StipError as e:
                        say(str(e))
                        continue
                    say(f"{sid}: started")
                    running[sid] = pool.submit(safe_build, s, sid)
                if not running:
                    break
                done, _ = wait(list(running.values()), return_when=FIRST_COMPLETED)
                for sid in [k for k, f in running.items() if f in done]:
                    running.pop(sid)
        stop.set()
        beat.update(beat=now(), running=[], ended=now())
        write_json(beat_path, beat)
    finally:
        s.emit("run", status="end")
        s.run_id = None
        lock.unlink(missing_ok=True)
    print()
    cmd_status(s, a)


# ---------- human review --------------------------------------------------------

def cmd_check(s: Stip, a) -> None:
    """Run a spec's acceptance tests now, without spending an attempt."""
    st = s.load(a.id, must=False)
    if st.get("worktree") and Path(st["worktree"]).exists():
        ok, ev = evaluate(s, a.id, st)
        print(failure_text(ev) if not ok else f"{a.id}: green on {ev['head'][:10]}")
        sys.exit(0 if ok else 2)
    r, cmd = run_draft_tests(s, a.id)
    print(tail(r.out + r.err) + f"\n[{cmd}] -> exit {r.code}")
    sys.exit(0 if r.code == 0 else 2)


def cmd_try(s: Stip, a) -> None:
    st = s.load(a.id)
    wt = Path(st["worktree"]) if st.get("worktree") and Path(st["worktree"]).exists() else s.root
    spec = s.spec_json(a.id, wt if (wt / ".stip" / "specs" / a.id).exists() else None)
    t = spec.get("try", {})
    agent = bool(os.environ.get("STIP_AGENT"))
    port, burner = t.get("port"), shutil.which("burner")
    if a.sandbox:  # the sandbox or nothing: say why it cannot happen and run nothing
        why = ("an agent never starts a sandbox" if agent else "the try has no command" if not t.get("command")
               else "the try has no port (set try.port in spec.json)" if not port
               else "burner not found (install sbx-burner)" if not burner else "")
        if why:
            raise StipError(f"Cannot try {a.id} in a sandbox: {why}.")
    run = bool(a.run and t.get("command"))
    sandboxed = bool(run and port and burner and not a.local and not agent)
    print(f"# Try {a.id}: {st.get('title', a.id)}\nFolder: {wt}")
    if t.get("command") and not sandboxed:  # a sandboxed try shows the URL instead
        print(f"Command: {t['command']}")
    for i, sc in enumerate(t.get("scenarios", []), 1):
        print(f"{i}. {sc}")
    if not run:
        return
    if sandboxed:
        sys.exit(try_in_sandbox(s, a.id, st, wt, t, burner))
    if port and not burner and not a.local and not agent:
        print(BURNER_MISSING)
    if not agent:  # the cockpit asks for a try before a merge
        st["last_try"] = {"where": "local", "at": now()}
        s.save(a.id, st, TRIED)
    print("\n--- running ---", flush=True)
    sys.exit(subprocess.call(t["command"], cwd=str(wt), shell=True))


BURNER_MISSING = "burner not found: running on this machine (install sbx-burner to try in a sandbox)"


def try_in_sandbox(s: Stip, sid: str, st: dict, wt: Path, t: dict, burner: str) -> int:
    """Start the try in a disposable sandbox with `burner preview` and record it.
    Only `url`, `sandbox` and `stop` are read from burner's JSON. Returns the exit code."""
    cmd = [burner, "preview", str(wt), "--app-cmd", t["command"], "--app-port", str(t["port"])]
    if t.get("health"):
        cmd += ["--app-health", str(t["health"])]
    runs = s.state_dir / sid / "previews"
    cmd += ["--runs-dir", str(runs), "--json"]
    print("\n--- starting the sandbox (burner preview) ---", flush=True)
    r = subprocess.run(cmd, cwd=str(s.root), stdout=subprocess.PIPE, text=True)  # burner's stderr goes to ours
    if r.returncode != 0:
        if r.stdout.strip():
            print(r.stdout.strip(), file=sys.stderr)
        print(f"stip: burner preview failed (exit {r.returncode}): no try recorded.", file=sys.stderr)
        return r.returncode
    out = None
    try:
        out = json.loads(r.stdout)
        url, sandbox, stop = out["url"], out["sandbox"], out["stop"]
        if not (isinstance(url, str) and url and isinstance(sandbox, str) and isinstance(stop, list)):
            raise ValueError("url, sandbox or stop has the wrong type")
    except (ValueError, KeyError, TypeError) as e:
        # burner exited 0: a preview may be up, so say everything known about how to stop it
        print(f"stip: burner preview answered something unreadable ({e}): no try recorded.\n{tail(r.stdout)}",
              file=sys.stderr)
        known = out if isinstance(out, dict) else {}
        print("A sandbox may still be running.", file=sys.stderr)
        if isinstance(known.get("sandbox"), str) and known["sandbox"]:
            print(f"Sandbox: {known['sandbox']}", file=sys.stderr)
        if isinstance(known.get("stop"), list) and known["stop"]:
            print(f"Stop it: {shlex.join(str(x) for x in known['stop'])}", file=sys.stderr)
        else:
            print(f"burner gave no stop command: look for the preview in {runs}", file=sys.stderr)
        return 1
    # the stop command goes out before the state is written: a failed save must not hide it
    print(f"URL: {url}\nSandbox: {sandbox}")
    print(f"Stop it when you are done: {shlex.join(str(x) for x in stop)}", flush=True)
    st["last_try"] = {"where": "sandbox", "url": url, "sandbox": sandbox, "at": now()}
    try:
        s.save(sid, st, TRIED)
    except OSError as e:
        print(f"stip: the try was not recorded ({e}). The sandbox is running: stop it with the command above.",
              file=sys.stderr)
        return 1
    return 0


MERGE_METHODS = ("merge", "squash", "rebase")


def merge_method(s: Stip) -> str:
    """The merge method for gh: `merge_method` in the config, else the first one the repository allows
    (a merge commit keeps stacked branches simplest, then squash, then rebase)."""
    chosen = s.cfg.get("merge_method")
    if chosen in MERGE_METHODS:
        return chosen
    p = run(["gh", "repo", "view", "--json", "mergeCommitAllowed,squashMergeAllowed,rebaseMergeAllowed"], s.root)
    try:
        allowed = json.loads(p.out) if p.code == 0 else {}
    except ValueError:
        allowed = {}
    for method, key in zip(MERGE_METHODS, ("mergeCommitAllowed", "squashMergeAllowed", "rebaseMergeAllowed")):
        if allowed.get(key):
            return method
    return "merge"


def pr_is_draft(s: Stip, pr: str) -> bool:
    """True unless GitHub says the PR is already ready for review (a retried accept)."""
    p = run(["gh", "pr", "view", pr, "--json", "isDraft"], s.root)
    try:
        return p.code != 0 or bool(json.loads(p.out).get("isDraft", True))
    except ValueError:
        return True


def cmd_accept(s: Stip, a) -> None:
    st = s.load(a.id)
    if st["status"] != "pr":
        raise StipError(f"{a.id} has no PR to accept (status {st['status']}).")
    target = st["base"]
    stacked = target.startswith("bot/")
    if stacked:  # a stacked spec lands on the base once the spec below is merged
        below = target[len("bot/"):]
        if s.load(below, must=False).get("status") != "merged":
            raise StipError(f"Merge {below} first: {a.id} is stacked on it.")
        target = st["base"] = s.base
    if not st.get("proven"):
        print(f"Warning: {a.id} is NOT PROVEN. You are merging it on your own judgement.", file=sys.stderr)
    pr = st.get("pr", "")
    if pr.startswith("http"):
        # the branch must not be checked out in a worktree when gh deletes it
        git(s.root, "worktree", "remove", "--force", st["worktree"], check=False)
        steps = ([["gh", "pr", "edit", pr, "--base", target]] if stacked else []) + (
            [["gh", "pr", "ready", pr]] if pr_is_draft(s, pr) else []) + [
            # GitHub closes an open PR whose base branch is deleted: move the PRs stacked on this one first
            ["gh", "pr", "edit", url, "--base", target] for url in prs_based_on(s, st["branch"])] + [
            ["gh", "pr", "merge", pr, f"--{merge_method(s)}", "--delete-branch"]]
        for args in steps:
            p = run(args, s.root)
            if p.code != 0:
                raise StipError(f"{' '.join(args)} failed:\n{p.err.strip()}")
        if git(s.root, "rev-parse", "--abbrev-ref", "HEAD") == target:
            git(s.root, "pull", "-q", "--ff-only", check=False)
        else:
            git(s.root, "fetch", "-q", "origin", f"{target}:{target}", check=False)
    else:
        if git(s.root, "rev-parse", "--abbrev-ref", "HEAD") != target:
            raise StipError(f"Switch {s.root} to {target} before accepting.")
        if git(s.root, "status", "--porcelain", "--untracked-files=no"):
            raise StipError("The main checkout has uncommitted changes.")
        git(s.root, "merge", "--no-ff", "-q", st["branch"], "-m", f"merge({a.id}): {st.get('title', a.id)}")
        git(s.root, "worktree", "remove", "--force", st["worktree"], check=False)
    git(s.root, "branch", "-D", st["branch"], check=False)
    st["status"] = "merged"
    if a.untried:
        s.save(a.id, st, f"merged without a try: {a.untried}")
    s.save(a.id, st, "merged by the human")
    print(f"{a.id} merged into {target}.")


def monitor():
    """The monitor module: it builds the model that `tui` draws and `status --json` prints."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import stip_tui
    except ImportError as e:
        raise StipError("The monitor (stip_tui.py) is missing next to stip.py. Run init again.") from e
    return stip_tui


def cmd_tui(s: Stip, a) -> None:
    monitor().main(s, sys.modules[__name__], once=a.once)


STATUS_SCHEMA = 1  # bump when a field of `status --json` changes meaning or goes away


def cmd_log(s: Stip, a) -> None:
    """The readable record of a spec's latest step (or step N): the agent's messages and tool calls."""
    s.load(a.id)
    print(monitor().step_log(s, {"id": a.id}, step=a.step))


def cmd_events(s: Stip, a) -> None:
    """Print the event stream as NDJSON, oldest first. `--follow` keeps printing
    the lines appended later, until interrupted."""
    offset, pending = 0, b""

    def show(line: bytes) -> None:
        event = event_of(line) if line.strip() else None
        if event is None:
            return
        if a.id is not None and (event.get("type") != "spec" or event.get("id") != a.id):
            return
        if a.since is not None and (event_seq(event) is None or event_seq(event) <= a.since):
            return
        sys.stdout.write(line.decode().strip() + "\n")

    try:
        while True:
            try:
                with s.events_path.open("rb") as f:
                    if os.fstat(f.fileno()).st_size < offset:  # the file was replaced: start over
                        offset, pending = 0, b""
                    f.seek(offset)
                    data = f.read()
            except FileNotFoundError:
                data, offset, pending = b"", 0, b""
            offset += len(data)
            *lines, pending = (pending + data).split(b"\n")
            for line in lines:
                show(line)
            if not a.follow:
                show(pending)  # a last line without its newline is printed when it is whole
                return
            sys.stdout.flush()
            time.sleep(FOLLOW_SECONDS)
    except KeyboardInterrupt:
        pass
    except BrokenPipeError:  # the reader went away
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())


def changed_detail(st: dict, base: str) -> str:
    if st.get("changed_inputs"):
        return changed_note(st["changed_inputs"], base)
    return "draft changed since approval: approve it again"


def input_warning(s: Stip, st: dict) -> str:
    """For a started spec: the citations that changed on the base since approval."""
    if not st.get("started_at") or st.get("status") in {"merged", "rejected", "changed"}:
        return ""
    stale = s.stale_inputs(st)
    return f"  ⚠ {', '.join(stale)} changed on {s.base} since approval" if stale else ""


def cmd_status(s: Stip, a) -> None:
    if getattr(a, "json", False):
        model = monitor().build_model(s, sys.modules[__name__])
        print(json.dumps({"schema_version": STATUS_SCHEMA, "engine": VERSION, "at": now(), **model},
                         ensure_ascii=False, indent=1))
        return
    states = s.all_states()
    if not states:
        print("No approved spec yet.")
        return
    _, waiting = schedule(s)
    print(f"{'spec':<24} {'status':<9} {'tries':<6} {'cost':>7}  detail")
    for st in states:
        sid, status = st["id"], st["status"]
        detail = {
            "pr": f"{'PR' if st.get('proven') else 'PR NOT PROVEN'}: {st.get('pr', '')}"
                  + (f" ({st['diff_lines']} lines)" if st.get("diff_lines") else ""),
            "parked": f"question: {st.get('question', '')}",
            "rejected": f"sent back: {st.get('rejection', '')}",
            "error": f"error: {st.get('error', '')}",
            "changed": changed_detail(st, s.base),
            "resume": "answered: the next run resumes it",
        }.get(status, waiting.get(sid, ""))
        detail += input_warning(s, st)
        print(f"{sid:<24} {status:<9} {st.get('attempts', 0)}/{st.get('max_attempts', '-'):<4} "
              f"${st.get('cost_usd', 0):>6.2f}  {detail}")
    total = sum(st.get("cost_usd", 0) for st in states)
    print(f"\nTotal cost: ${total:.2f}")


# ---------- verify, CI and branch rules ---------------------------------------------

VERIFY_SCHEMA = 1  # bump when a field of `verify --json` changes meaning or goes away
CI_JOB = "stip-verify"  # the job id in the workflow, and the status check the branch rules require
CI_WORKFLOW = ".github/workflows/stip.yml"


def cmd_verify(s: Stip, a) -> None:
    """Run the acceptance tests of every spec merged into this checkout, then
    the repository check. Reads only committed files: no state, no agent."""
    specs_dir = s.dir / "specs"
    known = sorted(p.name for p in specs_dir.iterdir() if p.is_dir()) if specs_dir.is_dir() else []
    unknown = [i for i in a.ids if i not in known]
    if unknown:
        raise StipError(f"No such spec under .stip/specs/: {', '.join(unknown)}")
    ids = list(dict.fromkeys(a.ids)) or known
    timeout = float(s.cfg["test_timeout_s"])
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    text = not a.json

    def report(name: str, ok: bool, output: str) -> None:
        """One line per result as it ends; under --json the tail of a failure goes to stderr."""
        if text:
            print(f"{'PASS' if ok else 'FAIL'} {name}", flush=True)
        if not ok and output.strip():
            body = "\n".join("    " + line for line in tail(output).strip().splitlines())
            print(body if text else f"FAIL {name}\n{body}", file=sys.stdout if text else sys.stderr, flush=True)

    def execute(cmd: str) -> tuple[bool, str, float]:
        r = run(cmd, s.root, timeout=timeout, shell=True, env=env)
        note = f"\ntimed out after {timeout:.0f}s" if r.timed_out else ""
        return r.code == 0, f"$ {cmd}  (exit {r.code})\n{r.out}{r.err}{note}", r.seconds

    if not ids and text:
        print("Nothing to verify: no spec under .stip/specs/.")
    results = []
    for sid in ids:
        tests_dir = s.root / "tests" / "acceptance" / sid
        try:
            spec = json.loads((specs_dir / sid / "spec.json").read_text())
        except (OSError, ValueError):
            spec = {}
        cmd = s.acceptance_cmd(spec if isinstance(spec, dict) else {}, tests_dir, s.root)
        if tests_dir.is_dir():
            ok, output, seconds = execute(cmd)
        else:
            ok, output, seconds = False, f"no acceptance tests: tests/acceptance/{sid}/ is missing", 0.0
        results.append({"id": sid, "ok": ok, "command": cmd, "seconds": round(seconds, 1)})
        report(sid, ok, output)
    check = None
    if s.cfg.get("check"):
        ok, output, seconds = execute(s.cfg["check"])
        check = {"ok": ok, "command": s.cfg["check"], "seconds": round(seconds, 1)}
        report("check", ok, output)
    all_ok = all(r["ok"] for r in results) and (check is None or check["ok"])
    if not text:
        print(json.dumps({"schema_version": VERIFY_SCHEMA, "ok": all_ok, "results": results, "check": check},
                         ensure_ascii=False, indent=1))
    elif ids or check:
        failed = [r["id"] for r in results if not r["ok"]] + (["check"] if check and not check["ok"] else [])
        ran = f"{len(results)} spec(s)" + (" and the check" if check else "")
        print(f"verify: {ran}, " + ("all passed" if all_ok else f"{len(failed)} failed: {', '.join(failed)}"))
    sys.exit(0 if all_ok else 1)


def ci_workflow(base: str, branches: list[str]) -> str:
    """The GitHub Actions workflow: verify on every pull request to the base and
    the promotion branches, and on every push to the base."""
    quoted = lambda names: ", ".join(json.dumps(b) for b in names)  # a JSON string is a YAML string
    return f"""# Written by `stip.py init --ci github`. Yours to edit: init never overwrites it.
# Add the setup steps your acceptance tests and checks need (Node, Go, ...).
# The job id is the status check that `stip.py protect` requires: keep it.
name: stip
on:
  pull_request:
    branches: [{quoted(branches)}]
  push:
    branches: [{quoted([base])}]
permissions:
  contents: read
jobs:
  {CI_JOB}:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.x"
      - run: python3 .stip/stip.py verify
"""


def protection_body() -> dict:
    """Branch rules: the verify check and a pull request, for admins too."""
    return {"required_status_checks": {"strict": False, "contexts": [CI_JOB]},
            "enforce_admins": True,
            "required_pull_request_reviews": {"required_approving_review_count": 0},
            "restrictions": None,
            "allow_force_pushes": False,
            "allow_deletions": False}


def cmd_protect(s: Stip, a) -> None:
    """Print the branch rules as gh commands, or run them with --apply."""
    body = json.dumps(protection_body(), indent=2)
    plans = [(b, ["gh", "api", "--method", "PUT", f"repos/{{owner}}/{{repo}}/branches/{b}/protection",
                  "--input", "-"]) for b in s.branches()]
    if not a.apply:
        for _, args in plans:
            print(f"{' '.join(args)} <<'JSON'\n{body}\nJSON\n")
        print("Nothing was changed. Run them yourself, or: python3 .stip/stip.py protect --apply")
        return
    if not shutil.which("gh"):
        raise StipError("gh is not installed: install the GitHub CLI, or run `stip.py protect` and apply the rules by hand.")
    failed, missing = [], []
    for branch, args in plans:
        r = run(args, s.root, stdin_text=body)
        if r.code == 0:
            print(f"{branch}: protected")
        else:
            failed.append(branch)
            detail = (r.err or r.out).strip()
            print(f"{branch}: FAILED (exit {r.code})\n{tail(detail, 1000)}")
            if "branch not found" in f"{r.err}\n{r.out}".lower():
                missing.append(branch)
                print(f"  {branch} does not exist on GitHub: push it, then run protect --apply again.")
    if failed:
        print(f"Not protected: {', '.join(failed)}")
        if missing:
            print('If this repository does not use a missing branch, take it out of "promotion" in '
                  '.stip/config.json (`"promotion": []` when the base is the only long-lived branch).')
        sys.exit(1)


# ---------- promotion ---------------------------------------------------------------
# base → staging → main. `promote <target>` opens or updates the pull request
# from the branch below the target. It never merges, pushes or creates a branch.

PROMOTE_SCHEMA = 1  # bump when a field of `promote --json` changes meaning or goes away
TRIED = "tried by the human"
UNTRIED = "merged without a try: "
NO_TRY = "no try record"


def try_record(s: Stip, sid: str) -> str:
    """What .stip/state says about the human's try of a spec: the latest of the two events."""
    try:
        history = s.load(sid, must=False).get("history") or []
    except (OSError, ValueError):
        return NO_TRY
    for entry in reversed(history):
        event = str(entry.get("event", "")) if isinstance(entry, dict) else ""
        if event == TRIED or event.startswith(UNTRIED):
            return event
    return NO_TRY


def spec_ids(root: Path, ref: str) -> list[str]:
    """The spec ids under .stip/specs/ in a ref's tree."""
    r = run(["git", "ls-tree", "-d", "--name-only", f"{ref}:.stip/specs"], root)
    return [x for x in r.out.splitlines() if x] if r.code == 0 else []


def carried_specs(s: Stip, source: str, target: str) -> list[dict]:
    """The specs in the source tree that the target tree lacks, in the order
    they landed on the source (its first-parent history)."""
    missing = set(spec_ids(s.root, source)) - set(spec_ids(s.root, target))
    if not missing:
        return []
    log = run(["git", "log", "--first-parent", "-m", "--reverse", "--diff-filter=A", "--name-only",
               "--format=", source, "--", ".stip/specs"], s.root)
    landed = [parts[2] for parts in (line.split("/") for line in log.out.splitlines()) if len(parts) > 3]
    order = [sid for sid in dict.fromkeys(landed) if sid in missing]
    order += sorted(missing - set(order))
    specs = []
    for sid in order:
        try:
            spec = json.loads(blob(s.root, source, f".stip/specs/{sid}/spec.json") or "{}")
        except ValueError:
            spec = {}
        title = spec.get("title") if isinstance(spec, dict) else None
        contract = blob(s.root, source, f".stip/specs/{sid}/contract.md") or ""
        specs.append({"id": sid, "title": str(title or sid), "criteria": len(contract_criteria(contract)),
                      "try": try_record(s, sid)})
    return specs


def promotion_body(source: str, target: str, commits: int, specs: list[dict]) -> str:
    plural = lambda n, word: f"{n} {word}{'' if n == 1 else 's'}"
    out = [f"Promotes `{source}` into `{target}`: {plural(len(specs), 'spec')}, {plural(commits, 'commit')}.", ""]
    if specs:
        out += ["| Spec | Title | Criteria | Try |", "|---|---|---|---|"]
        out += [f"| {cell(x['id'])} | {cell(x['title'])} | {x['criteria']} | {cell(x['try'])} |" for x in specs]
    else:
        out.append(f"No spec is new to `{target}`: these commits carry no contract.")
    out += ["", "## Before you merge", "",
            f"- [ ] The `{CI_JOB}` check is green on this pull request.",
            "- [ ] Every spec listed was tried, or the reason it was merged without a try still holds.",
            f"- [ ] You want all of it on `{target}`: a promotion carries every spec listed, not a subset.",
            "", "Merging this pull request is yours: Stip opens and updates it, and never merges it.",
            "", "<sub>Written by `stip.py promote`. Running it again rewrites this body.</sub>"]
    return "\n".join(out)


def cmd_promote(s: Stip, a) -> None:
    """Open or update the promotion pull request into `target`, from the branch below it."""
    chain = s.branches()
    targets = chain[1:]
    if a.target not in targets:
        raise StipError(f"{a.target} is not a promotion branch. Valid targets: {', '.join(targets) or '(none)'} "
                        '("promotion" in .stip/config.json).')
    source = chain[chain.index(a.target) - 1]
    remote = run(["git", "remote", "get-url", "origin"], s.root).code == 0
    if not remote and not a.dry_run:
        raise StipError("No origin remote: a promotion pull request needs one. "
                        f"To read what it would carry: stip.py promote {a.target} --dry-run")
    if remote:
        # --prune: a branch deleted on origin must not survive here as a stale origin/<branch>
        f = run(["git", "fetch", "-q", "--prune", "origin"], s.root)
        if f.code != 0:
            raise StipError(f"git fetch origin failed, so the comparison would be stale:\n{tail(f.err.strip(), 1000)}")
    refs = {}
    for branch in (source, a.target):
        ref = f"refs/remotes/origin/{branch}" if remote else f"refs/heads/{branch}"
        if run(["git", "rev-parse", "--verify", "-q", f"{ref}^{{commit}}"], s.root).code != 0:
            where = "on origin (push it first)" if remote else "in this repository"
            raise StipError(f"Branch {branch} does not exist {where}. promote never creates a branch.")
        refs[branch] = ref
    commits = int(git(s.root, "rev-list", "--count", f"{refs[a.target]}..{refs[source]}"))
    result = {"schema_version": PROMOTE_SCHEMA, "source": source, "target": a.target, "commits": commits,
              "specs": carried_specs(s, refs[source], refs[a.target]) if commits else [], "pr": None}
    title = f"promote: {source} → {a.target}"
    body = promotion_body(source, a.target, commits, result["specs"])
    note = None
    if not commits:
        note = f"Nothing to promote: {a.target} already has every commit of {source}."
    elif a.dry_run:
        note = f"{title}\n\n{body}\n\nDry run: no pull request was opened or changed."
    else:
        if not shutil.which("gh"):
            raise StipError("gh is not installed: install the GitHub CLI, or read the body with --dry-run "
                            "and open the pull request by hand.")

        def gh(*args: str, stdin: str | None = None) -> str:
            r = run(["gh", *args], s.root, stdin_text=stdin)
            if r.code != 0:
                raise StipError(f"gh {' '.join(args)} failed:\n{tail((r.err or r.out).strip(), 1000)}")
            return r.out.strip()

        listed = gh("pr", "list", "--head", source, "--base", a.target, "--state", "open", "--json", "url")
        try:
            found = json.loads(listed or "[]")
        except ValueError as e:
            raise StipError(f"gh pr list did not print JSON:\n{tail(listed, 500)}") from e
        url = next((str(x["url"]) for x in found if isinstance(x, dict) and x.get("url")), None) \
            if isinstance(found, list) else None
        if url:
            gh("pr", "edit", url, "--body-file", "-", stdin=body)
            note = f"Promotion pull request updated: {url}"
        else:
            created = gh("pr", "create", "--base", a.target, "--head", source, "--title", title,
                         "--body-file", "-", stdin=body)
            url = created.splitlines()[-1].strip() if created else ""
            if not url:
                raise StipError("gh pr create printed no URL: look for the pull request on GitHub.")
            note = f"Promotion pull request opened: {url}"
        note += "\nMerging it is yours, on GitHub."
        result["pr"] = url
        try:  # the pull request exists by now: a state directory that cannot be made must not hide its URL
            s.state_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass  # emit reports the event it could not write
        s.emit("promotion", url=url, source=source, target=a.target)
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
        if not commits:
            print(note, file=sys.stderr)
    else:
        print(note)


# ---------- setup ------------------------------------------------------------------

def detect_acceptance(root: Path) -> str:
    if (root / "package.json").exists():
        return "node --test {tests}"
    if (root / "pyproject.toml").exists() or (root / "setup.py").exists():
        return "python3 -m pytest -q {tests}"
    if (root / "go.mod").exists():
        return "go test ./{dir}/..."
    return "node --test {tests}"


def cmd_init(a) -> None:
    root = main_root()
    d = root / ".stip"
    d.mkdir(exist_ok=True)
    here = Path(__file__).resolve()
    if here != (d / "stip.py").resolve():
        shutil.copy2(here, d / "stip.py")
        if (here.parent / "stip_tui.py").exists():
            shutil.copy2(here.parent / "stip_tui.py", d / "stip_tui.py")
    cfg_path = d / "config.json"
    if not cfg_path.exists():
        branches = git(root, "branch", "--list", "--format=%(refname:short)").splitlines()
        base = "dev" if "dev" in branches else (git(root, "rev-parse", "--abbrev-ref", "HEAD") or "main")
        cfg = {"base": base, "acceptance": detect_acceptance(root),
               "check": "bash scripts/check.sh" if (root / "scripts" / "check.sh").exists() else "",
               "max_parallel": DEFAULT_CONFIG["max_parallel"], "max_attempts": DEFAULT_CONFIG["max_attempts"],
               "max_cost_usd": DEFAULT_CONFIG["max_cost_usd"], "max_diff_lines": DEFAULT_CONFIG["max_diff_lines"],
               "agents": DEFAULT_CONFIG["agents"]}
        cfg_path.write_text(json.dumps(cfg, indent=2) + "\n")
    gi = root / ".gitignore"
    lines = gi.read_text().splitlines() if gi.exists() else []
    missing = [x for x in GITIGNORE if x not in lines]
    if missing:
        gi.write_text("\n".join(lines + missing).strip() + "\n")
    if not a.no_claude:
        sp = root / ".claude" / "settings.json"
        sp.parent.mkdir(exist_ok=True)
        settings = json.loads(sp.read_text()) if sp.exists() else {}
        deny = settings.setdefault("permissions", {}).setdefault("deny", [])
        deny[:] = [r for r in deny if r not in CHAT_DECISIONS]
        deny += [r for r in CLAUDE_DENY if r not in deny]
        sp.write_text(json.dumps(settings, indent=2) + "\n")
    cfg = json.loads(cfg_path.read_text())
    ci_note = ""
    if a.ci == "github":
        wf = root / CI_WORKFLOW
        if wf.exists():
            ci_note = f"- CI: {CI_WORKFLOW} already exists, left unchanged."
        else:
            s = Stip(root, state=False)
            wf.parent.mkdir(parents=True, exist_ok=True)
            wf.write_text(ci_workflow(s.base, s.branches()))
            ci_note = (f"- CI: wrote {CI_WORKFLOW} (job {CI_JOB}). Commit it, then require the check with: "
                       "python3 .stip/stip.py protect")
    print(f"Stip {VERSION} ready in {root}.")
    print(f"- Base branch: {cfg['base']}. Acceptance: {cfg['acceptance']}. Checks: {cfg['check'] or '(none)'}.")
    print("- Edit .stip/config.json to change them, or the agent commands.")
    print("- Commit .stip/stip.py, .stip/stip_tui.py, .stip/config.json, .gitignore and .claude/settings.json.")
    print("- Watch a run with: python3 .stip/stip.py tui")
    if ci_note:
        print(ci_note)


# ---------- cli ----------------------------------------------------------------------

def main() -> None:
    p = argparse.ArgumentParser(prog="stip", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=VERSION)
    sub = p.add_subparsers(dest="cmd", required=True)
    x = sub.add_parser("init", help="Set Stip up in this repository")
    x.add_argument("--no-claude", action="store_true", help="Do not write Claude Code deny rules")
    x.add_argument("--ci", choices=["github"], help="Also write a CI workflow that runs `stip.py verify` (github: .github/workflows/stip.yml)")
    x = sub.add_parser("verify", help="CI: run the acceptance tests of every merged spec, then the check")
    x.add_argument("ids", nargs="*", metavar="id", help="Only these specs")
    x.add_argument("--json", action="store_true", help="The result as versioned JSON (schema_version)")
    x = sub.add_parser("protect", help="HUMAN: print the branch rules as gh commands (--apply runs them)")
    x.add_argument("--apply", action="store_true", help="Run the gh commands instead of printing them")
    x = sub.add_parser("promote", help="Open or update the promotion pull request into a promotion branch (never merges)")
    x.add_argument("target", help="A branch of the config's promotion list (default: staging, main)")
    x.add_argument("--dry-run", action="store_true", help="Print the title and the body, and call no gh")
    x.add_argument("--json", action="store_true", help="The result as versioned JSON (schema_version)")
    x = sub.add_parser("new", help="Create a spec draft"); x.add_argument("id"); x.add_argument("--title", required=True)
    x = sub.add_parser("draft-test", help="Run a draft's acceptance tests (they must fail before the build)"); x.add_argument("id")
    x = sub.add_parser("approve", help="HUMAN: approve a contract"); x.add_argument("id"); x.add_argument("--said", metavar="WORDS", help="The human's own words that carried the decision, kept in the history")
    x = sub.add_parser("answer", help="HUMAN: answer a parked spec"); x.add_argument("id"); x.add_argument("text")
    x = sub.add_parser("reject", help="HUMAN: send a spec back to the contract"); x.add_argument("id"); x.add_argument("reason"); x.add_argument("--said", metavar="WORDS", help="The human's own words that carried the decision, kept in the history")
    x = sub.add_parser("run", help="Build every ready spec, in parallel, until nothing is left")
    x.add_argument("--only", nargs="+", help="Build only these specs"); x.add_argument("--dry-run", action="store_true", help="Show what would start")
    x = sub.add_parser("check", help="Run a spec's acceptance tests now"); x.add_argument("id")
    x = sub.add_parser("try", help="HUMAN: show (or --run) the try kit"); x.add_argument("id"); x.add_argument("--run", action="store_true")
    g = x.add_mutually_exclusive_group()
    g.add_argument("--local", action="store_true", help="run the command on this machine, never in a sandbox")
    g.add_argument("--sandbox", action="store_true", help="require the burner sandbox, or exit 1")
    x = sub.add_parser("accept", help="HUMAN: merge the PR"); x.add_argument("id")
    x.add_argument("--untried", metavar="REASON", help="Merge without trying it, and keep the reason in the history")
    x = sub.add_parser("status", help="State of every spec")
    x.add_argument("--json", action="store_true", help="The full model, as versioned JSON (schema_version)")
    x = sub.add_parser("log", help="The latest step of a spec, readable: agent messages and tool calls")
    x.add_argument("id"); x.add_argument("--step", type=int, help="Step number instead of the latest")
    x = sub.add_parser("events", help="The event stream (.stip/state/events.ndjson) as NDJSON, oldest first")
    x.add_argument("--id", help="Only this spec's lines (run lines are dropped)")
    x.add_argument("--since", type=int, metavar="SEQ", help="Only lines whose seq is greater")
    x.add_argument("--follow", action="store_true", help="Keep printing new lines until interrupted")
    x = sub.add_parser("tui", help="Live monitor: specs, progress, criteria, agent activity, events")
    x.add_argument("--once", action="store_true", help="Print one snapshot and exit")
    a = p.parse_args()
    try:
        if a.cmd in HUMAN_ONLY and os.environ.get("STIP_AGENT"):
            raise StipError(f"'{a.cmd}' is the human's command; an agent started by Stip cannot run it.")
        if a.cmd == "init":
            cmd_init(a)
            return
        if a.cmd == "verify":
            s = Stip(checkout_root(), state=False)
        else:
            s = Stip(state=a.cmd != "promote")  # promote creates .stip/state only to record a pull request
        globals()["cmd_" + a.cmd.replace("-", "_")](s, a)
    except StipError as e:
        print(e, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
