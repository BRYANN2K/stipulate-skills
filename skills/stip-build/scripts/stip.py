#!/usr/bin/env python3
"""stip: the Stip 3 engine. Python 3.10+ standard library only.

The human is the tech lead. They approve a contract: acceptance criteria and
the acceptance tests that prove them, locked together by a hash. The engine
then runs the build itself. Each spec gets its own branch and worktree. Each
attempt is one fresh agent process. The engine runs the tests and counts the
attempts, has a fresh reviewer read the diff, and opens a draft pull request
with the evidence. On GitHub it then follows the PR's CI: it reruns a red
check once, then has a builder fix it within the spec's budget. A job GitHub
never gave a machine is rerun until it runs: it is not a red check.
Independent specs are built in parallel. Nobody has to be
there: a question outside the contract parks the spec and the run moves on.
With `agents.checker`, no pull request opens before an agent that used the
product saw every criterion hold.

Human commands: init, approve, comment, revise, answer, open, reject, try, accept, protect, status, tui.
For tools and bots: status --json, log, events.
For CI: verify.
Promotion (opens or updates a pull request, never merges): promote.
Define step (an agent may run these): new, draft-test, check.
Build: run.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import difflib
import fnmatch
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import threading
import time
import zoneinfo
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
HUMAN_ONLY = {"approve", "answer", "open", "reject", "accept", "protect", "comment", "revise"}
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
    "max_cost_usd": None,  # dollars: for who pays by the token. On a subscription the plan's own limit is the budget
    "limit_retry_s": 900,
    "limit_wait_hours": 12,
    "max_diff_lines": 400,
    "step_timeout_s": 1800,
    "test_timeout_s": 600,
    "ci_poll_s": 60,
    "ci_wait_s": 1800,
    "ci_no_machine_reruns": 8,
    "qa_timeout_minutes": 60,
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
# Comments and revisions are the human's too: asked for in the chat or the cockpit, never by an agent the engine starts.
DRAFT_REVIEW = ["Bash(*stip.py comment*)", "Bash(*stip.py revise*)"]
# So is a pull request opened before its criteria hold. It may be asked for in the chat, like a rejection.
OPEN_ANYWAY = ["Bash(*stip.py open*)"]
AGENT_DENY = CHAT_DECISIONS + DRAFT_REVIEW + OPEN_ANYWAY + [r for r in CLAUDE_DENY if r.startswith("Bash(")]
# What a spec may cost and touch is decided there, in the main checkout: no work of an agent the engine starts.
AGENT_DENY_FILES = ("drafts/**", "state/**", "config.json")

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


PLAN_HEADING = re.compile(r"^##\s+how it is tested\s*$", re.I)
PLAN_STEP = re.compile(r"^\s*\d+[.)]\s+(.*)$")
PLAN_EXPECT = re.compile(r"^\s*(?:→|->)\s*(.*)$")
PLACEHOLDER = re.compile(r"^<[^<>]*>$")  # an item of the template nobody has written yet
CONTRACT_FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
# A test is named by its definition (a function, a method, a class), never by a call, a comment or a string.
TEST_NAME_AC = re.compile(
    r"(?:\b(?:def|class|func|function|fun|fn|void|sub)\s+(?:\([^)\n]*\)\s*)?(test_?ac[-_]?(\d+)(?!\d)\w*)"
    r"|^[ \t]*(test_?ac[-_]?(\d+)(?!\d)\w*)[ \t]*\([ \t]*\)[ \t]*\{)", re.I | re.M)
TEST_TITLE_AC = re.compile(r"""\b(?:test|it|describe|Run)\s*\(\s*(["'`])(AC-(\d+)\b.*?)\1""")
TEST_DIRS_SKIPPED = {"node_modules", "vendor", "venv", "env", "dist", "build", "target", "__pycache__"}
TEST_FILE_MAX = 512_000  # bytes: a bigger file is data or a bundle, not a test someone reads
NO_PLAN = {"title": "", "steps": [], "expect": []}


def fenced_lines(lines: list[str]) -> set[int]:
    """The indexes of the lines of fenced code blocks, fences included. A block ends at a fence
    of the same character, at least as long, with nothing after it. A fence that never closes
    is plain text: it hides nothing."""
    out: set[int] = set()
    start = mark = None
    for i, line in enumerate(lines):
        m = CONTRACT_FENCE.match(line)
        if not m:
            continue
        if mark is None:
            if m.group(1)[0] == "~" or "`" not in m.group(2):
                start, mark = i, m.group(1)
        elif m.group(1)[0] == mark[0] and len(m.group(1)) >= len(mark) and not m.group(2).strip():
            out.update(range(start, i + 1))
            mark = None
    return out


def contract_lines(text: str):
    """Each line of a contract with whether it belongs to its `## How it is tested` section.
    The lines of a fenced code block are an example: they are left out, so they are never a
    heading, a criterion or an entry."""
    lines = text.splitlines()
    fenced = fenced_lines(lines)
    plan = False
    for i, line in enumerate(lines):
        if i in fenced:
            continue
        if line.startswith("## "):
            plan = bool(PLAN_HEADING.match(line))
            continue
        yield line, plan


def contract_criteria(text: str) -> list[dict]:
    """The acceptance criteria of a contract: lines such as `- AC-1: When ...`.
    The entries of `## How it is tested` say how a criterion is tested: they never add one."""
    out, seen = [], set()
    for line, plan in contract_lines(text):
        m = None if plan else AC_LINE.match(line)
        if m and m.group(1) not in seen:
            seen.add(m.group(1))
            out.append({"id": m.group(1), "text": m.group(2).strip()})
    return out


def test_plan(text: str) -> dict[str, dict]:
    """The `## How it is tested` section of a contract, by criterion: a title, the numbered
    steps and the expected results (`→` lines). A step or a result that goes on over indented
    lines is one string. What cannot be read is left out: a bad section never fails."""
    plan: dict[str, dict] = {}
    entry = parts = None  # the entry being read, and the words of its item still open
    for line, inside in contract_lines(text):
        if not inside:
            continue
        ac, step, expect = AC_LINE.match(line), PLAN_STEP.match(line), PLAN_EXPECT.match(line)
        if ac:
            entry, parts = {"title": [ac.group(2)], "steps": [], "expect": []}, None
            plan.setdefault(ac.group(1), entry)  # the first entry of a criterion wins
            parts = entry["title"]
        elif entry is not None and (step or expect):
            parts = [(step or expect).group(1)]
            entry["steps" if step else "expect"].append(parts)
        elif parts is not None and line.strip() and line[:1].isspace():
            parts.append(line)
        else:
            parts = None
    join = lambda words: " ".join(" ".join(words).split())
    return {k: {"title": join(v["title"]), "steps": [join(x) for x in v["steps"]],
                "expect": [join(x) for x in v["expect"]]} for k, v in plan.items()}


def plan_gap(entry: dict | None) -> str:
    """What an entry of `## How it is tested` lacks, in the words `draft-test` prints, or `""`.
    The template's `<...>` items are not written."""
    entry = entry or NO_PLAN
    written = lambda x: bool(x) and not PLACEHOLDER.match(x)
    if any(written(x) for x in entry["steps"] + entry["expect"]):
        return ""
    return "no steps or results" if written(entry["title"]) else "no entry"


def test_files(tests_dir: Path):
    """The files of a tests folder worth reading for test names: not the vendored, built or
    hidden trees, not the files too big to be a test."""
    for folder, dirs, names in os.walk(tests_dir):
        dirs[:] = sorted(d for d in dirs if d not in TEST_DIRS_SKIPPED and not d.startswith("."))
        for name in sorted(names):
            p = Path(folder, name)
            try:
                if p.is_file() and p.stat().st_size <= TEST_FILE_MAX:
                    yield p
            except OSError:
                continue


def criterion_tests(tests_dir: Path) -> dict[str, list[str]]:
    """The tests of a folder named after a criterion, by criterion: a function, a method or a
    class defined as `test_ac13_...` or `TestAC13...`, or a test whose name starts with `AC-13`."""
    found: dict[str, list[str]] = {}
    for p in sorted(test_files(tests_dir)):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        hits = [(m.start(m.lastindex), m.group(m.lastindex + 1), m.group(m.lastindex))
                for m in TEST_NAME_AC.finditer(text)]
        hits += [(m.start(2), m.group(3), m.group(2)) for m in TEST_TITLE_AC.finditer(text)]
        for _, n, name in sorted(hits):
            names = found.setdefault(f"AC-{int(n)}", [])
            if name not in names:
                names.append(name)
    return found


def planned_criteria(criteria: list[dict], contract: str, tests_dir: Path) -> list[dict]:
    """Criteria with how each is tested: `title`, `steps`, `expect` and `tests`, empty when unwritten."""
    plan, tests = test_plan(contract), criterion_tests(tests_dir)
    return [{**c, **plan.get(c["id"], NO_PLAN), "tests": tests.get(c["id"], [])} for c in criteria]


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


def write_json(path: Path, data: dict) -> str:
    """Write the file in one step, and return its text."""
    text = json.dumps(data, indent=2, ensure_ascii=False)
    tmp = path.with_name(f"{path.name}.{os.getpid()}-{threading.get_ident()}.tmp")  # one per writer: never a mix of two
    try:
        tmp.write_text(text)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return text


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


def append_line(path: Path, record_of) -> dict:
    """Append one JSON line to a file that threads and processes write together. `record_of(fd,
    size)` gives the record once the file lock is held. The line goes out in a single write, on
    a new line even when a crash left a torn one behind."""
    with EVENTS_LOCK:
        fd = os.open(path, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            if fcntl:
                fcntl.flock(fd, fcntl.LOCK_EX)
            size = os.fstat(fd).st_size
            record = record_of(fd, size)
            torn = bool(size) and os.pread(fd, 1, size - 1) != b"\n"
            os.write(fd, (("\n" if torn else "") + json.dumps(record, ensure_ascii=False) + "\n").encode())
            return record
        finally:
            os.close(fd)  # closing releases the lock


def append_event(path: Path, run_id: str | None, kind: str, **fields) -> dict:
    """Append one line to the event stream. The file lock keeps `seq`
    consecutive across threads and processes."""
    return append_line(path, lambda fd, size: {
        "schema_version": EVENTS_SCHEMA, "type": kind, "seq": next_seq(fd, size),
        "ts": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "run_id": run_id, **fields})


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

class TakenOver(Exception):
    """The tech lead rejected, approved or accepted a spec while a run worked on it. The run
    lets it go: their decision stays, and its worker writes nothing more."""


class State(dict):
    """A spec's state. `text` is what the disk held when this object was read or last written: at the
    next write, what another process changed since is told from what this one did. See Stip.write."""

    def __init__(self, text: str = "{}") -> None:
        super().__init__(json.loads(text))
        self.text = text


def approval(st: dict) -> tuple:
    """Which approval a state stands on: another one when the tech lead approved the spec again since."""
    return st.get("contract") or st.get("hash"), st.get("approved_at")


# What spec.json says about the work around a spec, not about what it must do: where it goes, in which order and
# how far. It may be corrected once the spec is approved, and the approval holds. See Stip.draft_changed.
SETTINGS = ("depends_on", "docs", "files", "group", "max_attempts", "max_cost_usd", "risk")


NO_CEILING = 1e9  # dollars: what a state keeps when no ceiling is set. An older engine can compare it


def written_settings(spec: dict) -> dict:
    """The settings as spec.json writes them, to tell later which ones were corrected."""
    return {k: spec[k] for k in SETTINGS if k in spec}


def settings_of(cfg: dict, sid: str, spec: dict) -> dict:
    """What a spec's state keeps of its settings. Raises StipError when one cannot be read."""
    lists = {k: spec.get(k) or [] for k in ("depends_on", "docs", "files")}
    try:
        if not all(isinstance(v, list) and all(isinstance(x, str) for x in v) for v in lists.values()):
            raise TypeError("depends_on, docs and files are lists of names")
        ceiling, group = spec.get("max_cost_usd", cfg["max_cost_usd"]), spec.get("group") or sid
        ceiling = NO_CEILING if ceiling is None else float(ceiling)
        if not (isinstance(group, str) and math.isfinite(ceiling)):
            raise ValueError("group is a name, max_cost_usd a number")
        return {"depends_on": lists["depends_on"], "group": group,
                # docs are written too, so they are claimed like code; no files listed means "runs alone"
                "files": sorted({*lists["files"], *lists["docs"]}) if lists["files"] else [],
                "max_attempts": int(spec.get("max_attempts", cfg["max_attempts"])),
                "max_cost_usd": ceiling}
    except (TypeError, ValueError, OverflowError) as e:
        raise StipError(f"{sid}: a setting of its spec.json cannot be read: {e}") from e


NOTHING = object()  # a key that is not there
GROWING = {"history", "evidence", "decisions", "answers", "previous_builds"}  # the lists only ever added to


def merged(before: object, ours: object, theirs: object, grows: bool = False) -> object:
    """One value of a state that two processes read as `before`, one of them left as `ours` and the
    other wrote as `theirs`. What one side did not touch comes from the other. In a list that `grows`,
    both sides' new entries are kept; in a mapping, each key is merged. On a real conflict, ours stays."""
    if ours == before or ours == theirs:
        return theirs
    if theirs == before:
        return ours
    if isinstance(ours, dict) and isinstance(theirs, dict):
        before = before if isinstance(before, dict) else {}
        both = {k: merged(before.get(k, NOTHING), ours.get(k, NOTHING), theirs.get(k, NOTHING)) for k in {**theirs, **ours}}
        return {k: v for k, v in both.items() if v is not NOTHING}
    if grows and isinstance(ours, list) and isinstance(theirs, list):
        before = before if isinstance(before, list) else []
        if ours[:len(before)] == before:
            return theirs + ours[len(before):]
    return ours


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
        self.budget_hit: tuple[float, float] | None = None  # (spent, budget) when the daily budget paused a spec of this run
        self.blocked: set[str] = set()  # specs whose agent could not start: this run does not start them again
        self.stack_on: dict[str, str] = {}  # spec -> the one that owns files it shares, and whose branch it starts on: see schedule
        self.asks_github = False  # `run` does, once; the views read what it was told: see merges_as
        self.method: str | None = None
        self.no_machine_reruns: dict[str, int] = {}  # per spec, for this command: see follow_ci
        self.held = threading.local()  # the spec this thread works on, and the status it left it with: see hold

    def draft(self, sid: str) -> Path:
        return self.dir / "drafts" / sid

    def worktree(self, sid: str) -> Path:
        return self.dir / "worktrees" / sid

    def state_path(self, sid: str) -> Path:
        return self.state_dir / f"{sid}.json"

    def load(self, sid: str, must: bool = True) -> State:
        p = self.state_path(sid)
        if not p.exists():
            if must:
                raise StipError(f"Unknown spec, or not approved yet: {sid}")
            return State()
        return State(p.read_text())

    @contextlib.contextmanager
    def hold(self, sid: str, status: str, st: dict | None = None):
        """A run works on the spec for minutes or hours, with its state in memory, while the tech lead's
        commands write the same file. Inside this block, in this thread, a write raises TakenOver when
        they changed the status or approved the spec again. `status` is the one the run left the spec
        with; `st` is the state it decided on, when it read it before the block."""
        self.held.sid, self.held.status = sid, status
        try:
            disk = self.load(sid)
            self.held.approval = approval(disk if st is None else st)
            self.still_held(sid, disk)
            yield
        finally:
            self.held.sid = self.held.status = self.held.approval = None

    def still_held(self, sid: str, disk: dict) -> None:
        """Raise TakenOver when this thread holds the spec and the tech lead decided something since."""
        if getattr(self.held, "sid", None) == sid and (
                disk.get("status") != self.held.status or approval(disk) != self.held.approval):
            raise TakenOver(disk.get("status"))

    @contextlib.contextmanager
    def locked(self):
        """What happens inside is one step for the other threads and processes: nobody else writes a
        state meanwhile. A thread that is already inside goes on."""
        if getattr(self.held, "locked", False):
            yield
            return
        fd = os.open(self.state_dir / "states.lock", os.O_RDWR | os.O_CREAT, 0o644)
        try:
            if fcntl:
                fcntl.flock(fd, fcntl.LOCK_EX)
            self.held.locked = True
            yield
        finally:
            self.held.locked = False
            os.close(fd)  # closing releases the lock

    def catch_up(self, sid: str, st: dict) -> None:
        """Take into `st` what another process wrote since it was read: a ticked scenario or an answer
        for a run, the draft PR or the cost of a step for a command. What both changed keeps the value of
        `st`, see merged. Raises TakenOver when this thread holds the spec and it was taken over."""
        if not isinstance(st, State) or not self.state_path(sid).exists():
            return
        disk = self.load(sid)
        self.still_held(sid, disk)
        if disk.text == st.text:
            return
        read = json.loads(st.text)
        for key in {**read, **disk}:
            before, ours, theirs = (x.get(key, NOTHING) for x in (read, st, disk))
            if theirs == before:
                continue
            if key == "cost_usd" and ours not in (before, NOTHING):  # an agent step here, a QA run there: both were paid
                value = round(ours + disk.get(key, 0) - read.get(key, 0), 4)
            elif key == "tokens" and isinstance(ours, dict) and isinstance(theirs, dict):
                was = before if isinstance(before, dict) else {}
                value = {k: ours.get(k, 0) + theirs.get(k, 0) - was.get(k, 0) for k in {**theirs, **ours}}
            else:
                value = merged(before, ours, theirs, key in GROWING)
            st.pop(key, None) if value is NOTHING else st.update({key: value})
        st.text = disk.text

    def write(self, sid: str, st: dict) -> None:
        """Write the state without a history entry. Reading the disk again, merging and writing is one
        step for the other threads and processes."""
        with self.locked():
            self.catch_up(sid, st)
            text = write_json(self.state_path(sid), st)
        if isinstance(st, State):
            st.text = text
        if getattr(self.held, "sid", None) == sid:
            self.held.status = st.get("status")

    def leave(self, sid: str, event: str, change) -> None:
        """The last write of a worker whose spec was taken over: `change` puts into the state what it
        just did and nobody else knows, such as the pull request it opened. The rest stays as it is.
        A write that fails is told and nothing more: the tech lead's decision is on the disk already."""
        self.held.sid = None
        try:
            st = self.load(sid)
            change(st)
            self.save(sid, st, event)
        except (OSError, ValueError, StipError) as e:
            say(f"{sid}: not written in its state: {event}: {e}")

    def save(self, sid: str, st: dict, event: str, said: str | None = None) -> None:
        """Add one history entry and write the state. `said` keeps the human's own words behind a decision."""
        st.setdefault("history", []).append({"at": now(), "event": event, **({"said": said} if said else {})})
        self.write(sid, st)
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
        return [State(p.read_text()) for p in sorted(self.state_dir.glob("*.json"))]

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

    def contract_digest(self, sid: str) -> str:
        """What an approval holds for: the draft's contract, its tests and its spec.json, without the settings."""
        spec = self.spec_json(sid)
        if not isinstance(spec, dict):
            raise StipError(f"The spec.json of {sid} is not a JSON object.")
        h = hashlib.sha256(json.dumps({k: v for k, v in spec.items() if k not in SETTINGS}, sort_keys=True).encode())
        h.update(self.digest([f for f in self.contract_files(sid) if f[0] != "spec.json"]).encode())
        return h.hexdigest()

    def draft_changed(self, st: dict) -> bool:
        """Whether the draft is not what the tech lead approved any more. Corrected settings are no reason to approve
        again, unless an approval would refuse them: the build takes them, see take_settings. An approval older than
        this rule holds for the whole draft."""
        if self.digest(self.contract_files(st["id"])) == st.get("hash"):
            return False
        try:
            return (st.get("contract") != f"{st.get('approved_at')} {self.contract_digest(st['id'])}"
                    or bool(self.settings_problems(st["id"], self.spec_json(st["id"]))))
        except StipError:
            return True

    def settings_problems(self, sid: str, spec: dict) -> list[str]:
        """Why the settings of a draft cannot be built with, in words for the tech lead."""
        try:
            new = settings_of(self.cfg, sid, spec)
        except StipError as e:
            return [str(e)]
        problems = [f"unknown dependency: {dep}" for dep in new["depends_on"]
                    if not self.state_path(str(dep)).exists() and not self.draft(str(dep)).exists()]
        inputs = self.project_inputs()
        owned = [e for e in [*(spec.get("files") or []), *(spec.get("docs") or [])] if inputs and overlaps([e], inputs)]
        if owned:
            problems.append("only the tech lead changes the project inputs (" + ", ".join(inputs) + "): remove "
                            + ", ".join(owned) + " from files and docs")
        return problems

    def with_settings(self, st: dict) -> dict:
        """A spec as the next run will start it, or go on with it: with the settings its draft has now, when they can be
        read. See take_settings, which writes them down."""
        goes_on = st.get("status") == "resume" and not st.get("pr")
        if not (goes_on or st.get("status") == "approved") or not self.draft(st["id"]).exists() or self.draft_changed(st):
            return st
        try:
            new = settings_of(self.cfg, st["id"], self.spec_json(st["id"]))
        except StipError:
            return st
        return {**st, **new, **({"depends_on": st.get("depends_on", [])} if goes_on else {})}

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
    def builder_sandbox(self) -> str | None:
        """The burner recipe the builder steps run in, or None when they run on this machine.
        A value that is not a recipe id is refused: a builder never falls back to the host."""
        value = self.cfg.get("builder_sandbox")
        if value is None or value == "":
            return None
        if not (isinstance(value, str) and QA_RECIPE.match(value)):
            raise StipError(f"builder_sandbox in .stip/config.json must be a burner recipe id such as "
                            f"\"dev/agent-dev\", not {value!r}")
        return value

    def checker(self) -> list[str] | None:
        """The command of `agents.checker`, or None when nobody checks the criteria."""
        cmd = self.cfg["agents"].get("checker")
        if not cmd:
            return None
        if not (isinstance(cmd, list) and all(isinstance(x, str) for x in cmd) and cmd[0].strip()):
            raise StipError(f"agents.checker in .stip/config.json must be a command, as a list of words, not {cmd!r}")
        return cmd

    def step_dir(self, sid: str, kind: str, prompt: str) -> Path:
        """A new folder for one step's record, with its prompt."""
        steps = self.state_dir / sid / "steps"
        steps.mkdir(parents=True, exist_ok=True)
        sdir = steps / f"{len(list(steps.iterdir())) + 1:02d}-{kind}"
        sdir.mkdir()
        (sdir / "prompt.md").write_text(prompt)
        return sdir

    def sandbox_step(self, recipe: str, prompt: str, wt: Path, sid: str, kind: str) -> dict:
        """One builder step in a burner sandbox, in place of `agents.builder`: burner works on a
        copy of the worktree and returns a patch, which is applied here. Same record and same
        result as `agent`, plus `sandbox_error` when nothing could be applied. Only `type`,
        `name` and `report` are read from burner's events, and `metrics.cost_usd` from report.json."""
        sdir = self.step_dir(sid, kind, prompt)
        burner = shutil.which("burner")
        cmd = [burner or "burner", "run", recipe, "--target", str(wt), "--prompt-file", str(sdir / "prompt.md"),
               "--runs-dir", str(self.state_dir / sid / "sandbox"), *BURNER_MACHINE_FLAGS]
        (sdir / "command.txt").write_text(shlex.join(cmd) + "\n")
        if not burner:
            raise StipError(BUILDER_SANDBOX_NO_BURNER)
        started = now()
        live_path = self.state_dir / sid / "live.json"
        live = {"step": sdir.name, "role": "builder", "kind": kind, "started": started,
                "activity": "starting the sandbox", "at": started, "events": 0, "ended": None}
        write_json(live_path, live)
        done: list[dict] = []

        def on_line(line: str) -> None:
            try:
                event = json.loads(line)
            except ValueError:
                return
            if not isinstance(event, dict):
                return
            live["events"] += 1
            if event.get("type") == "done":
                done.append(event)
            elif event.get("type") == "step" and event.get("name"):
                live.update(activity=f"sandbox: {' '.join(str(event['name']).split())}"[:160], at=now())
                write_json(live_path, live)

        # the builder itself is inside the sandbox; STIP_AGENT still marks whatever burner starts here
        r = run(cmd, self.root, timeout=float(self.cfg["step_timeout_s"]),
                env={**os.environ, "STIP_AGENT": "builder", "STIP_SPEC": sid}, on_line=on_line)
        live.update(ended=now(), activity="timed out" if r.timed_out else "finished")
        write_json(live_path, live)
        last = [x for x in r.err.strip().splitlines() if x.strip()][-5:]
        detail = (": " + tail("\n".join(last), 500)) if last else ""
        text, cost, error, run_dir, refused, blocked = "", 0.0, "", None, "", ""
        report = done[-1].get("report") if done else None
        if r.timed_out:
            error = f"{SANDBOX_NO_REPORT}: burner ran longer than the step timeout{detail}"
        elif not done and r.code == 2:
            # burner's usage error: the same command would be refused again, so no attempt can fix it
            # the contract's test for a refusal. Without a usage listing it may be a crash that exits 2:
            # still parked, since nothing tells the two apart, but said so, with the last lines.
            line, usage = burner_error_line(r.err)
            where = "" if usage else (f", no usage listing: burner may have crashed; see "
                                      f"{os.path.relpath(sdir / 'output.txt', self.root)}")
            error = refused = f"{SANDBOX_REFUSED} (exit 2{where}): {line or 'burner gave no message'}"
        elif not done:
            error = f"{SANDBOX_NO_REPORT}: burner gave no done event (exit {r.code}){detail}"
        elif not (isinstance(report, str) and report):
            error = f"{SANDBOX_NO_REPORT}: burner ended without a report (exit {r.code}){detail}"
        else:
            run_dir = (Path(report) if Path(report).is_absolute() else self.root / report).parent
            if not run_dir.is_dir():
                error, run_dir = f"{SANDBOX_NO_REPORT}: {run_dir} is not a folder (exit {r.code}){detail}", None
        applied = ""
        if run_dir is not None:
            changed = False
            try:
                report_data = json.loads((run_dir / "report.json").read_text())
                cost = report_cost(report_data)
                changed = sandbox_reports_change(report_data)
            except (OSError, ValueError, AttributeError):
                pass  # no readable cost: 0, as for an agent CLI that reports none
            agent_log = sandbox_file(run_dir, SANDBOX_AGENT_LOG, SANDBOX_LOGS)[0]
            if agent_log:
                blocked = could_not_start(agent_log.decode("utf-8", errors="replace"))
                if cost and not plan_limit(blocked):  # it worked, then failed: its attempt counts
                    blocked = ""
            # The agent in the sandbox can write this folder: every file is checked before any is
            # used, so a link beside a good patch still applies nothing.
            found: dict[str, bytes | None] = {}
            for name in (SANDBOX_PATCH, *SANDBOX_REPLIES):
                found[name], linked = sandbox_file(run_dir, name)
                if linked:
                    error = f"{SANDBOX_LINK}: {sandbox_path(run_dir, name)}"
                    break
            patch = found.get(SANDBOX_PATCH)
            if not error and patch is None and changed:
                error = f"{SANDBOX_NO_PATCH}: {sandbox_path(run_dir, SANDBOX_PATCH)}"
            if not error and patch and patch.strip():
                # git apply is all or nothing: a patch that fails leaves the worktree as it was.
                # It gets the bytes that were checked, never the path, which could change meanwhile.
                p = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=str(wt), input=patch,
                                   capture_output=True, check=False)
                if p.returncode != 0:
                    said = (p.stderr or p.stdout).decode("utf-8", errors="replace").strip()
                    error = f"{SANDBOX_BAD_PATCH}: {tail(said, 1500) or f'git apply exit {p.returncode}'}"
                else:
                    applied = str(sandbox_path(run_dir, SANDBOX_PATCH))
            if not error:
                for name in SANDBOX_REPLIES:
                    if found.get(name) is not None:
                        text = found[name].decode("utf-8", errors="replace")
                        break
        if error:
            text = error
        (sdir / "output.txt").write_text(r.out + (f"\n--- stderr ---\n{r.err}" if r.err.strip() else ""))
        meta = {"role": "builder", "kind": kind, "started": started, "seconds": round(r.seconds, 1),
                "exit": r.code, "timed_out": r.timed_out, "cost_usd": cost, "tokens": no_tokens(),
                "session_id": None,
                "sandbox": {"recipe": recipe, "run_dir": str(run_dir) if run_dir else None,
                            "patch": applied or None, "error": error or None}}
        (sdir / "meta.json").write_text(json.dumps(meta, indent=2))
        return {"text": text, "code": r.code, "timed_out": r.timed_out, "cost": cost, "tokens": no_tokens(),
                "seconds": r.seconds, "err": r.err, "step": sdir.name, "sandbox_error": error,
                "sandbox_refused": refused, "blocked": blocked}

    def agent(self, role: str, prompt: str, cwd: Path, sid: str, kind: str) -> dict:
        """Start one agent process for one step and keep a record of it:
        prompt, command, output, duration, cost."""
        if role == "builder" and kind != "revise" and self.builder_sandbox():
            return self.sandbox_step(self.builder_sandbox(), prompt, cwd, sid, kind)
        cmd = list(self.cfg["agents"][role])
        sdir = self.step_dir(sid, kind, prompt)
        if Path(cmd[0]).name == "claude":
            reader = role == "reviewer" and bool(self.builder_sandbox())
            if reader:  # it runs here, in a worktree a builder wrote
                cmd = reads_only(cmd)
            # an agent never decides for the human: denied here, and refused again under STIP_AGENT
            cmd = with_agent_deny(cmd, self.root if reader else cwd, role,
                                  outside_instructions(self.root) if self.cfg.get("isolate", True) else None,
                                  None if kind == "revise" else self.dir)  # a revision writes the draft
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
        text, cost, session, tokens = r.out, 0.0, None, no_tokens()
        candidates = [r.out] + [ln for ln in reversed(r.out.splitlines()) if '"result"' in ln]
        for blob in candidates:
            try:
                d = json.loads(blob)
            except ValueError:
                continue
            if isinstance(d, dict) and "result" in d:
                text, cost, session = str(d.get("result") or ""), float(d.get("total_cost_usd") or 0), d.get("session_id")
                tokens = tokens_of(d.get("usage"))
                break
        meta = {"role": role, "kind": kind, "started": started, "seconds": round(r.seconds, 1),
                "exit": r.code, "timed_out": r.timed_out, "cost_usd": cost, "tokens": tokens,
                "session_id": session}
        (sdir / "meta.json").write_text(json.dumps(meta, indent=2))
        return {"text": text, "code": r.code, "timed_out": r.timed_out, "cost": cost, "tokens": tokens,
                "seconds": r.seconds, "err": r.err, "step": sdir.name,
                "blocked": "" if r.timed_out else could_not_start(r.out)}


TOKEN_KEYS = ("in", "out", "cache")
BUILDER_SANDBOX_NO_BURNER = "builder_sandbox is set but burner is not found"
SANDBOX_BAD_PATCH = "the sandbox patch did not apply"
SANDBOX_NO_REPORT = "the sandbox gave no report"
SANDBOX_REFUSED = "burner refused the run"
SANDBOX_NO_PATCH = "the sandbox patch is missing"
SANDBOX_LINK = "the sandbox left a link instead of a file"
# Where a burner run leaves the builder's work, under its run folder.
SANDBOX_ARTIFACTS = ("workspace", "evidence", "artifacts")
SANDBOX_PATCH = "changes.patch"
SANDBOX_REPLIES = ("reply.json", "summary.md")  # the first one present is the step's reply
# Where burner keeps what the agent's command printed, under the same run folder.
SANDBOX_LOGS = ("logs",)
SANDBOX_AGENT_LOG = "agent.log"
BLOCKED_MESSAGE = 300  # characters of an agent's message that the history and the status show


# How an agent says that the plan it runs on is used up for now: "You've hit your session limit · resets 3:45pm",
# "You've hit your weekly limit · resets Dec 26, 1am (Europe/Brussels)", "Claude AI usage limit reached|1735052400".
# What only a person can lift is no such limit: a spending cap, the monthly allowance of an organisation, "You've
# reached your Opus limit for this week. Switch models".
PLAN_LIMIT = re.compile(r"\b(?:hit|reached) your (?:[\w'-]+ ){0,4}limit\b(?! for this week)"
                        r"|\b(?:usage|session|weekly|hour|opus|sonnet) limit (?:reached|exceeded)\b"
                        r"|\bout of extra usage\b", re.I)
# A result that is not called an error counts too, when it is such a message and nothing else: never an agent's report.
LIMIT_ALONE = re.compile(rf"(?:(?:claude|claude ai|opus|sonnet|fable|you['’]ve|you['’]re|you have|you are|\d+)[ -])?(?:{PLAN_LIMIT.pattern})"
                         r" *(?:\.(?: your limit will reset\b.*)?|[|·∙].*)?", re.I)
LIMIT_RESETS = re.compile(r"\b(?:resets?|try again)(?: at| on)?(?: (?P<day>[a-z]{3,9})(?: (?P<date>\d{1,2}))?,?(?: at)?)?"
                          r" (?P<hour>\d{1,2})(?::(?P<minute>\d{2}))? ?(?P<half>[ap])m\b(?: \((?P<zone>[\w/+-]+)\))?", re.I)
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
WEEKDAYS = "mon tue wed thu fri sat sun".split()


def plan_limit(said: str) -> bool:
    """Whether an agent's message says that the plan's limit is reached: it passes by itself, in some hours."""
    found = PLAN_LIMIT.search(said)
    return bool(found) and not re.search(r"\b(?:spend|context|monthly)\b", found[0], re.I)


def limit_wait(said: str, at: float | None = None) -> float | None:
    """How many seconds until a plan's limit is over, and one minute more, from the moment its message gives. None when
    this machine cannot place it: no time in the message, a time zone it does not know, a moment that just passed.
    A time without its day that is more than six hours away is one that just passed too."""
    found = LIMIT_RESETS.search(said)
    if not found:
        return None
    clock = datetime.datetime.fromtimestamp(time.time() if at is None else at, datetime.timezone.utc)
    zone, day = found["zone"], (found["day"] or "")[:3].lower()
    try:
        here = clock.astimezone(datetime.timezone.utc if zone == "UTC" else zoneinfo.ZoneInfo(zone) if zone else None)
        then = here.replace(hour=int(found["hour"]) % 12 + 12 * (found["half"].lower() == "p"),
                            minute=int(found["minute"] or 0), second=0, microsecond=0)
        if day in MONTHS:
            then = then.replace(month=MONTHS.index(day) + 1, day=int(found["date"]))
            if abs((then - here).days) > 180:  # a day of January, read in December
                then = then.replace(year=then.year + (1 if then < here else -1))
        elif day in WEEKDAYS:
            then += datetime.timedelta(days=(WEEKDAYS.index(day) - here.weekday()) % 7 or 7 * (then <= here))
            if then - here > datetime.timedelta(days=7, minutes=-30):
                return None
        elif day:
            return None
        elif then <= here:
            then += datetime.timedelta(days=1)
    except (ValueError, TypeError, KeyError, OSError):  # no such day, or no such zone here
        return None
    left = then.timestamp() - clock.timestamp()
    return left + 60.0 if 0 < left and (day or left <= 6 * 3600) else None


CUT_SHORT = ("The plan's limit stopped this attempt in the middle: what it had done is in the worktree. "
             "Go on from there.")


def agent_worked(res: dict) -> bool:
    return bool(res["cost"] or (res.get("tokens") or {}).get("out"))


def could_not_start(out: str) -> str:
    """Why the agent that printed `out` could not start, as the first line of its message, or ''. Its
    last result then has `is_error` true, no cost and no output token: an expired login, for instance.
    An output without a result, or whose agent worked before it failed, gives ''. The plan's limit is the
    exception: it stops an agent in the middle of its work, and that is not the work's fault."""
    for text in [out, *reversed(out.split("\n"))]:
        if '"result"' not in text:
            continue
        try:
            found = json.loads(text)
        except (ValueError, RecursionError):
            continue
        for d in reversed(found if isinstance(found, list) else [found]):  # one result, or every event in one array
            if not isinstance(d, dict) or d.get("type", "result") != "result" or not ("type" in d or "result" in d):
                continue
            lines = [" ".join(x.split()) for x in str(d.get("result") or "").splitlines() if x.strip()]
            said = "".join(c for c in lines[0] if c.isprintable()) if lines else ""
            failed = d.get("is_error") is True
            limited = plan_limit(said) and (failed or (len(lines) == 1 and bool(LIMIT_ALONE.fullmatch(said))))
            if not limited and (not failed or dollars(d.get("total_cost_usd")) or tokens_of(d.get("usage"))["out"]):
                return ""
            if len(said) > BLOCKED_MESSAGE:
                said = said[:BLOCKED_MESSAGE - 1] + "…"
            return said or "(it gave no message)"
    return ""


def sandbox_path(run_dir: Path, name: str) -> Path:
    return run_dir.joinpath(*SANDBOX_ARTIFACTS, name)


def sandbox_reports_change(report) -> bool:
    """Whether report.json says the builder changed something: it lists artifacts/changes.patch,
    or metrics.files_changed is above 0."""
    if not isinstance(report, dict):
        return False
    listed = report.get("artifacts")
    for item in listed if isinstance(listed, list) else []:
        path = item.get("path") if isinstance(item, dict) else item
        if path == f"{SANDBOX_ARTIFACTS[-1]}/{SANDBOX_PATCH}":
            return True
    metrics = report.get("metrics")
    n = metrics.get("files_changed") if isinstance(metrics, dict) else None
    return isinstance(n, (int, float)) and not isinstance(n, bool) and n > 0


def sandbox_file(run_dir: Path, name: str, folder: tuple[str, ...] = SANDBOX_ARTIFACTS) -> tuple[bytes | None, bool]:
    """One file a sandboxed builder left in `folder`: `(content, linked)`. The content is None when the file
    is not there. `linked` is True, with no content, when the file may not be read: it or a
    folder above it (below the run folder) is a symbolic link, it is not a regular file, or it
    is not really inside the run folder. The agent in the sandbox writes this folder, so a link
    there would make the engine read a file of this machine."""
    here = run_dir
    parts = (*folder, name)
    info = None
    for i, part in enumerate(parts):
        here = here / part
        try:
            info = os.lstat(here)
        except FileNotFoundError:
            return None, False
        except OSError:
            return None, True
        wanted = stat.S_ISREG if i == len(parts) - 1 else stat.S_ISDIR
        if not wanted(info.st_mode):  # a link, or a fifo, a device, a folder in place of the file
            return None, True
    if os.path.realpath(here) != os.path.join(os.path.realpath(run_dir), *parts):
        return None, True
    try:
        fd = os.open(here, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    except OSError:
        return None, True
    with os.fdopen(fd, "rb") as f:
        opened = os.fstat(f.fileno())
        # the file that was checked, not one swapped in between the check and the open
        if not stat.S_ISREG(opened.st_mode) or (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino):
            return None, True
        return f.read(), False


# The machine mode of the `burner` command: never prompt, events as NDJSON on stdout.
BURNER_MACHINE_FLAGS = ("--yes", "--json")


def burner_error_line(err: str) -> tuple[str, bool]:
    """Where burner says why it refused a run, and whether it printed its usage listing.
    With a usage listing: the line before it. Without one, no line is known to be the error
    (a crash ends on a stack, not on its cause): the last lines, joined."""
    lines = [" ".join(x.split()) for x in err.splitlines() if x.strip()]
    for i, line in enumerate(lines):
        if line.lower().startswith("usage"):
            return (tail(lines[i - 1], 300) if i else ""), True
    return tail(" | ".join(lines[-5:]), 500), False


def whole(n: object) -> int:
    """A count as a non-negative integer; anything else is zero."""
    return int(n) if isinstance(n, (int, float)) and not isinstance(n, bool) and 0 < n < float("inf") else 0


def dollars(value: object) -> float:
    """A recorded cost in dollars; anything but a positive number is zero."""
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 < value < float("inf") else 0.0


def report_cost(report: object) -> float:
    """What a burner run cost: `metrics.cost_usd` of its report.json, 0 when it gives none."""
    metrics = report.get("metrics") if isinstance(report, dict) else None
    return dollars(metrics.get("cost_usd")) if isinstance(metrics, dict) else 0.0


def no_tokens() -> dict:
    return dict.fromkeys(TOKEN_KEYS, 0)


def tokens_of(usage: object) -> dict:
    """The tokens of one agent result, from its `usage`: `in` is what the model read afresh
    (input and cache creation), `out` what it wrote, `cache` what it read from the cache.
    A missing or unreadable number counts as zero: an agent CLI that reports differently never breaks a run."""
    usage = usage if isinstance(usage, dict) else {}
    return {"in": whole(usage.get("input_tokens")) + whole(usage.get("cache_creation_input_tokens")),
            "out": whole(usage.get("output_tokens")), "cache": whole(usage.get("cache_read_input_tokens"))}


def spec_tokens(st: dict) -> dict:
    """The tokens a spec's steps have used so far; zeros for a state that predates them."""
    kept = st.get("tokens")
    kept = kept if isinstance(kept, dict) else {}
    return {k: whole(kept.get(k)) for k in TOKEN_KEYS}


def sum_tokens(many) -> dict:
    total = no_tokens()
    for one in many:
        for k in TOKEN_KEYS:
            total[k] += whole(one.get(k))
    return total


def charge(st: dict, res: dict) -> None:
    """Add one agent step's cost and tokens to its spec's state."""
    st["cost_usd"] = round(st.get("cost_usd", 0.0) + res["cost"], 4)
    st["tokens"] = sum_tokens([spec_tokens(st), res.get("tokens") or {}])


def stamp_time(stamp) -> float | None:
    """A state's time stamp as seconds since the epoch; None when missing or unreadable."""
    try:
        return time.mktime(time.strptime(str(stamp), "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, OverflowError):
        return None


def agent_seconds(s: "Stip", sid: str) -> float:
    """The seconds of every agent step of a spec (builds, reviews, fixes, CI fixes and their
    reviews), as each step's meta.json records them. A draft's revisions keep their own time;
    a step without readable `seconds` counts as zero."""
    total = 0.0
    for meta in sorted((s.state_dir / sid / "steps").glob("*/meta.json")):
        try:
            m = json.loads(meta.read_text())
            if isinstance(m, dict) and m.get("kind") != "revise":
                total += max(0.0, float(m.get("seconds") or 0))
        except (OSError, ValueError, TypeError):
            continue
    return round(total, 1)


def spec_time(s: "Stip", st: dict, at: float | None = None) -> dict | None:
    """`time` in `status --json`: `agents`, the agents' own seconds, and `total`, the seconds
    from the spec's start until it was ready for the human: the time its CI was seen passing,
    the draft PR's time when the PR has no CI, and until now while it is not ready yet.
    None for a spec that has not started."""
    started = stamp_time(st.get("started_at"))
    if started is None:
        return None
    status, ci = st.get("status"), st.get("ci") or {}
    end = None
    if status in {"pr", "merged", "rejected", "changed"}:
        end = stamp_time(st.get("finished_at")) or next(
            (stamp_time(h.get("at")) for h in st.get("history") or [] if h.get("event") == "draft pr"), None)
        if ci_state(st) == "pass":
            end = stamp_time(ci.get("at")) or end
        elif status == "pr" and ci_state(st) != "none":
            end = None  # its CI is pending or red: not ready yet
        elif end is None and status != "pr":  # stopped before any PR: its last event is its end
            end = next((stamp_time(h.get("at")) for h in reversed(st.get("history") or [])), None)
    end = (time.time() if at is None else at) if end is None else end
    return {"agents": agent_seconds(s, st["id"]), "total": round(max(0.0, end - started), 1)}


def format_tokens(n: int) -> str:
    """A number of tokens as DESIGN.md writes it: 999, 186k (rounded), 2.41M (two decimals, trailing zeros dropped)."""
    n = int(n)
    if n < 1000:
        return str(n)
    if n < 999_500:
        return f"{(n + 500) // 1000}k"
    return f"{(n + 5000) // 10_000 / 100:.2f}".rstrip("0").rstrip(".") + "M"


def reads_only(cmd: list[str]) -> list[str]:
    """The claude command of a reviewer that can run nothing a builder wrote. It loads no settings
    file: a hook in the worktree's .claude/settings.json is a command. It has the tools that read
    files and no other. Its own `--tools` and `--setting-sources` go: claude adds up repeated `--tools`."""
    kept, i = [], 0
    while i < len(cmd):
        flag = cmd[i].split("=", 1)[0]
        i += 1
        if flag not in {"--tools", "--setting-sources"}:
            kept.append(cmd[i - 1])
        elif "=" not in cmd[i - 1]:
            i += flag == "--setting-sources"  # one value; `--tools` takes all that follow, up to the next flag
            while flag == "--tools" and i < len(cmd) and not cmd[i].startswith("-"):
                i += 1
    return kept + ["--setting-sources=", "--tools=Read,Grep,Glob"]


def with_agent_deny(cmd: list[str], cwd: Path, role: str, excludes: list[str] | None, locked: Path | None = None) -> list[str]:
    """The claude command with the deny rules for the human's commands, and for the engine's own
    files under `locked`, in its `--settings`. Settings the command already carries (JSON or a file, as
    `--settings X` or `--settings=X`) are kept and the rules are added to
    them, so an agent with its own settings is no less blocked. `excludes`
    is only set when the engine writes the settings itself."""
    rules = AGENT_DENY + [f"{tool}(/{locked}/{x})" for x in AGENT_DENY_FILES for tool in ("Edit", "Write") if locked]
    at = next((i for i, c in enumerate(cmd) if c == "--settings" or c.startswith("--settings=")), None)
    if at is None:
        settings: dict = {"permissions": {"deny": rules}}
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
    perms["deny"] += [r for r in rules if r not in perms["deny"]]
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

## How it is tested
- AC-1: <a short title>
  1. <a step of the test, in plain words>
  2. <the next step>
  → <a result the test expects>
- AC-2: <a short title>
  1. <a step>
  → <an expected result>

## Builders' latitude
- Decide alone: <naming, internal structure, reversible choices inside the owned files>
- Park: <scope, public API, data migration, new dependency, security>

## Risks and rollback
- <risk>: <mitigation>
- Rollback: <revert the merge, flag, etc.>
"""


# ---------- the PR's title and its public description ---------------------------------
PR_TYPES = ("feat", "fix", "perf", "refactor", "docs", "test", "build", "ci", "chore", "revert")
PR_SCOPE = re.compile(r"[a-z0-9-]*\Z")
PR_TITLE_MAX = 72


def pr_title(spec: dict, sid: str, fallback: str = "") -> str:
    """The Conventional Commits title of a spec's PR, and of its merge: `type(scope)!: title`.
    A spec without a type is a `feat`, one without a scope takes its id."""
    kind = str(spec.get("type") or "").strip() or "feat"
    scope = str(spec.get("scope") or "").strip() or sid
    bang = "!" if str(spec.get("breaking") or "").strip() else ""
    title = " ".join(str(spec.get("title") or fallback or sid).split())
    return f"{kind}({scope}){bang}: {title}"


def pr_title_problems(spec: dict, sid: str) -> list[str]:
    """What stops `approve`: an unknown type, a bad scope, a title that is too long."""
    problems = []
    kind, scope = spec.get("type", "feat"), spec.get("scope", "")
    if kind not in PR_TYPES:
        problems.append(f"unknown type {kind!r} in spec.json: use one of {', '.join(PR_TYPES)}")
    if not isinstance(scope, str) or not PR_SCOPE.match(scope):
        problems.append(f"bad scope {scope!r} in spec.json: only lowercase letters, digits and dashes")
    if not isinstance(spec.get("breaking", ""), str):
        problems.append("breaking in spec.json is not a text: say what breaks, or leave it empty")
    title = pr_title(spec, sid)
    if len(title) > PR_TITLE_MAX:
        problems.append(f"the PR title is {len(title)} characters, over {PR_TITLE_MAX}: shorten the title "
                        f"in spec.json ({title})")
    return problems


def contract_section(text: str, name: str) -> str:
    """The text under the contract's `## <name>` heading, or "" when it has none. A heading
    inside a fenced code block is an example, not a heading."""
    lines = text.splitlines()
    fenced = fenced_lines(lines)
    out, inside = [], False
    for i, line in enumerate(lines):
        if i not in fenced and line.startswith("## "):
            if inside:
                break
            inside = line[3:].strip().lower() == name.lower()
            continue
        if inside:
            out.append(line)
    return "\n".join(out).strip()


def code_block(cmd: str) -> list[str]:
    fence = "```"
    while fence in cmd:
        fence += "`"
    return [f"{fence}sh", cmd, fence]


def pr_number(url: object) -> str:
    """The number of a PR from its URL, or "" for a local PR."""
    m = re.search(r"/pull/(\d+)/?$", str(url or ""))
    return m.group(1) if m else ""


def cmd_new(s: Stip, a) -> None:
    d = s.draft(a.id)
    if d.exists():
        raise StipError(f"Draft already exists: {d.relative_to(s.root)}")
    (d / "tests").mkdir(parents=True)
    (d / "contract.md").write_text(CONTRACT_TEMPLATE.format(sid=a.id, title=a.title))
    spec = {"id": a.id, "title": a.title, "type": "feat", "scope": "", "breaking": "", "acceptance": s.cfg["acceptance"], "depends_on": [],
            "files": [], "docs": ["README.md"], "risk": "low", "max_attempts": s.cfg["max_attempts"],
            **({} if s.cfg["max_cost_usd"] is None else {"max_cost_usd": s.cfg["max_cost_usd"]}),
            "questions": [], "try": {"command": "", "scenarios": []}}
    (d / "spec.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n")
    print(f"Draft created: {d.relative_to(s.root)} (contract.md, spec.json, tests/)")


def run_draft_tests(s: Stip, sid: str) -> tuple[Result, str]:
    """Run a draft's tests in the checkout, and keep what an approval needs to know of it: see seen_failing."""
    cmd = s.acceptance_cmd(s.spec_json(sid), s.draft(sid) / "tests", s.root)
    seen = {"tests": draft_tests_digest(s, sid, cmd), "head": git(s.root, "rev-parse", "HEAD", check=False),
            "owned": owned_state(s, sid), "at": now()}
    r = run(cmd, s.root, timeout=float(s.cfg["test_timeout_s"]), shell=True)
    path = s.state_dir / sid / DRAFT_TEST
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, {**seen, "code": r.code, "timed_out": r.timed_out, "seconds": round(r.seconds, 1)})
    return r, cmd


DRAFT_TEST = "draft-test.json"  # the last run of a draft's tests, under .stip/state/<id>/


def draft_tests_digest(s: Stip, sid: str, cmd: str) -> str:
    tests = [f for f in s.contract_files(sid) if f[0].startswith("tests/")]
    return hashlib.sha256(f"{cmd}\0{s.digest(tests)}".encode()).hexdigest()


def owned_state(s: Stip, sid: str) -> str:
    """What the checkout holds now of the files a spec owns, or of the whole repository when it lists none: the
    commit's version of them, then what is not committed. '' when git cannot tell, for a path outside the project."""
    spec = s.spec_json(sid)
    files = [str(f) for f in (spec.get("files") if isinstance(spec, dict) else None) or ["."]]
    seen = [run(["git", *args, "--", *files], s.root) for args in (
        ["ls-files", "-s"], ["diff", "--name-only", "-z", "HEAD"], ["ls-files", "--others", "--exclude-standard", "-z"])]
    names = [n for r in seen[1:] for n in r.out.split("\0") if (s.root / n).is_file()]
    seen.append(run(["git", "hash-object", "--stdin-paths"], s.root, stdin_text="".join(f"{n}\n" for n in names)))
    return "" if any(r.code for r in seen) else hashlib.sha256("\0".join(r.out for r in seen).encode()).hexdigest()


def seen_failing(s: Stip, sid: str) -> str:
    """When the draft's tests were last seen failing, if nothing they judge changed since: neither the tests, nor their
    command, nor the files the spec owns. '' when they must run again."""
    try:
        seen = json.loads((s.state_dir / sid / DRAFT_TEST).read_text())
        cmd = s.acceptance_cmd(s.spec_json(sid), s.draft(sid) / "tests", s.root)
        holds = (seen["code"] != 0 and not seen["timed_out"] and seen["tests"] == draft_tests_digest(s, sid, cmd)
                 and seen["owned"] and seen["owned"] == owned_state(s, sid)
                 and run(["git", "cat-file", "-e", f"{seen['head']}^{{commit}}"], s.root).code == 0)
        return str(seen["at"]) if holds else ""
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ""


def cmd_draft_test(s: Stip, a) -> None:
    r, cmd = run_draft_tests(s, a.id)
    print(tail(r.out + r.err))
    print(f"\n[draft-test] {cmd} -> exit {r.code}")
    contract = s.draft(a.id) / "contract.md"
    text = contract.read_text() if contract.exists() else ""
    plan = test_plan(text)
    for c in contract_criteria(text):
        gap = plan_gap(plan.get(c["id"]))
        if gap:
            print(f"{c['id']} has {gap} in How it is tested")
    sys.exit(r.code)


def under_way(s: Stip, st: dict) -> str:
    """Why a spec cannot be approved now: it is built or merged, or it has a build that nobody
    rejected, which the next run would refuse to start over. '' when it can."""
    status, branch = st.get("status"), st.get("branch")
    if status in {"building", "pr", "merged"}:
        return f"{st['id']} is already {status}"
    if branch and not rejected_build(st, branch) and ref_tip(s, f"refs/heads/{branch}"):
        return (f"{st['id']} has a build under way on {branch} (status {status}). To start it over, send it back first: "
                f"stip.py reject {st['id']} \"<why>\"")
    return ""


def cmd_approve(s: Stip, a) -> None:
    """Approve one spec, or several: a refused one does not hold the others back."""
    refused = []
    for sid in a.id:
        try:
            approve_one(s, argparse.Namespace(id=sid, said=a.said, retest=a.retest))
        except (StipError, OSError, ValueError) as e:
            if len(a.id) == 1:
                raise
            refused.append(f"{sid}: {e}")
    if refused:
        raise StipError("\n".join(refused))


def approve_one(s: Stip, a) -> None:
    d = s.draft(a.id)
    if not d.exists():
        raise StipError(f"No draft for {a.id}.")
    spec = s.spec_json(a.id)
    if not isinstance(spec, dict):
        raise StipError(f"The spec.json of {a.id} is not a JSON object.")
    contract = (d / "contract.md").read_text() if (d / "contract.md").is_file() else ""
    problems = []
    if len(contract.strip()) < 80:
        problems.append("contract.md is empty")
    if "<trigger>" in contract or "<observable response>" in contract:
        problems.append("contract.md still holds the template")
    if not any(p.is_file() for p in (d / "tests").rglob("*")):
        problems.append("no acceptance test in tests/")
    if spec.get("questions"):
        problems.append(f"open questions: {spec['questions']}")
    problems += s.settings_problems(a.id, spec)
    problems += pr_title_problems(spec, a.id)
    problems += qa_problems(spec)
    st = s.load(a.id, must=False)
    if under_way(s, st):
        problems.append(under_way(s, st))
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
        seen = "" if a.retest else seen_failing(s, a.id)
        if seen:
            print(f"Its tests were seen failing on {seen}, and nothing they judge changed since: not run again "
                  "(--retest runs them).")
        else:
            r, cmd = run_draft_tests(s, a.id)
            if r.code == 0:
                problems.append(f"the acceptance tests already pass ({cmd}): there is nothing to build")
    if problems:
        raise StipError("Approval refused:\n- " + "\n- ".join(problems))
    with s.locked():
        st = s.load(a.id, must=False)  # the tests took their time: a run may have started the spec since, or let it go
        if under_way(s, st):
            raise StipError(f"Approval refused:\n- {under_way(s, st)}")
        approve(s, a, st, spec, contract, recorded)
    alone = "" if spec.get("files") else " It lists no files, so it will be built alone."
    print(f"Contract {a.id} approved. The next run builds it.{alone}")
    if recorded:
        print(f"Citations recorded, read on {s.base}:\n" + "\n".join(f"- {c}" for c in recorded))


def approve(s: Stip, a, st: dict, spec: dict, contract: str, recorded: dict) -> None:
    """Write the approval: the spec starts over, whatever its last build left."""
    at = now()
    st.update({"id": a.id, "title": spec.get("title", a.id), "status": "approved", "hash": s.digest(s.contract_files(a.id)),
               # with its approval: an older engine that approves again leaves this one as it was
               "contract": f"{at} {s.contract_digest(a.id)}", "approved_at": at,
               "attempts": 0, "cost_usd": 0.0, "tokens": no_tokens(), **settings_of(s.cfg, a.id, spec),
               "settings": written_settings(spec), "criteria": contract_criteria(contract), "inputs": recorded})
    st.pop("changed_inputs", None)
    release_held_fix(s, a.id, st)
    st.pop("ci", None)  # a spec approved again starts over: the CI of its old PR is not its CI
    st.pop("qa", None)  # nor is the QA of its old build
    st.pop("paused", None)  # nor does it continue where its old build paused
    st.pop("checks_pending", None)  # nor are the checks its old build waited for
    st.pop("criteria_check", None)  # nor do the verdicts on its old build count
    s.save(a.id, st, "approved", a.said)


def cmd_answer(s: Stip, a) -> None:
    st = s.load(a.id)
    held = held_back(st)
    if a.as_is and held != "criteria":
        raise StipError(f"{a.id} cannot be checked as it is: " + (
            f"its tests are red. A builder corrects it after: answer {a.id} \"<answer>\"" if held else
            f"it is not held back by its criteria (status {st.get('status')})."))
    about = {"question": st["question"]} if held and st.get("question") else {}  # the checker reads it with the answer
    st.setdefault("answers", []).append({"at": now(), "text": a.text, **about})
    if held:
        settle_held(st, a.as_is)
    if st.get("status") == "parked":
        st["status"] = "resume"
    s.save(a.id, st, "answered")
    print(f"Answer recorded for {a.id} (status: {st['status']}).")


def cmd_reject(s: Stip, a) -> None:
    st = s.load(a.id)
    failed = [c for c in spec_checks(s, a.id, st) if c["state"] == "failed"]
    if held_back(st):
        st["criteria_check"]["held_back"] = ""
    st["status"] = "rejected"
    st["rejection"] = a.reason
    if failed:  # what the tech lead saw goes back with the reason
        st["rejection"] += "\nFailed try scenarios:\n" + "\n".join(
            f"- {c['n']}. {c['scenario']}: {c['note']}" for c in failed)
    st.pop("try_checks", None)  # the next build is other code: its scenarios are untried again
    st.pop("qa", None)  # and its QA has not run
    s.save(a.id, st, "rejected", a.said)
    print(f"{a.id} sent back to the contract: {st['rejection']}")


# ---------- revise ---------------------------------------------------------------

# Before a spec starts, the tech lead comments the lines of its contract and the define agent revises
# the draft from them. All of it lives in the draft, outside the approval hash:
#   .stip/drafts/<id>/review.json   the comments and the last revision
#   .stip/drafts/<id>/before/       the draft as it was before the last revision, for the diff and the undo
#   .stip/drafts/<id>/review.lock   held for each read-change-write of review.json
#   .stip/drafts/<id>/revise.lock   held by `revise` from its start to its end: one revision of a draft at a time
REVISABLE = {None, "approved", "changed", "rejected"}  # any other status: the spec has started, its contract is locked
DRAFT_PARTS = ("contract.md", "spec.json")
SECTION = re.compile(r"^##\s+(.+?)\s*$")

DEFINE_PROMPT = """You are revising the draft of a Stip spec. The tech lead read its contract, commented some of its lines and asked for this revision. Nobody answers a question while you work: decide, and say what you did.

Spec: {sid} ({title})
Draft: {draft}/ (contract.md, spec.json, tests/), in the repository you are in. Its files are copied below as they are now.

What to do:
1. Read each comment against the line it is on. Apply it when it makes the contract clearer, more correct or easier to test. When you do not apply one (it contradicts another comment or a project input, it is a question only the tech lead can answer, it widens the scope without a decision), change nothing for it and say why: the tech lead reads your reason.
2. Change only what the comments ask for. Keep the contract's sections, the EARS form of the acceptance criteria and their numbers, unless a comment asks otherwise.
3. Keep the draft coherent: when a criterion changes, update its entry in "How it is tested" and its acceptance tests in tests/, each test named after its criterion. The tests must still fail today for the right reason: nothing is built yet.
4. The project inputs that spec.json lists in `inputs` are the tech lead's: read them where a comment touches them, and follow them.
5. Edit only files inside {draft}/, and leave review.json, before/ and the .lock files alone. Never touch the code, the docs or the project inputs, never commit, and never approve, comment or revise a spec: those are the tech lead's commands.

The tech lead's comments ({count}):
{comments}

{files}===== end of the draft =====

End your reply with this JSON object, alone on the last lines, with one entry for each comment:
{{"comments": [{{"id": "{first}", "applied": true or false, "outcome": "one line: what you changed, or why you changed nothing"}}]}}
"""


def review_path(s: Stip, sid: str) -> Path:
    return s.draft(sid) / "review.json"


def load_review(s: Stip, sid: str, strict: bool = False) -> dict:
    """The comments on a draft and its last revision. A file that cannot be read shows as no
    comment in `status`; a command that would write over it refuses instead (`strict`)."""
    path, data = review_path(s, sid), {}
    if path.exists():
        try:
            data = json.loads(path.read_text())
            if not isinstance(data, dict) or not isinstance(data.get("comments", []), list):
                raise ValueError("it is not a review file")
        except (OSError, ValueError) as e:
            if strict:
                raise StipError(f"Cannot read {path.relative_to(s.root)}: {e}. Fix it or delete it.") from e
            data = {}
    comments = [c for c in data.get("comments") or [] if isinstance(c, dict) and c.get("id")]
    revision = data.get("revision") if isinstance(data.get("revision"), dict) else None
    return {"seq": whole(data.get("seq")), "revisions": whole(data.get("revisions")),
            "comments": comments, "revision": revision}


class Busy(StipError):
    """Another process holds the lock."""


@contextlib.contextmanager
def draft_lock(s: Stip, sid: str, name: str, wait: bool = True):
    """Hold one of a draft's two locks, across processes. `review` covers a read-change-write of
    review.json and is held for an instant. `revise` is held for a whole revision and never waited
    for: it raises Busy when another process has it. The order is always revise, then review.
    The kernel drops a lock when its process dies, so a killed revision leaves nothing to clean.
    Without fcntl (Windows) nothing is locked."""
    fd = os.open(s.draft(sid) / f"{name}.lock", os.O_RDWR | os.O_CREAT, 0o644)  # not inherited by the agent
    try:
        if fcntl:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
            except BlockingIOError as e:
                raise Busy(f"A revision of {sid} is running: wait until it has ended.") from e
        yield
    finally:
        os.close(fd)  # closing releases the lock


def revisable_draft(s: Stip, sid: str) -> Path:
    """The draft, if its contract may still change: refused once the spec has started."""
    d = s.draft(sid)
    if not (d / "contract.md").is_file():
        raise StipError(f"No draft for {sid}.")
    status = s.load(sid, must=False).get("status")
    if status not in REVISABLE:
        raise StipError(f"{sid} is {status}: its contract is locked once the spec has started. "
                        f"To change it, send the spec back first: stip.py reject {sid} \"<why>\"")
    return d


def run_pid(s: Stip) -> int | None:
    """The pid of the run in progress, if there is one."""
    try:
        pid = int((s.dir / "run.lock").read_text().strip() or 0)
        if pid > 0:
            os.kill(pid, 0)
            return pid
    except (OSError, ValueError):
        pass
    return None


def no_run(s: Stip, sid: str) -> None:
    pid = run_pid(s)
    if pid:  # a run copies approved drafts into worktrees: a draft must not move under it
        raise StipError(f"A run is active (pid {pid}): it reads the drafts. Revise {sid} when it has ended.")


def section_of(lines: list[str], n: int) -> str:
    """The `##` heading above line n (numbered from 1), or the line itself when it is one."""
    fenced = fenced_lines(lines)
    for i in range(n - 1, -1, -1):
        m = None if i in fenced else SECTION.match(lines[i])
        if m:
            return m.group(1)
    return ""


def comment_place(c: dict) -> str:
    return f"{c.get('section') or 'the top'}, line {c.get('line')}"


def cmd_comment(s: Stip, a) -> None:
    d = revisable_draft(s, a.id)
    with draft_lock(s, a.id, "review"):
        comment(s, a, d)


def comment(s: Stip, a, d: Path) -> None:
    review = load_review(s, a.id, strict=True)
    if a.delete:
        if a.line is not None or a.text is not None:
            raise StipError("Give --delete <comment-id> alone, or --line <n> \"<text>\".")
        try:  # the agent of a running revision already holds the open comments
            with draft_lock(s, a.id, "revise", wait=False):
                pass
        except Busy as e:
            raise StipError(f"A revision of {a.id} is running and may hold {a.delete}: "
                            "delete it when the revision has ended.") from e
        c = next((c for c in review["comments"] if c["id"] == a.delete), None)
        if c is None:
            raise StipError(f"{a.id} has no comment {a.delete}.")
        if c.get("state") != "open":
            raise StipError(f"{a.delete} went into a revision ({c.get('state')}): only an open comment is deleted. "
                            f"To open it again: stip.py revise {a.id} --undo")
        review["comments"].remove(c)
        write_json(review_path(s, a.id), review)
        print(f"Comment {a.delete} deleted from {a.id}.")
        return
    text = (a.text or "").strip()
    if a.line is None or not text:
        raise StipError(f"Usage: stip.py comment {a.id} --line <n> \"<text>\"  (or --delete <comment-id>)")
    lines = (d / "contract.md").read_text().splitlines()
    try:
        n = int(a.line)
    except ValueError:
        n = 0
    if not 1 <= n <= len(lines):
        raise StipError(f"{a.line} is not a line of {a.id}'s contract.md (it has {len(lines)} lines).")
    seq = max([review["seq"]] + [int(c["id"][1:]) for c in review["comments"] if str(c["id"])[1:].isdigit()]) + 1
    c = {"id": f"c{seq}", "line": n, "section": section_of(lines, n), "quote": lines[n - 1], "text": text,
         "state": "open", "outcome": "", "at": now()}
    review["seq"] = seq
    review["comments"].append(c)
    write_json(review_path(s, a.id), review)
    print(f"{c['id']} on {a.id}, {comment_place(c)}: {c['quote'].strip()}")


def draft_tree(d: Path) -> dict[str, bytes]:
    """The files of a draft that make the contract (the ones the approval hash covers), by name."""
    out = {name: (d / name).read_bytes() for name in DRAFT_PARTS if (d / name).is_file()}
    tests = d / "tests"
    for p in sorted(tests.rglob("*")) if tests.is_dir() else []:
        if p.is_file() and "__pycache__" not in p.parts:
            out[f"tests/{p.relative_to(tests).as_posix()}"] = p.read_bytes()
    return out


def copy_draft(d: Path, dest: Path) -> None:
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    for name, data in draft_tree(d).items():
        (dest / name).parent.mkdir(parents=True, exist_ok=True)
        (dest / name).write_bytes(data)


def restore_draft(d: Path, src: Path) -> None:
    """Make the draft's contract, spec.json and tests exactly what the copy holds."""
    kept = draft_tree(src)
    for name in DRAFT_PARTS:
        (d / name).unlink(missing_ok=True)
    shutil.rmtree(d / "tests", ignore_errors=True)
    (d / "tests").mkdir(parents=True, exist_ok=True)
    for name, data in kept.items():
        (d / name).parent.mkdir(parents=True, exist_ok=True)
        (d / name).write_bytes(data)


def dirty_files(s: Stip, sid: str) -> dict[str, str]:
    """What git sees as changed or untracked in the main checkout, outside the draft and the
    engine's own state: path -> a hash of its content."""
    r = run(["git", "status", "--porcelain", "--no-renames", "-z", "--untracked-files=all"], s.root)
    if r.code != 0:
        raise StipError(f"git status failed:\n{r.err.strip()}")
    skipped = (f".stip/drafts/{sid}/", ".stip/state/", ".stip/run.lock", ".stip/__pycache__/")
    out = {}
    for entry in r.out.split("\0"):
        rel = entry[3:]
        if not rel or rel.startswith(skipped):
            continue
        path = s.root / rel
        out[rel] = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "<no file>"
    return out


def keep_copy(path: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if path.is_dir() and not path.is_symlink():
        shutil.copytree(path, dest, symlinks=True, dirs_exist_ok=True)
    else:
        shutil.copy2(path, dest, follow_symlinks=False)


def undo_outside(s: Stip, sid: str, before: dict[str, str], head: str, keep: Path) -> list[str]:
    """After the define agent: put back every file outside the draft that was clean before it
    ran, and name what was found. A file that already held the human's changes is never touched.
    The engine cannot tell the agent's change from one the human made while the agent worked, so
    it first copies what it is about to remove into `keep`: nothing is lost."""
    notes = []
    now_head = git(s.root, "rev-parse", "-q", "--verify", "HEAD", check=False)
    if now_head != head:
        notes.append(f"the agent committed on this checkout ({head[:8]}..{now_head[:8]}): the engine does not "
                     "rewrite your history, look at it with git log")
    after = dirty_files(s, sid)
    for rel in sorted(set(before) | set(after)):
        if rel in before:
            if after.get(rel) != before[rel]:
                notes.append(f"{rel} held your own changes before the revision and the agent changed it: "
                             "left as it is, check it")
            continue
        path = s.root / rel
        kept = ""
        if path.exists() or path.is_symlink():
            try:
                keep_copy(path, keep / rel)
            except OSError as e:  # no copy: removing it could lose somebody's work
                notes.append(f"{rel} is outside the draft, and no copy of it could be kept ({e}): left as it is, check it")
                continue
            kept = f" (what was there is kept in {(keep / rel).relative_to(s.root)})"
        if head and run(["git", "cat-file", "-e", f"{head}:{rel}"], s.root).code == 0:
            git(s.root, "checkout", "-q", head, "--", rel)
        else:
            git(s.root, "rm", "-q", "-r", "--cached", "--ignore-unmatch", "--", rel)
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path, ignore_errors=True)
            else:
                path.unlink(missing_ok=True)
            for parent in path.parents:  # the directories the agent made for it
                if parent == s.root or s.root not in parent.parents or not parent.is_dir() or any(parent.iterdir()):
                    break
                parent.rmdir()
        notes.append(f"{rel} is outside the draft: restored{kept}")
    return notes


def define_prompt(s: Stip, sid: str, opened: list[dict]) -> str:
    d = s.draft(sid)
    rel = d.relative_to(s.root).as_posix()
    files = ""
    for name, data in draft_tree(d).items():
        body = data.decode(errors="replace") if len(data) <= TEST_FILE_MAX else "(too large to copy here: read the file)"
        files += f"===== {rel}/{name} =====\n{body.rstrip()}\n\n"
    comments = "\n".join(f"- {c['id']} ({comment_place(c)}), on the line: {c.get('quote', '')}\n"
                         f"  The tech lead says: {c.get('text', '')}" for c in opened)
    try:
        title = s.spec_json(sid).get("title", sid)
    except StipError:
        title = sid
    return DEFINE_PROMPT.format(sid=sid, title=title, draft=rel, count=len(opened), comments=comments,
                                files=files, first=opened[0]["id"])


def cmd_revise(s: Stip, a) -> None:
    sid = a.id
    d = revisable_draft(s, sid)
    with draft_lock(s, sid, "revise", wait=False):  # a second revise, or an undo, is refused while one runs
        if a.undo:
            with draft_lock(s, sid, "review"):
                undo_revision(s, sid, d, load_review(s, sid, strict=True))
        else:
            revise(s, sid, d)


def revise(s: Stip, sid: str, d: Path) -> None:
    with draft_lock(s, sid, "review"):
        review = load_review(s, sid, strict=True)
    opened = [c for c in review["comments"] if c.get("state") == "open"]
    if not opened:
        raise StipError(f"{sid} has no open comment: there is nothing to revise. "
                        f"Add one with: stip.py comment {sid} --line <n> \"<text>\"")
    no_run(s, sid)
    role = "define" if s.cfg["agents"].get("define") else "builder"
    approved = s.load(sid, must=False)
    head = git(s.root, "rev-parse", "-q", "--verify", "HEAD", check=False)
    before = dirty_files(s, sid)
    pending = d / "before.new"
    copy_draft(d, pending)
    try:
        res = s.agent(role, define_prompt(s, sid, opened), s.root, sid, "revise")
        notes = undo_outside(s, sid, before, head, s.state_dir / sid / "steps" / res["step"] / "outside")
    except BaseException:  # also an interrupt: the draft goes back before the engine leaves
        restore_draft(d, pending)
        shutil.rmtree(pending, ignore_errors=True)
        raise
    answer = last_json(res["text"], "comments")
    why = ""
    if res["timed_out"]:
        why = f"timed out after {round(res['seconds'])} s (step_timeout_s)"
    elif res["code"] != 0:
        why = f"exited {res['code']}" + (f": {tail(res['err'].strip(), 600)}" if res["err"].strip() else "")
    elif not answer or not isinstance(answer["comments"], list):
        why = "gave no answer the engine can read (its reply must end with {\"comments\": [...]})"
    elif not (d / "contract.md").is_file():
        why = "left the draft without its contract.md"
    else:
        try:
            s.spec_json(sid)
        except StipError as e:
            why = f"left a spec.json nobody can read ({e})"
    if why:
        restore_draft(d, pending)
        shutil.rmtree(pending, ignore_errors=True)
        raise StipError("\n".join(
            [f"Revision of {sid} failed: the define agent (agents.{role}) {why}",
             "The draft and its comments are as they were; no revision is recorded."]
            + ([f"It cost ${res['cost']:.2f}."] if res["cost"] else [])
            + [f"- {n}" for n in notes]
            + [f"Its record: {(s.state_dir / sid / 'steps' / res['step']).relative_to(s.root)}"]))
    said = {str(x.get("id")): x for x in answer["comments"] if isinstance(x, dict)}
    sent = {c["id"] for c in opened}
    with draft_lock(s, sid, "review"):
        try:  # read again: a comment added while the agent worked stays, open, for the next revision
            review = load_review(s, sid, strict=True)
        except StipError:
            restore_draft(d, pending)
            shutil.rmtree(pending, ignore_errors=True)
            raise
        opened = [c for c in review["comments"] if c["id"] in sent and c.get("state") == "open"]
        n = review["revisions"] + 1
        for c in opened:
            mine = said.get(c["id"], {})
            c.update(state="applied" if mine.get("applied") is True else "not_applied",
                     outcome=str(mine.get("outcome") or "").strip(), revision=n)
        shutil.rmtree(d / "before", ignore_errors=True)
        pending.rename(d / "before")
        review.update(revisions=n, revision={
            "n": n, "at": now(), "cost_usd": res["cost"], "seconds": round(res["seconds"], 1), "tokens": res["tokens"],
            "comments": [c["id"] for c in opened], "agent": role, "step": res["step"]})
        write_json(review_path(s, sid), review)
    view = revision_view(d, review["revision"])
    others = [f for f in view["files"] if f != "contract.md"]
    tokens = " · ".join(f"{format_tokens(res['tokens'][k])} {k}" for k in TOKEN_KEYS)
    print(f"{sid} revised (revision {n}): {view['changes']} change(s) in the contract"
          + (f", also {', '.join(others)}" if others else "")
          + f" · ${res['cost']:.2f} · {duration_text(res['seconds'])} · tokens {tokens}")
    for c in opened:
        mark = "✓" if c["state"] == "applied" else "✗"
        print(f"{mark} {c['id']} {comment_place(c)}: {c['text']}\n  → {c['outcome'] or 'the LLM gave no answer for it'}")
    for note in notes:
        print(f"- {note}")
    if not view["files"]:
        print("The LLM changed nothing: see its reasons above.")
    elif approved.get("status") == "approved" and s.draft_changed(approved):
        print(f"The previous approval no longer holds: read the diff, then approve {sid} again.")
    print(f"Read it: stip.py status --json (revision.diff). Undo it: stip.py revise {sid} --undo")


def undo_revision(s: Stip, sid: str, d: Path, review: dict) -> None:
    rev = review["revision"]
    if not rev:
        raise StipError(f"{sid} has no revision to undo.")
    if not (d / "before" / "contract.md").is_file():
        raise StipError(f"{sid}: the copy from before revision {rev.get('n')} is missing "
                        f"({(d / 'before').relative_to(s.root)}): nothing to put back.")
    no_run(s, sid)
    restore_draft(d, d / "before")
    shutil.rmtree(d / "before", ignore_errors=True)
    again = [c for c in review["comments"] if c.get("revision") == rev.get("n")]
    for c in again:
        c.update(state="open", outcome="")
        c.pop("revision", None)
    review.update(revision=None, revisions=max(0, whole(rev.get("n")) - 1))
    write_json(review_path(s, sid), review)
    print(f"Revision {rev.get('n')} of {sid} undone: the contract, spec.json and the tests are as they were before it; "
          f"{len(again)} comment(s) open again.")


def duration_text(seconds: float) -> str:
    return f"{round(seconds)} s" if seconds < 90 else f"{round(seconds / 60)} min"


def contract_diff(before: str, after: str) -> tuple[list[dict], int]:
    """Every line of the contract before and after, in order, and the number of changed blocks."""
    a, b = before.splitlines(), after.splitlines()
    diff, changes = [], 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            diff += [{"op": " ", "text": x} for x in a[i1:i2]]
            continue
        changes += 1
        diff += [{"op": "-", "text": x} for x in a[i1:i2]] + [{"op": "+", "text": x} for x in b[j1:j2]]
    return diff, changes


def revision_view(d: Path, rev: dict) -> dict:
    """The last revision as `status --json` shows it: what it cost, and the draft now against
    the copy from before it."""
    old, new = draft_tree(d / "before"), draft_tree(d)
    diff, changes = contract_diff(old.get("contract.md", b"").decode(errors="replace"),
                                  new.get("contract.md", b"").decode(errors="replace"))
    tokens = rev.get("tokens") if isinstance(rev.get("tokens"), dict) else {}
    return {"n": whole(rev.get("n")), "at": rev.get("at", ""), "cost_usd": float(rev.get("cost_usd") or 0),
            "seconds": float(rev.get("seconds") or 0), "tokens": {k: whole(tokens.get(k)) for k in TOKEN_KEYS},
            "comments": list(rev.get("comments") or []), "agent": rev.get("agent", ""),
            "files": sorted(name for name in set(old) | set(new) if old.get(name) != new.get(name)),
            "changes": changes, "diff": diff}


def review_view(s: Stip, sid: str, status: str | None) -> dict:
    """`comments` and `revision` for `status --json`: empty once the spec has started."""
    d = s.draft(sid)
    if status not in REVISABLE or not d.is_dir():
        return {"comments": [], "revision": None}
    try:
        review = load_review(s, sid)
        comments = [{"id": str(c["id"]), "line": whole(c.get("line")), "section": str(c.get("section") or ""),
                     "quote": str(c.get("quote") or ""), "text": str(c.get("text") or ""),
                     "state": str(c.get("state") or "open"), "outcome": str(c.get("outcome") or ""),
                     "at": str(c.get("at") or ""), **({"revision": c["revision"]} if "revision" in c else {})}
                    for c in review["comments"]]
        return {"comments": comments, "revision": revision_view(d, review["revision"]) if review["revision"] else None}
    except (OSError, ValueError, TypeError):  # the status must keep showing what it can
        return {"comments": [], "revision": None}


# ---------- the daily budget ------------------------------------------------------
# `daily_budget_usd` caps what the agents spend in one local day, across all specs. Today's
# spend is read from the records each time, never kept as a running total: the `cost_usd` of
# every step that started today (.stip/state/<id>/steps/*/meta.json) and of every QA run that
# started today (.stip/state/qa-costs.ndjson). A run compares it with the budget before each
# agent step and each QA recipe. At or over the budget, the spec pauses before that step, and
# a later run with budget left continues it from there.

QA_COSTS = "qa-costs.ndjson"
# Where the build of a spec can pause, and how the status names what comes next.
PAUSE_STAGES = {"build": "next attempt", "review": "review", "fix": "review fix", "qa": "QA", "check": "check of the criteria"}


def usd(amount: float) -> str:
    """Dollars as the budget lines print them: no trailing zero, never an exponent (0.5, 0.015, 12)."""
    return f"{amount:.6f}".rstrip("0").rstrip(".")


def daily_budget(s: Stip) -> float | None:
    """`daily_budget_usd`, or None without the key. Anything but a number of dollars is refused:
    a budget nobody can read would cap nothing."""
    value = s.cfg.get("daily_budget_usd")
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value < float("inf"):
        raise StipError(f"daily_budget_usd in .stip/config.json must be a number of dollars, 0 or more, not {value!r}")
    return float(value)


def spent_today(s: Stip) -> float:
    """What the agents cost today (local date), across all specs: every step and every QA run
    that started today, those of a rejected build set aside included. A step still running has
    no record yet, so it is not counted."""
    today = time.strftime("%Y-%m-%d")
    total = 0.0
    for meta in [*s.state_dir.glob("*/steps/*/meta.json"), *s.state_dir.glob("*/previous/*/steps/*/meta.json")]:
        try:
            m = json.loads(meta.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(m, dict) and str(m.get("started", "")).startswith(today):
            total += dollars(m.get("cost_usd"))
    try:
        lines = (s.state_dir / QA_COSTS).read_text(errors="replace").splitlines()
    except OSError:
        lines = []
    for line in lines:
        rec = event_of(line) if line.strip() else None
        if rec and str(rec.get("at", "")).startswith(today):
            total += dollars(rec.get("cost_usd"))
    return round(total, 4)


def note_qa_cost(s: Stip, started: str, recipe: str, report: str | None, cost: float) -> None:
    """Keep what one QA run cost, for the day's spend. A line that cannot be written is
    reported and the run's verdict stands: QA never breaks a build."""
    path = s.state_dir / QA_COSTS
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        append_line(path, lambda fd, size: {"at": started, "recipe": recipe, "cost_usd": cost, "report": report})
    except OSError as e:
        print(f"stip: QA cost (${usd(cost)}) not recorded in {path}: {e}", file=sys.stderr)


def budget_spent(s: Stip) -> tuple[float, float] | None:
    """(spent, budget) when today's spend is at or over the daily budget; None while budget is
    left, and without the key."""
    budget = daily_budget(s)
    if budget is None:
        return None
    spent = spent_today(s)
    return (spent, budget) if spent >= budget else None


def resume_in_use(s: Stip, st: dict) -> str:
    """Why a spec that was paused, answered or interrupted stays where it is: someone works in its
    worktree. '' when nobody does. Another branch checked out there always holds it: the engine would
    build and test that branch. Uncommitted work (see worktree_in_use) holds it once its build is over;
    before a build attempt it does not, since the attempt starts from it and commits it."""
    stage, wt = (st.get("paused") or {}).get("stage"), st.get("worktree")
    if st.get("status") != "resume" or not (wt and Path(wt).is_dir()):
        return ""
    built = stage in PAUSE_STAGES and stage != "build"
    try:
        busy = worktree_in_use(s, st["id"], st) if built else other_branch(st)
    except (StipError, OSError):  # not a worktree any more: the spec's worker says so, not the schedule
        return ""
    return (f"{f'paused before its {PAUSE_STAGES[stage]}, and ' if built else ''}someone works in its worktree: {busy} ({wt}). "
            f"Commit or undo it on {st['branch']}, and the next run goes on") if busy else ""


def paused_event(budget: float) -> str:
    return f"paused: the daily budget (${usd(budget)}) is spent"


def pause(s: Stip, sid: str, st: dict, stage: str, **keep) -> bool:
    """Called before an agent step or a QA recipe of a build. True when the daily budget is spent, or
    when someone checked out another branch in the worktree: the spec stops here with its worktree,
    its branch and its attempts, and waits as `resume`. `stage` and `keep` say where a later run continues it."""
    hit, elsewhere = budget_spent(s), other_branch(st)
    if not hit and not elsewhere:
        return False
    s.budget_hit = hit or s.budget_hit
    st["status"] = "resume"
    st["paused"] = {"at": now(), "stage": stage, **({} if hit else {"in_use": True}), **keep}
    event = paused_event(hit[1]) if hit else f"paused: someone works in its worktree: {elsewhere}"
    s.save(sid, st, event)
    say(f"{sid}: paused before its {PAUSE_STAGES[stage]}{event.removeprefix('paused')}")
    return True


# ---------- an agent that could not start ------------------------------------------
# An agent whose login expired ends at once, without reading a file (see could_not_start). Nothing is
# wrong with the spec and no builder can repair it: the spec pauses at that step, as for the daily
# budget, and no attempt is spent. A run starts that step once per spec; the next run starts it again.
# `paused.blocked`, or `ci.blocked` for an open PR, says which agent, and what it answered.
# The plan's limit is the one cause that passes by itself. It stops an agent before it starts or in the middle of
# its work, and what it had done stays. The run then waits, and starts these agents again: see cmd_run.

# The message comes from the agent: in the sandbox it names the command that signs in on this machine.
SANDBOX_SIGN_IN = " (it runs in the sandbox: to sign in there, `sbx run claude`, then /login)"


def blocked_text(role: str, why: str) -> str:
    return f"the {role} could not start: {why}"


def blocked_by(s: Stip, role: str, why: str) -> dict:
    """What the state keeps of an agent that could not start. Only a builder runs in the sandbox, and signing in
    there helps with anything but the plan's limit."""
    sandbox = role == "builder" and not plan_limit(why) and s.builder_sandbox()
    return {"role": role, "text": why, **({"sandbox": True} if sandbox else {})}


def what_blocked(st: dict) -> dict:
    """The agent a spec waits for and its message, as blocked_by kept them, or {}."""
    kept = st.get({"resume": "paused", "pr": "ci"}.get(st.get("status"), "")) or {}
    return kept.get("blocked") or {}


def limited_specs(s: Stip) -> dict[str, dict]:
    """The specs of this run that the plan's limit stopped, with what_blocked."""
    found = {st["id"]: what_blocked(st) for st in s.all_states() if st["id"] in s.blocked}
    return {sid: b for sid, b in found.items() if plan_limit(b.get("text", ""))}


def blocked_agent(st: dict) -> str:
    """What stopped a spec that waits for an agent that could not start, and where to sign in when its
    message does not say it; or ''."""
    blocked = what_blocked(st)
    return blocked_text(blocked["role"], blocked["text"]) + (SANDBOX_SIGN_IN if blocked.get("sandbox") else "") if blocked else ""


def pause_blocked(s: Stip, sid: str, st: dict, stage: str, role: str, why: str, **keep) -> None:
    """Called after an agent step of a build whose agent could not start. The spec waits as `resume`;
    `stage` and `keep` say where the next run continues it, as in `pause`."""
    s.blocked.add(sid)
    st["status"] = "resume"
    st["paused"] = {"at": now(), "stage": stage, "blocked": blocked_by(s, role, why), **keep}
    s.save(sid, st, f"paused: {blocked_text(role, why)}")
    say(f"{sid}: paused before its {PAUSE_STAGES[stage]}: {blocked_agent(st)}")


def budget_view(s: Stip) -> dict | None:
    """`budget` in `status --json`; None without the key, and for a value `run` refuses."""
    try:
        budget = daily_budget(s)
    except StipError:
        return None
    return None if budget is None else {"daily_usd": budget, "spent_today_usd": spent_today(s)}


# ---------- schedule -----------------------------------------------------------

def ci_state(st: dict) -> str:
    """`pending`, `pass`, `fail`, or `none` when there is no CI to follow."""
    return str((st.get("ci") or {}).get("state") or "none")


def budget_left(st: dict) -> bool:
    """Whether a run can still move the spec: it has attempts and cost left, or a CI fix it
    already paid for waits for its review (see `ci_fix`)."""
    return bool((st.get("ci") or {}).get("paused_fix")) or (
        st.get("attempts", 0) < st.get("max_attempts", 0) and not cost_spent(st))


def cost_spent(st: dict) -> bool:
    """Whether the spec reached its ceiling in dollars: never, unless one was set (see NO_CEILING)."""
    return st.get("cost_usd", 0) >= st.get("max_cost_usd", 0)


def goes_on(st: dict) -> bool:
    """Whether other specs may be built on this pull request: it is proven, or the tech lead opened it anyway."""
    return bool(st.get("proven") or (st.get("criteria_check") or {}).get("opened_anyway"))


def check_due(st: dict) -> bool:
    """Whether the criteria still have to be checked on the commit of a CI fix: see check_after_fix."""
    return (st.get("criteria_check") or {}).get("after_fix") == "due"


def dep_ready(st: dict) -> bool:
    """A dependency is ready when it is merged, or its PR is proven (or opened anyway), its CI, if it has one, is green,
    and no check of its criteria is due."""
    return st.get("status") == "merged" or (
        st.get("status") == "pr" and goes_on(st) and ci_state(st) in {"pass", "none"} and not check_due(st))


def dep_stuck(st: dict) -> bool:
    """A dependency no run will move: it waits for the tech lead."""
    if st.get("status") in BAD_DEP:
        return True
    if st.get("status") != "pr":
        return False
    return not goes_on(st) or (ci_state(st) == "fail" and not (st.get("proven") and budget_left(st)))


def dep_note(sid: str, st: dict) -> str:
    status = st.get("status", "not approved")
    if status == "pr" and goes_on(st):
        if check_due(st) and ci_state(st) in {"pass", "none"}:
            return f"the check of the criteria of {sid}, after its CI fix"
        spent = (", budget spent" if st.get("proven") else ", not proven") if dep_stuck(st) else ""
        return f"the CI of {sid} ({ci_state(st)}{spent})"
    return f"{sid} ({status}{', not proven' if status == 'pr' else ''})"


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


def holds_all(states: dict, specs: list[str]) -> str | None:
    """The one of these specs whose branch already holds the others, '' when the list is empty, None when none does."""
    return next((x for x in specs if set(specs) <= {x, *chain_below(states, x)}), None) if specs else ""


def shared_note(owner: str, st: dict, running: bool) -> str:
    """Why a spec waits for the one that owns files it shares, when it is going to start on its branch."""
    where = st.get("status", "")
    if where == "pr":
        where = ("PR not proven" if not goes_on(st) else "still running" if running
                 else "its criteria are checked again" if check_due(st) and ci_state(st) in {"pass", "none"} else f"CI {ci_state(st)}")
        if dep_stuck(st):
            return f"shares files with {owner} ({where}): starts once you have merged or rejected that"
    return f"shares files with {owner} ({where}): starts on top of its pull request, once that is proven"


def merges_as(s: Stip) -> str:
    """How GitHub merges the pull requests of this project. A squash or a rebase gives the base other commits than the
    branch: a spec stacked on that branch would conflict at its own merge, on the files the two share."""
    if s.method is None:
        chosen = s.cfg.get("merge_method")
        if chosen not in MERGE_METHODS:
            chosen = beat_of(s).get("merges_as")
            if s.asks_github and shutil.which("gh") and has_origin(s):
                for pause in GH_TRIES:  # one failure says nothing of how it merges, and the answer serves the whole run
                    time.sleep(pause)
                    chosen = allowed_method(s)
                    if chosen:
                        break
        s.method = chosen or "merge"
    return s.method


def sent_back_base(states: dict, st: dict) -> str:
    """Why a started spec stays where it is: a branch below it is a rejected build, which is built again
    from the start, so every attempt on top of it would be thrown away. '' when nothing below was rejected."""
    base, seen = st.get("base") or "", set()
    while base.startswith("bot/") and base not in seen:
        seen.add(base)
        below = states.get(base[len("bot/"):], {})
        if rejected_build(below, base):
            return f"built on the rejected build of {below['id']}: reject {st['id']} too, then approve it again"
        base = below.get("base") or ""
    return ""


def beat_of(s: Stip) -> dict:
    """The heartbeat of the active run or of the last one, or {}."""
    try:
        beat = json.loads((s.state_dir / "run.beat").read_text())
    except (OSError, ValueError):
        return {}
    return beat if isinstance(beat, dict) else {}


def active_beat(s: Stip) -> dict:
    """The heartbeat of the active run, or {} without a run."""
    beat = beat_of(s)
    return beat if beat and not beat.get("ended", True) and beat.get("pid") == run_pid(s) else {}


def held_specs(s: Stip) -> set[str]:
    """The specs the active run's workers are on, as its heartbeat lists them. Empty without a run."""
    try:
        return set(active_beat(s).get("running") or [])
    except TypeError:
        return set()


def schedule(s: Stip, running: set[str] | None = None, refused: set[str] = frozenset(),
             only: list[str] | None = None) -> tuple[list[str], dict[str, str]]:
    """Specs that can start now, in order, and why the others wait. Resumed
    specs come first, then approved ones by approval time. A spec starts when
    its dependencies are proven and their CI is green, when the daily budget is not spent, and when a slot is
    free. It starts on the one branch that holds all it needs: its unmerged dependencies, and the unmerged specs
    that own files it touches (`s.stack_on` names that one for start_held). When no single branch holds them all,
    when that branch stands on a rejected build, or when a merge would not keep its commits, it waits for a merge.
    A resumed spec does not go on while a build below it is rejected, nor while someone works in its worktree, nor
    beside another one that has its files. A rejected build claims no file, whatever the status of its spec since:
    the spec claims its files again when its new build starts. The specs this run could not start (refused) are left
    out, so they hold neither a file nor a slot, and so are those that `run --only` does not name. `running` is what
    the run's workers are on; a command outside the run reads it from the heartbeat."""
    running = held_specs(s) if running is None else running
    try:
        spent = budget_spent(s)
    except StipError:  # `run` refuses a budget it cannot read; the views go on
        spent = None
    states = {st["id"]: s.with_settings(st) for st in s.all_states()}
    s.stack_on = {}
    busy = {sid for sid, st in states.items() if st["status"] == "building"} | set(running)
    slots = s.max_parallel - len(busy)
    claimed = [(sid, st.get("files", [])) for sid, st in states.items()
               if st.get("branch") and st["status"] not in {"merged", "rejected"}
               and (sid in running or not rejected_build(st, st["branch"]))]
    resumed = [st for st in states.values() if st["status"] == "resume" and st["id"] not in running]
    approved = sorted((st for st in states.values() if st["status"] == "approved"),
                      key=lambda x: x.get("approved_at", ""))
    ready: list[str] = []
    waiting: dict[str, str] = {}
    for st in resumed + approved:
        sid, deps = st["id"], st.get("depends_on", [])
        if only and sid not in only:
            waiting[sid] = "left out by --only"
            continue
        if sid in refused:
            waiting[sid] = "could not start: see the run's output"
            continue
        if sid in running:  # rejected and approved under its own worker, which is still in the worktree
            waiting[sid] = "its rejected build is still running: it is built again once that step has ended"
            continue
        if st["status"] == "approved":
            stale = s.stale_inputs(st)
            if stale:
                waiting[sid] = changed_note(stale, s.base)
                continue
            # a worker still on an open PR has not read its CI yet, or has a fix to drop from the branch
            pending = [d for d in deps if not dep_ready(states.get(d, {}))
                       or (d in running and states[d]["status"] == "pr")]
            if pending:
                stuck = [d for d in pending if dep_stuck(states.get(d, {}))]
                label = "blocked by " if stuck else "waits for "
                waiting[sid] = label + ", ".join(dep_note(d, states.get(d, {})) for d in (stuck or pending))
                continue
            unmerged = [d for d in deps if states[d]["status"] != "merged"]
            below = chain_below(states, sid)  # a stacked branch already holds their work
            clash = list(dict.fromkeys(owner for owner, files in claimed if owner != sid and owner not in below
                                       and overlaps(st.get("files", []), files)))
            top = holds_all(states, [*unmerged, *clash])
            gone = sent_back_base(states, states[top]) if top else ""
            if gone:
                waiting[sid] = f"{'shares files with' if top in clash else 'waits for'} {top}, {gone}"
                continue
            if top is None and clash:
                several = "that is" if len(clash) == 1 else "one of them is" if len(clash) == 2 else "all but one of them are"
                waiting[sid] = f"shares files with {', '.join(clash)}: starts once {several} merged"
                continue
            if top is None:
                waiting[sid] = (f"needs {', '.join(unmerged)}, and no single branch holds them all: "
                                f"starts once {'one of them is' if len(unmerged) == 2 else 'all but one of them are'} merged")
                continue
            if top in clash and merges_as(s) != "merge":
                waiting[sid] = f"shares files with {top} ({states[top]['status']}): starts once that is merged"
                continue
            at_work = top in running and states[top]["status"] == "pr"  # as for a dependency, above
            if top in clash and (at_work or not dep_ready(states[top])):
                waiting[sid] = shared_note(top, states[top], at_work)
                continue
            above = [r for r in sorted(running) if states.get(r, {}).get("base") == st.get("branch")]
            if above and rejected_build(st, st.get("branch", "")):  # its worker still needs the branch
                waiting[sid] = f"{', '.join(above)} is still running on its rejected build: starts once it has ended"
                continue
        else:
            # its files may have been corrected since it started: it does not go on beside a spec that has them now
            beside = [x for x, files in claimed if x != sid and (x in busy or x in ready) and overlaps(st.get("files", []), files)
                      and x not in chain_below(states, sid) and sid not in chain_below(states, x)]
            stays = sent_back_base(states, st) or resume_in_use(s, st) or (
                f"shares files with {', '.join(beside)}: goes on once that is built" if beside else "")
            if stays:
                waiting[sid] = stays
                continue
        if spent:  # nothing starts: an approved spec stays approved, a paused one stays as it is
            waiting[sid] = f"the daily budget (${usd(spent[1])}) is spent"
            continue
        if len(ready) >= slots:
            waiting[sid] = "no free slot"
            continue
        ready.append(sid)
        claimed.append((sid, st.get("files", [])))
        if st["status"] == "approved" and top in clash:
            s.stack_on[sid] = top
            states[sid] = {**st, "depends_on": [*deps, top]}  # for the specs after it
    return ready, waiting


# ---------- build ----------------------------------------------------------------

# How a builder hands its work over: with commits in the spec's worktree, or as the patch burner takes from a copy.
# burner forbids a commit there: asked for one, a builder reports the contradiction, or parks on it.
ON_HOST = {"place": "Work only in this worktree, on branch {branch}. Do not push or merge.",
           "commits": ", in small commits with conventional messages", "end": ", then commit everything",
           "fix": "Commit your fix with a conventional message; the engine tests it, has it reviewed, and pushes it to the PR itself."}
IN_SANDBOX = {"place": "You work in a sandbox, on a copy of this worktree: work only there. Do not commit, push or merge: leave your "
                       "changes uncommitted, Stip takes them as a patch and commits them on branch {branch}. This is settled: do "
                       "not list it as a decision, and never park on it.", "commits": "", "end": "",
              "fix": "The engine commits your fix, tests it, has it reviewed, and pushes it to the PR itself."}

BUILDER_PROMPT = """You are a builder on an unattended Stip run. Nobody can answer a question before the morning, so never wait for one.

Spec: {sid} ({title})
Worktree: {wt}
{place}

The contract is .stip/specs/{sid}/contract.md and the acceptance tests are in tests/acceptance/{sid}/. Both are locked: the engine checks their hash and restores them if they change.
Acceptance command: {acceptance}
Repository checks: {check}
Files this spec owns: {files}
Docs to update: {docs}
Project inputs, locked (only the tech lead changes them; the engine undoes any change): {locked}

{cited}{situation}

What to do:
1. Read the contract and the acceptance tests.
2. Build test-first{commits}. Fix the code, never the acceptance tests.
3. Run the acceptance command and the repository checks yourself until both pass.
4. Update the docs listed above so a user can use the feature{end}.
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
{docs}
End your reply with this JSON object, alone on the last lines:
{{"verdict": "ok" or "changes", "findings": [{{"where": "file:line", "problem": "what is wrong and why", "severity": "high, medium, low or nit"}}]}}
"""

DOCS_NOT_CHANGED = """The spec lists these docs, and the build did not change them: {docs}. Report a finding only where one of them now misleads its reader, or lacks what the contract asks for.
"""


# ---------- a rejected build is set aside ------------------------------------------
# A spec that was built, rejected and approved again is built again from the base branch. Its old
# build is kept first: the branch bot/<id> becomes the local branch rejected/<id>-<n>, with the
# uncommitted work of its worktree and the commits of the remote branch; then its pull request is
# closed and the remote branch deleted. Every check comes before the first change, and each step
# can be done again: a run that stops in the middle loses nothing, and the next run finishes.

# What a build leaves in a spec's state: the next build starts without it.
BUILD_KEYS = ("branch", "worktree", "base", "base_commit", "spec_commit", "started_at", "finished_at",
              "evidence", "decisions", "review", "pr", "pr_error", "pr_title", "proven", "unproven_reason",
              "diff_lines", "question", "answers", "error", "notes_error", "last_try", "try_checks", "ci", "qa",
              "rejection", "set_aside", "settings_commit", "criteria_check")
BUILD_FILES = ("steps", "PR.md", "notes.md")  # the build's records under .stip/state/<id>/


def rejected_build(st: dict, branch: str) -> bool:
    """True when the state explains the branch: the spec was built on it, then rejected, even without
    a reason. The status counts: older engines kept the `rejection` of a build long replaced."""
    return (st.get("status") in {"rejected", "approved", "changed"} and st.get("rejection") is not None
            and st.get("branch") == branch)


def ref_tip(s: Stip, ref: str) -> str:
    return git(s.root, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}", check=False)


def contains(s: Stip, tip: str, ancestor: str) -> bool:
    return run(["git", "merge-base", "--is-ancestor", ancestor, tip], s.root).code == 0


def has_origin(s: Stip) -> bool:
    return run(["git", "remote", "get-url", "origin"], s.root).code == 0


def remote_tip(s: Stip, branch: str) -> str:
    """The commit of the branch on origin, fetched so it can be compared and kept; '' without one."""
    p = run(["git", "ls-remote", "origin", f"refs/heads/{branch}"], s.root, timeout=GH_TIMEOUT)
    if p.code != 0:
        raise StipError(f"git ls-remote origin {branch} failed:\n{p.err.strip()}")
    tip = p.out.split()[0] if p.out.strip() else ""
    if tip:
        f = run(["git", "fetch", "-q", "--no-tags", "origin", f"refs/heads/{branch}"], s.root, timeout=GH_TIMEOUT)
        if f.code != 0:
            raise StipError(f"git fetch origin {branch} failed:\n{f.err.strip()}")
    return tip


def pr_state(s: Stip, pr: str) -> str:
    """OPEN, CLOSED or MERGED."""
    p = run(["gh", "pr", "view", pr, "--json", "state,mergedAt"], s.root, timeout=GH_TIMEOUT)
    if p.code != 0:
        raise StipError(f"gh pr view {pr} failed:\n{p.err.strip()}")
    try:
        data = json.loads(p.out)
        return "MERGED" if data.get("mergedAt") else str(data["state"]).upper()
    except (ValueError, TypeError, KeyError, AttributeError) as e:
        raise StipError(f"gh pr view {pr} gave unreadable output: {e}") from e


def free_name(taken, name) -> tuple[int, str]:
    """The first n from 1 whose name is not taken."""
    n = 1
    while taken(name(n)):
        n += 1
    return n, name(n)


def untracked_repos(wt: Path) -> list[str]:
    """The git repositories inside the worktree that no commit names: git lists them with a final slash."""
    return [p for p in git(wt, "ls-files", "--others", "--exclude-standard", "-z").split("\0") if p.endswith("/")]


def nested_repos(wt: Path) -> list[str]:
    """The git repositories inside the worktree that a commit keeps only as a link, without their files:
    untracked ones, and those committed as a link. A submodule's checkout has a .git file, not a folder."""
    links = [x.split("\t", 1)[1] for x in git(wt, "ls-files", "--stage", "-z").split("\0") if x.startswith("160000 ")]
    return untracked_repos(wt) + [p for p in links if (wt / p / ".git").is_dir()]


def put_away(sid: str, wt: Path, live: bool) -> None:
    """Free the worktree's path with one rename, then delete the folder: a removal that stops halfway
    is never read as the user's work, and the next one deletes the rest. A folder that cannot be deleted
    stays, and so does one that git no longer knows as a worktree: nobody committed what it holds."""
    if wt.exists():
        _, away = free_name(Path.exists, lambda n: wt.with_name(f".{'old' if live else 'left'}-{sid}-{n}"))
        try:
            wt.rename(away)
            if (away / ".git").is_file():
                (away / ".git").unlink()  # it would point at the next worktree of the spec
        except OSError as e:
            raise StipError(f"{sid}: not started, {wt} cannot be moved out of the way: {e}") from e
        if not live:
            say(f"{sid}: {wt} was not a git worktree any more, so its files are on no branch: they are left in {away}")
    for old in sorted(wt.parent.glob(".old-*")):
        shutil.rmtree(old, ignore_errors=True)
        if old.exists():
            say(f"{sid}: {old} could not be deleted: delete it by hand. The build goes on without it")


def set_aside(s: Stip, sid: str, st: dict, base: str) -> None:
    """Keep the rejected build of a spec that was approved again, and clear it from the state: the
    new build starts from `base`. Raises, with nothing changed, when the build cannot be kept whole
    or is still in use."""
    branch = st["branch"]
    # a set-aside that was stopped goes on with its own reason: the spec may have been rejected once more since
    rejection = (st.get("set_aside") or {}).get("rejection", st["rejection"])
    wt = Path(st.get("worktree") or s.worktree(sid))
    stop = f"{sid}: not started, its rejected build on {branch} stays as it is: "
    late = f"{sid}: not started, the next run finishes setting its rejected build aside: "
    pr = str(st.get("pr") or "")
    online, github = pr.startswith("http"), on_github(s)
    if not github and (online or ref_tip(s, f"refs/remotes/origin/{branch}")):
        raise StipError(stop + "it was pushed to GitHub, and gh cannot reach GitHub now.")
    # 1. the checks: nothing is changed before the last one
    state = ""
    if github:
        state = pr_state(s, pr) if online else ""
        if state == "MERGED":
            raise StipError(stop + f"its pull request {pr} was merged. A merged build cannot be rejected: "
                                   "write a new spec for what is wrong.")
        based = prs_based_on(s, branch)
        if based:
            raise StipError(stop + f"an open pull request is based on it: {', '.join(based)}. "
                                   f"Rejecting its spec does not close it: close it by hand (`gh pr close {based[0]}`), "
                                   "then run again.")
    stacked = [x["id"] for x in s.all_states() if x.get("base") == branch and x["id"] != sid
               and x.get("status") not in {"merged", "rejected"} and not rejected_build(x, x.get("branch", ""))]
    if stacked:
        raise StipError(stop + f"{', '.join(stacked)} is built on it. Reject it first.")
    remote = remote_tip(s, branch) if github and has_origin(s) else ""
    kept = str((st.get("set_aside") or {}).get("branch") or "")
    local = ref_tip(s, f"refs/heads/{branch}")
    if local and kept and ref_tip(s, f"refs/heads/{kept}"):
        kept = ""  # the name went to another branch since: take the next one
    if not local and not (kept and ref_tip(s, f"refs/heads/{kept}")):
        kept = ""  # the branch was deleted by hand: only the remote one, if any, is left to keep
    holder = f"refs/heads/{branch}" if local else f"refs/heads/{kept}" if kept else ""
    held = ref_tip(s, holder) if holder else ""
    behind = bool(remote and held and remote != held and not contains(s, held, remote))
    if behind and not contains(s, remote, held):
        raise StipError(stop + f"{holder[len('refs/heads/'):]} and origin/{branch} have diverged: each has commits "
                               f"the other does not have. Bring them together by hand (for example "
                               f"`git branch <name> {remote[:12]}`, then delete the remote branch), then run again.")
    admin = git(wt, "rev-parse", "--absolute-git-dir", check=False) if (wt / ".git").exists() else ""
    live = bool(admin)  # git still knows the folder as a worktree
    if live and not local:  # what it holds would be on no branch, and it is where the new build goes
        raise StipError(stop + f"the branch was deleted by hand and its worktree {wt} is still there. Put the branch back "
                               f"(`git -C {wt} switch -c {branch}`) or, when nothing there matters, remove the worktree "
                               f"(`git worktree remove --force {wt}`), then run again.")
    if local and live:  # work committed off the branch would miss the kept branch, and be lost with the worktree
        head = git(wt, "symbolic-ref", "-q", "--short", "HEAD", check=False)
        if head != branch:
            raise StipError(stop + f"its worktree {wt} is on {head or 'a detached HEAD'}, not on {branch}. "
                                   f"Finish or abort what is under way there, check out {branch} "
                                   f"(`git -C {wt} switch {branch}`), then run again.")
        nested = nested_repos(wt)
        if nested:
            raise StipError(stop + f"its worktree {wt} holds another git repository ({', '.join(nested)}), which a branch "
                                   "cannot keep. Move it somewhere else, then run again.")
        if (Path(admin) / "locked").exists():
            raise StipError(stop + f"its worktree is locked. Unlock it (`git worktree unlock {wt}`), then run again.")
    # 2. the local branch: the remote's commits, the worktree's work, then the new name
    if behind and local and live:
        p = run(["git", "merge", "-q", "--ff-only", remote], wt)
        if p.code != 0:
            raise StipError(stop + f"origin/{branch} has commits the local branch does not have, and the uncommitted "
                                   f"work in {wt} is in their way. Stash it (`git -C {wt} stash -u`), then run again; "
                                   f"a commit would make the two diverge.\n{tail(p.err.strip(), 500)}")
    elif behind:
        git(s.root, "update-ref", holder, remote, held)
    if local and live:
        commit_leftovers(wt, sid, "the rejected build", "--no-verify")  # a hook that refuses it would block every run
    rename = bool(local or (remote and not holder))  # else an earlier run did it, or no branch is left
    if rename and not kept:
        _, kept = free_name(lambda b: bool(ref_tip(s, f"refs/heads/{b}")), lambda n: f"rejected/{sid}-{n}")
        st["set_aside"] = {"branch": kept, "rejection": rejection}
        s.save(sid, st, f"setting the rejected build aside as {kept}")
    if local or not live:
        put_away(sid, wt, live)
    git(s.root, "worktree", "prune")
    if local:
        git(s.root, "branch", "--unset-upstream", branch, check=False)  # the new build pushes to the same name
        git(s.root, "branch", "-m", branch, kept)
    elif rename:
        git(s.root, "branch", kept, remote)
    # 3. GitHub: only now that every commit is on the kept branch
    if github and state == "OPEN":
        where = f"the local branch `{kept}` of the tech lead's repository" if kept else "no branch: it was deleted by hand"
        comment = (f"Stip closed this pull request: the tech lead rejected this build, then approved the spec "
                   f"again, so `{sid}` is built again from `{base}` in a new pull request.\n\n"
                   f"**Reason of the rejection**\n\n{rejection or 'None was given.'}\n\n"
                   f"The commits of this build are kept on {where}.")
        p = run(["gh", "pr", "close", pr, "--comment", comment], s.root, timeout=GH_TIMEOUT)
        if p.code != 0:
            raise StipError(late + f"gh pr close {pr} failed:\n{tail(p.err.strip(), 500)}")
    if remote:
        if not (kept and contains(s, ref_tip(s, f"refs/heads/{kept}"), remote)):
            raise StipError(late + f"origin/{branch} is not held by {kept or 'a kept branch'}.")
        # the lease: a commit pushed since the branch was read is on no other branch
        p = run(["git", "push", "-q", f"--force-with-lease=refs/heads/{branch}:{remote}", "origin",
                 f":refs/heads/{branch}"], s.root, timeout=GH_TIMEOUT)
        if p.code != 0:
            if remote_tip(s, branch) != remote:
                raise StipError(late + f"origin/{branch} changed in the meantime, so it was not deleted. "
                                       "The next run fetches it again.")
            raise StipError(late + f"the deletion of origin/{branch} failed:\n{tail(p.err.strip(), 500)}")
    # 4. the state: the build's records move aside, the new build starts empty
    records = s.state_dir / sid
    old = [records / name for name in BUILD_FILES if (records / name).exists()]
    if old:
        _, name = free_name(lambda d: (records / "previous" / d).exists(), str)
        (records / "previous" / name).mkdir(parents=True)
        for path in old:
            path.rename(records / "previous" / name / path.name)
        if pr and not online and (records / "previous" / name / Path(pr).name).is_file():
            pr = str((records / "previous" / name / Path(pr).name).relative_to(s.root))
    st.setdefault("previous_builds", []).append({"branch": kept, "pr": pr, "rejection": rejection, "at": now()})
    s.no_machine_reruns.pop(sid, None)  # they were for the closed pull request
    for key in BUILD_KEYS:
        st.pop(key, None)
    s.save(sid, st, f"rejected build kept as {kept}" if kept else "rejected build cleared: its branch was gone")
    say(f"{sid}: the rejected build is kept as {kept}" if kept else f"{sid}: the rejected build had no branch left")


def start_spec(s: Stip, sid: str) -> None:
    """Create the spec's branch and worktree with the approved contract and tests committed, or reopen
    a resumed spec. Runs in the main thread. Raises TakenOver when the tech lead decided something else
    meanwhile, or since the schedule was read: the specs started just before this one took their time."""
    st = s.load(sid)
    if st["status"] not in {"approved", "resume"}:
        raise TakenOver(st["status"])
    with s.hold(sid, st["status"], st):
        start_held(s, sid, st)


def ready_states(s: Stip, sid: str, st: dict) -> dict:
    """All the states, by spec, when every dependency of this one can still be built on. Raises
    StipError when one was sent back, or its CI turned red, since the schedule was read."""
    states = {x["id"]: x for x in s.all_states()}
    lost = [dep_note(d, states.get(d, {})) for d in st.get("depends_on", []) if not dep_ready(states.get(d, {}))]
    if lost:
        raise StipError(f"{sid}: not started, it waits for {', '.join(lost)}")
    return states


SETTINGS_TAKEN = "settings taken from the draft: "


def take_settings(s: Stip, sid: str, st: dict) -> None:
    """Give a spec that starts, or goes on, the settings its draft has now: see SETTINGS. A spec under way gets
    them on its branch, so that its files say what the build follows. It keeps its base, so a new order comes too
    late, and it keeps its settings once its pull request is open, or when the draft's contract is another one now.
    Raises StipError when they cannot be written there: going on without them would end as nobody wants any more."""
    under_way = st["status"] == "resume"
    if under_way and (st.get("pr") or not s.draft(sid).exists() or not Path(st["worktree"]).is_dir()
                      or s.draft_changed(st) or other_branch(st)):
        return
    digest = s.digest(s.contract_files(sid))
    if digest == st["hash"]:
        return
    spec = s.spec_json(sid)
    new, was, written = settings_of(s.cfg, sid, spec), st.get("settings") or {}, written_settings(spec)
    names = [k for k in SETTINGS if was.get(k, NOTHING) != written.get(k, NOTHING) and not (under_way and k == "depends_on")]
    if under_way:
        if not names:
            return
        new.pop("depends_on")
        wt, rel = Path(st["worktree"]), settings_path(sid)
        (wt / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(s.draft(sid) / "spec.json", wt / rel)
        try:
            if git(wt, "status", "--porcelain", "--", rel):
                git(wt, "commit", "-q", "--no-verify", "-m", f"chore({sid}): settings corrected since the approval", "--only", "--", rel)
        except StipError as e:  # a merge left open there, for instance
            git(wt, "checkout", "-q", "HEAD", "--", rel, check=False)
            raise StipError(f"{sid}: not started: its corrected settings cannot be written on {st['branch']}. "
                            f"Finish or abort what is open in {wt}, then run again.\n{e}")
        st["settings_commit"] = git(wt, "rev-parse", "HEAD")
    st.update({**new, "hash": digest, "settings": written})
    if names:
        s.save(sid, st, SETTINGS_TAKEN + ", ".join(names))
        say(f"{sid}: {SETTINGS_TAKEN}{', '.join(names)}")


def start_held(s: Stip, sid: str, st: dict) -> None:
    if st["status"] == "resume":
        (st.get("paused") or {}).pop("blocked", None)  # its agent is started again
        take_settings(s, sid, st)
        st["status"] = "building"
        s.save(sid, st, "resumed")
        return
    if s.draft_changed(st):
        st["status"] = "changed"
        s.save(sid, st, "draft changed since approval")
        raise StipError(f"{sid}: the draft changed since approval. Review it, then approve it again.")
    take_settings(s, sid, st)
    deps = list(st.get("depends_on", []))
    if s.stack_on.get(sid):  # it shares files with that one: once started, a dependency like the others
        deps.append(s.stack_on.pop(sid))
    states = ready_states(s, sid, {**st, "depends_on": deps})
    unmerged = [d for d in deps if states.get(d, {}).get("status") != "merged"]
    top = holds_all(states, unmerged)
    if top is None:
        raise StipError(f"{sid}: not started: no single branch holds {', '.join(unmerged)}")
    base = f"bot/{top}" if top else s.base
    branch, wt = f"bot/{sid}", s.worktree(sid)
    if rejected_build(st, branch):
        set_aside(s, sid, st, base)
    st.pop("rejection", None)  # of a draft that was never built: it is not about the build that starts now
    if git(s.root, "branch", "--list", branch):
        raise StipError(f"{sid}: branch {branch} already exists. Delete it or reject the spec.")
    git(s.root, "worktree", "add", "-q", "-b", branch, str(wt), base)
    try:
        spec_dir = wt / ".stip" / "specs" / sid
        spec_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(s.draft(sid) / "contract.md", spec_dir / "contract.md")
        shutil.copy2(s.draft(sid) / "spec.json", spec_dir / "spec.json")
        shutil.copytree(s.draft(sid) / "tests", wt / "tests" / "acceptance" / sid, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__"))
        git(wt, "add", "-A")
        git(wt, "commit", "-q", "-m", f"chore({sid}): approved contract and acceptance tests")
        st.update({"status": "building", "branch": branch, "base": base, "worktree": str(wt), "depends_on": deps,
                   "base_commit": git(wt, "rev-parse", base), "spec_commit": git(wt, "rev-parse", "HEAD"),
                   "started_at": now()})
        with s.locked():  # no dependency can be sent back between this last look and the write
            ready_states(s, sid, st)
            s.save(sid, st, f"started on {base}")
    except (TakenOver, StipError, OSError):  # the branch holds the contract only, and no state explains it: it would block the next start
        git(s.root, "worktree", "remove", "--force", str(wt), check=False)
        git(s.root, "branch", "-D", branch, check=False)
        raise


def contract_paths(sid: str) -> list[str]:
    return [f".stip/specs/{sid}", f"tests/acceptance/{sid}"]


def settings_path(sid: str) -> str:
    return f".stip/specs/{sid}/spec.json"


def restore_contract(s: Stip, sid: str, st: dict) -> bool:
    """Put the approved contract and tests back if an agent changed them.
    Returns True when something had to be restored."""
    wt = Path(st["worktree"])
    if s.digest(s.contract_files(sid, wt)) == st["hash"]:
        return False
    git(wt, "checkout", st["spec_commit"], "--", *contract_paths(sid))
    if st.get("settings_commit"):  # its settings were corrected since: see take_settings
        git(wt, "checkout", st["settings_commit"], "--", settings_path(sid))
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


def commit_leftovers(wt: Path, sid: str, label: str, *flags: str) -> None:
    """Commit what nobody committed in the worktree, except a git repository in there: a commit would
    hold a link to it and none of its files."""
    if git(wt, "status", "--porcelain"):
        nested = untracked_repos(wt)
        if nested:
            say(f"{sid}: a git repository in its worktree is in no commit: {', '.join(nested)}")
        git(wt, "add", "-A", "--", ".", *(f":(exclude,literal){x}" for x in nested))
        if git(wt, "diff", "--cached", "--name-only"):  # what changed inside a submodule cannot be added here
            git(wt, "commit", "-q", *flags, "-m", f"chore({sid}): uncommitted work from {label}")


def swept_ref(sid: str) -> str:
    return f"refs/stip/swept/{sid}"


def keep_swept(s: Stip, sid: str, wt: Path, when: str, tip: str = "") -> None:
    """Commit the worktree as it is, uncommitted changes included, on refs/stip/swept/<id>: a private
    ref that is never pushed. Its first parent is the commit checked out, its second what was swept before.
    With `tip`, that commit is kept instead of what is checked out."""
    if not tip:
        run(["git", "add", "-A", "--ignore-errors"], wt)  # a repository in there, or a file nobody may read, stops nothing
    last = ref_tip(s, swept_ref(sid))
    kept = git(wt, "commit-tree", f"{tip}^{{tree}}" if tip else git(wt, "write-tree"), "-p", tip or "HEAD", *(["-p", last] if last else []),
               "-m", f"stip({sid}): the worktree as it was swept {when}")
    git(wt, "update-ref", swept_ref(sid), kept)


def sweep(s: Stip, sid: str, wt: Path, when: str, to: str = "HEAD") -> int:
    """Bring a worktree to the commit `to`, clean: after a step that must not change files (the checks,
    a review), or to undo a fix. Someone may have typed or committed there meanwhile, so nothing is
    destroyed: see keep_swept. With another branch checked out there, the worktree is theirs: nothing in it
    moves, and only bot/<id> goes back to `to`. Returns how many uncommitted changes left the worktree."""
    branch = f"bot/{sid}"
    if git(wt, "rev-parse", "--abbrev-ref", "HEAD") != branch:
        tip = ref_tip(s, f"refs/heads/{branch}")
        if to != "HEAD" and tip and tip != to:
            keep_swept(s, sid, wt, when, tip)
            git(wt, "update-ref", f"refs/heads/{branch}", to, tip)
            say(f"{sid}: {branch} is back on {to[:10]} {when}, what it had is kept on {swept_ref(sid)}")
        return 0
    changed = git(wt, "status", "--porcelain").splitlines()
    if not changed and git(wt, "rev-parse", "HEAD") == git(wt, "rev-parse", to):
        return 0
    held = ref_tip(s, held_ref(sid))  # a CI fix that waits has its own ref
    undone = int(git(wt, "rev-list", "--count", "HEAD", f"^{to}", *([f"^{held}"] if held else [])))
    keep_swept(s, sid, wt, when)
    git(wt, "reset", "-q", "--hard", to)
    git(wt, "clean", "-q", "-fd")
    stays = git(wt, "status", "--porcelain").splitlines()  # a repository of its own in there, or in a submodule
    gone = sum(c not in stays for c in changed)
    what = " and ".join([f"{undone} commit(s)"] * bool(undone) + [f"{gone} uncommitted change(s)"] * bool(gone))
    if what:
        say(f"{sid}: {what} swept out of its worktree {when}, kept on {swept_ref(sid)}")
    return gone


# With `builder_sandbox`, nothing a builder wrote runs on this machine: the acceptance command and the
# `check` command each run in a burner sandbox, on a copy of the worktree and with no network.
#   burner exec <worktree> --cmd <command> --runs-dir .stip/state/<id>/checks --timeout-min <N> --json
# burner prints one JSON object. Only `exit_code`, `output_tail` and `timed_out` are read from it.
SANDBOX_NO_CHECKS = "the sandbox could not run the checks"
# On top of the command's own time limit: the sandbox is created, the dependencies installed, the sandbox removed.
BURNER_EXEC_SLACK_S = 600
BURNER_NOT_READY = 3  # burner's exit code when the machine is not ready: no sbx, no login
BURNER_EXEC_RECORD = "burner-exec.txt"  # in the runs folder: all that the last burner without a result said


class ChecksNotRun(StipError):
    """burner gave no result for a check command. Nothing is known about the code, so the attempt
    is neither green nor red, and another one would meet the same sandbox: the spec parks.
    `not_ready`: burner says this machine is the cause, so no builder can repair it. Otherwise the
    builder's own change can be (dependencies that do not install). `said` is what burner printed."""

    def __init__(self, why: str, not_ready: bool = False) -> None:
        super().__init__(why)
        self.not_ready, self.said = not_ready, ""

    def for_builder(self) -> str:
        """The reason with burner's output: a builder in a sandbox cannot open the file the reason names."""
        return f"{self}\n```\n{self.said or '(burner printed nothing)'}\n```"


def burner_result(out: str) -> dict | None:
    """The result `burner exec --json` printed: the last JSON object of its stdout that has
    `exit_code` and stands on its own. An object inside another one (the exit code of an install
    step, say) or inside a text (the command's own output) is never taken for the command's."""
    dec, i, found = json.JSONDecoder(), 0, None
    while True:
        i = out.find("{", i)
        if i < 0:
            return found
        try:
            obj, end = dec.raw_decode(out, i)
        except (ValueError, RecursionError):  # not JSON from here, or nested too deep to be a result
            i += 1
            continue
        if isinstance(obj, dict) and "exit_code" in obj:
            found = obj
        i = end


def sandbox_check(r: Result, minutes: int) -> tuple[int, str]:
    """The exit code and the output tail of a command that `burner exec` ran, read from what
    burner printed. Raises ChecksNotRun when burner failed or printed no result."""
    if r.timed_out:
        raise ChecksNotRun(f"{SANDBOX_NO_CHECKS}: burner exec ran longer than the {minutes} minutes of the command "
                           f"and {BURNER_EXEC_SLACK_S // 60} more for the sandbox")
    if r.code != 0:
        # burner's own exit code, never the command's: that one is in the result
        line = burner_error_line(r.err)[0] or burner_error_line(r.out)[0] or "burner gave no message"
        raise ChecksNotRun(f"{SANDBOX_NO_CHECKS} (burner exec exit {r.code}): {line}", r.code == BURNER_NOT_READY)
    found = burner_result(r.out) or {}
    code, timed_out = found.get("exit_code"), found.get("timed_out") is True
    known = isinstance(code, int) and not isinstance(code, bool)
    if timed_out and not (known and code != 0):
        code, known = 124, True  # stopped at its time limit: red, with the code a timeout has on the host
    if not known:
        said = burner_error_line(r.out)[0] or burner_error_line(r.err)[0] or "burner printed nothing"
        raise ChecksNotRun(f"{SANDBOX_NO_CHECKS}: burner exec printed no result with an exit code: {said}")
    text = found.get("output_tail")
    return code, text if isinstance(text, str) else ""


def run_check(s: Stip, sid: str, cmd: str, wt: Path) -> tuple[dict, str]:
    """One check command on a spec's worktree, with `test_timeout_s`: its evidence (`cmd`, `code`,
    `tail`, `where`) and the output its criteria are read from. It runs where the spec's builders
    run: on this machine, or with `builder_sandbox` in a burner sandbox and never here. Raises
    ChecksNotRun when the sandbox gives no result."""
    timeout = float(s.cfg["test_timeout_s"])
    if not s.builder_sandbox():
        r = run(cmd, wt, timeout=timeout, shell=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        return {"cmd": cmd, "code": r.code, "tail": tail(r.out + r.err), "where": "host"}, r.out + r.err
    burner = shutil.which("burner")
    if not burner:
        raise ChecksNotRun(f"{SANDBOX_NO_CHECKS}: {BUILDER_SANDBOX_NO_BURNER}", not_ready=True)
    runs_dir = s.state_dir / sid / "checks"
    minutes = max(1, math.ceil(timeout / 60))  # burner counts in whole minutes: rounded up, never less time
    line = [burner, "exec", str(wt), "--cmd", cmd, "--runs-dir", str(runs_dir), "--timeout-min", str(minutes), "--json"]
    # the command is inside the sandbox; STIP_AGENT still marks whatever burner starts here
    r = run(line, s.root, timeout=minutes * 60 + BURNER_EXEC_SLACK_S,
            env={**os.environ, "STIP_AGENT": "builder", "STIP_SPEC": sid})
    try:
        code, text = sandbox_check(r, minutes)
    except ChecksNotRun as e:
        e.said = tail(r.err.strip() or r.out.strip())
        record = runs_dir / BURNER_EXEC_RECORD
        try:
            runs_dir.mkdir(parents=True, exist_ok=True)
            record.write_text(f"$ {shlex.join(line)}\nexit {r.code}{' (stopped by the engine)' if r.timed_out else ''}, "
                              f"{now()}\n--- stdout ---\n{r.out}\n--- stderr ---\n{r.err}")
        except (OSError, ValueError):  # a folder that cannot be written, a text that cannot be encoded
            raise e from None  # the record is a help, never a second failure
        e.args = (f"{e}. Full output: {os.path.relpath(record, s.root)}",)
        raise
    return {"cmd": cmd, "code": code, "tail": tail(text), "where": "sandbox"}, text


def evaluate(s: Stip, sid: str, st: dict, tidy: bool = True) -> tuple[bool, dict]:
    """Run the acceptance tests and the repository checks on the worktree's
    HEAD: they decide. The listed docs that did not change are noted, for the reviewer
    and the tech lead to judge. The engine's own evidence.
    What the checks write in a clean worktree is no part of the build: it is swept
    out, unless `tidy` is False. Raises ChecksNotRun when the checks belong in the sandbox
    and it cannot run them."""
    wt = Path(st["worktree"])
    head = git(wt, "rev-parse", "HEAD")  # a commit made while they run is not the one they checked
    tidy = tidy and not git(wt, "status", "--porcelain")
    spec = s.spec_json(sid, wt)
    acc, output = run_check(s, sid, s.acceptance_cmd(spec, wt / "tests" / "acceptance" / sid, wt), wt)
    chk = run_check(s, sid, s.cfg["check"], wt)[0] if s.cfg.get("check") else None
    if tidy:
        sweep(s, sid, wt, "after the checks")
    changed = [x for x in git(wt, "diff", "--name-only", "--no-renames", "-z", st["spec_commit"], head).split("\0") if x]
    docs = spec.get("docs") or []
    docs_missing = [d for d in docs if not any(owned_by([d], x) for x in changed)]  # a file, a folder or a glob
    ids = [c["id"] for c in st.get("criteria") or contract_criteria(s.contract_text(sid, st))]
    ev = {"at": now(), "head": head,
          "acceptance": acc, "criteria": criteria_results(output, acc["code"], ids),
          "check": chk, "docs_missing": docs_missing,
          "docs": [{"path": d, "ok": d not in docs_missing} for d in docs]}
    return acc["code"] == 0 and (chk is None or chk["code"] == 0), ev


def docs_not_changed(ev: dict | None) -> list[str]:
    return [str(d) for d in (ev or {}).get("docs_missing") or []]


def failure_text(ev: dict) -> str:
    def failed(part: dict) -> str:
        # a builder cannot see where its checks ran: a test that needs the network fails only there
        where = ", in the sandbox, with no network" if part.get("where") == "sandbox" else ""
        return f"$ {part['cmd']}  (exit {part['code']}{where})\n{part['tail']}"

    parts = []
    if ev["acceptance"]["code"] != 0:
        parts.append(failed(ev["acceptance"]))
    if ev["check"] and ev["check"]["code"] != 0:
        parts.append(failed(ev["check"]))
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
    hand_over = IN_SANDBOX if s.builder_sandbox() else ON_HOST
    return BUILDER_PROMPT.format(
        sid=sid, title=st.get("title", sid), wt=wt, place=hand_over["place"].format(branch=st["branch"]),
        commits=hand_over["commits"], end=hand_over["end"],
        acceptance=s.acceptance_cmd(spec, wt / "tests" / "acceptance" / sid, wt),
        check=s.cfg.get("check") or "(none)", files=", ".join(spec.get("files", [])) or "(not listed)",
        docs=", ".join(spec.get("docs", [])) or "(none)", locked=", ".join(s.project_inputs()) or "(none)",
        cited=with_gap(s.cited_block(spec, st["base_commit"])), situation=situation)


def with_gap(block: str) -> str:
    return block + "\n" if block else ""


def record_agent(s: Stip, sid: str, st: dict, res: dict, label: str) -> dict:
    charge(st, res)
    verdict = last_json(res["text"], "status") or {}
    for d in verdict.get("decisions", []) or []:
        if isinstance(d, dict) and d.get("decision"):
            st.setdefault("decisions", []).append({"decision": str(d["decision"]), "why": str(d.get("why", "")),
                                                   "at": label})
    save_paid(s, sid, st, f"{label}: agent exit {res['code']}{' (timeout)' if res['timed_out'] else ''}",
              label, lambda late: charge(late, res))
    return verdict


def save_paid(s: Stip, sid: str, st: dict, event: str, label: str, pay) -> None:
    """Save what a paid step did. When the tech lead took the spec over during it, `pay` still adds its
    cost to the state they left."""
    try:
        s.save(sid, st, event)
    except TakenOver as e:
        if str(e) != "approved":  # approved again, the spec counts the cost of its next build only
            s.leave(sid, f"{label}: ended after the spec was {e}", pay)
        raise


def build_spec(s: Stip, sid: str) -> None:
    """One spec, from its first attempt to its draft PR, then the PR's CI. Runs in a worker thread."""
    st = s.load(sid)
    if st.get("ci") and str(st.get("pr", "")).startswith("http"):
        resume_ci(s, sid, st)  # parked or interrupted during a CI fix: the PR is open, only its CI is left
        return
    try:
        build_to_pr(s, sid, st)
    except ChecksNotRun as e:
        # no verdict on the work that is there: once the sandbox is repaired, the checks come first
        st["status"], st["question"], st["checks_pending"] = "parked", str(e), True
        s.save(sid, st, f"parked: {SANDBOX_NO_CHECKS}")
        say(f"{sid}: parked: {st['question']}")


def failed_checks_note(ev: dict) -> str:
    return f"the engine ran the checks and they failed:\n```\n{failure_text(ev)}\n```\nFix the cause."


def check_tip(s: Stip, sid: str, st: dict) -> tuple[bool, dict]:
    """The checks once more, on a commit that no builder made in this run: with the approved contract,
    tests and project inputs, whatever that commit did to them. The evidence is kept."""
    restore_contract(s, sid, st)
    restore_inputs(s, sid, st)
    ok, ev = evaluate(s, sid, st)
    st.setdefault("evidence", []).append(ev)
    return ok, ev


def settle(s: Stip, sid: str, st: dict, ok: bool, ev: dict | None) -> tuple[bool, dict | None]:
    """The verdict a pull request may carry: a proven one has its evidence on the last commit of its
    branch. What was committed there since the last checks is checked first; what nobody committed is
    no part of it. Another branch checked out in the worktree is left alone."""
    wt, elsewhere = Path(st["worktree"]), other_branch(st)
    if not elsewhere:
        sweep(s, sid, wt, "after its build")
        if ok and git(wt, "rev-parse", "HEAD") != ev["head"]:
            ok, ev = check_tip(s, sid, st)
            if not ok:
                st["unproven_reason"] = "the final commit failed the checks"
    if ok and ref_tip(s, f"refs/heads/{st['branch']}") != ev["head"]:
        ok, st["unproven_reason"] = False, (f"the checks did not run on the last commit of {st['branch']}: "
                                             f"{elsewhere or 'it moved while they ran'}")
    return ok, ev


def build_to_pr(s: Stip, sid: str, st: dict) -> None:
    """The attempts, the review, the QA and the PR of one spec, from the stage where it paused
    (the daily budget, an agent that could not start), if it did. When the branch moved during the pause, the checks run again first,
    and a red result goes back to the attempts. ChecksNotRun leaves it for `build_spec` to park."""
    paused = st.pop("paused", None) or {}  # an earlier run stopped before this stage
    stage = paused.get("stage") if paused.get("stage") in PAUSE_STAGES else "build"
    situation, moved = paused.get("situation"), False
    if stage != "build":  # the attempts ended before the pause: their verdict and their evidence stand
        sweep(s, sid, Path(st["worktree"]), "after the pause")
        ok, ev = bool(paused.get("proven")), (st.get("evidence") or [None])[-1]
        moved = bool(ev) and git(Path(st["worktree"]), "rev-parse", "HEAD") != ev["head"]
    elif situation:  # what the tech lead answered during the pause is not in the prompt it was going to get
        late = [x["text"] for x in st.get("answers", []) if x.get("at", "") >= paused.get("at", "")]
        situation += "\n\nSince then, the tech lead added:\n- " + "\n- ".join(late) if late else ""
    if moved:  # someone committed there since: that code has no verdict yet
        ok, ev = check_tip(s, sid, st)
        if ok:
            st.pop("unproven_reason", None)
            stage = "qa" if stage == "check" else stage  # its QA is played again, then its criteria are checked
        elif check_record(st).get("as_is"):  # no builder: the tech lead asked for the code as it is
            st["unproven_reason"] = "the commit made on the branch since the last check failed the checks"
            hold_red(s, sid, st, ev)
            return
        else:
            stage, situation = "build", (f"This is attempt {st['attempts'] + 1} of {st['max_attempts']}. Someone committed on "
                                         "the branch while the spec was paused. After that, " + failed_checks_note(ev))
        st.pop("qa", None)  # played on the code from before
        # a run that dies during the next step goes on from there, not from the first attempt
        st["paused"] = {"at": now(), "stage": stage, "proven": ok, **({} if ok else {"situation": situation})}
        s.save(sid, st, f"checked again, its branch moved during the pause: {'green' if ok else 'red'}")
        st.pop("paused")
        say(f"{sid}: its branch moved during the pause: checked again, {'green' if ok else 'red'}")
    checked = bool(s.checker())
    while True:  # once, and once more after each correction the checker asked for
        if stage == "build":
            ok, ev = build_attempts(s, sid, st, situation)
            if ok is None:
                return  # parked, or paused before an attempt
        if checked and not ok:
            hold_red(s, sid, st, ev)  # its review comes once it is green
            return
        if stage not in {"qa", "check"}:
            if not (check_record(st).get("correcting") and st.get("review")):  # a correction is checked, not reviewed again
                if not (fix_round if stage == "fix" else review_spec)(s, sid, st, proven=ok):
                    return  # paused before the review or before its fix round
            ok, ev = settle(s, sid, st, ok, ev)  # the review's fix moved the branch
            st.pop("qa", None)  # the QA of an earlier build is not this build's
        # a recipe played on other code is played again
        if ok and stage != "check" and not qa_spec(s, sid, st, resumed=stage == "qa" and not moved):
            return  # paused before a QA recipe
        ok, ev = settle(s, sid, st, ok, ev)
        if other_branch(st) and pause(s, sid, st, "qa", proven=ok):
            return  # the pull request is written from the spec's files, which are in the worktree
        if not checked:
            break
        if not ok:
            hold_red(s, sid, st, ev)
            return
        held = check_criteria(s, sid, st, ev["head"])
        if held is None:
            return  # held back, or paused
        if held:
            if other_branch(st) and pause(s, sid, st, "check", proven=True):
                return  # as above: the verdict is kept, and no other check runs
            st.pop("unproven_reason", None)  # of an earlier hold
            break
        stage, situation, moved = "build", None, False
    open_pr(s, sid, st, ev, proven=ok)
    if str(st.get("pr", "")).startswith("http"):
        follow_ci_safely(s, sid, st)


def build_attempts(s: Stip, sid: str, st: dict, situation: str | None = None) -> tuple[bool | None, dict | None]:
    """The builder's attempts, until the checks are green or a budget of the spec runs out:
    (green, the last evidence). (None, None) when the spec stops here instead: parked, or
    paused, by the daily budget or by a builder that could not start. `situation` is what the attempt a pause
    held back was going to be told."""
    wt = Path(st["worktree"])
    commit_leftovers(wt, sid, "before this run")  # the tech lead's, or an interrupted attempt's: it is where this run starts
    restore_contract(s, sid, st)
    restore_inputs(s, sid, st)
    answers, check = [x["text"] for x in st.get("answers", [])], check_record(st)
    situation = situation or (
        f"You are correcting a build. This is attempt {st['attempts'] + 1}, the spec's budget is {st['max_attempts']}."
        if check.get("correcting") else
        f"This is attempt 1 of {st['max_attempts']}." if not answers else
        "You are resuming this spec. The tech lead answered the question you parked:\n- "
        + "\n- ".join(answers) + f"\nAttempts used so far: {st['attempts']} of {st['max_attempts']}.")
    ok, ev, reason = False, None, ""
    if st.pop("checks_pending", None):
        # parked because the sandbox could not run the checks: the work of the last attempt is
        # still there, unjudged. Its checks run before any builder is asked for more.
        situation = (f"This is attempt {st['attempts'] + 1} of {st['max_attempts']}. The engine parked this spec because "
                     "the sandbox could not run the checks, and the tech lead answered:\n- " + "\n- ".join(answers) + "\n")
        try:
            ok, ev = evaluate(s, sid, st)
        except ChecksNotRun as e:
            # Still no verdict. One attempt per answer: a builder may repair what its own change broke,
            # and if the checks cannot run after it either, the spec parks again.
            if e.not_ready:
                raise
            if not budget_left(st):
                e.args = (f"{e}. No builder can look into it: the spec's budget is spent",)
                raise
            s.save(sid, st, f"{SANDBOX_NO_CHECKS} again: a builder gets the reason")
            situation += (f"The engine then tried the checks again on your last attempt: {e.for_builder()}\n"
                          "burner copies the worktree into a new sandbox and installs its dependencies before it runs a "
                          "command. If something in the worktree stops that (a lock file out of sync, a dependency that "
                          "does not install, a link that leaves the repository), fix it. If nothing in it does, park and say why.")
        else:
            st.setdefault("evidence", []).append(ev)
            s.save(sid, st, f"attempt {st['attempts']}: {'green' if ok else 'red'}")
            if not ok:
                situation += "The checks could run this time. After your last attempt " + failed_checks_note(ev)
    while not ok:
        granted = check.get("granted")  # the one correction an answer pays for, whatever was spent
        if st["attempts"] >= st["max_attempts"] and not granted:
            reason = f"the attempt budget ({st['max_attempts']}) ran out"
            break
        if cost_spent(st) and not granted:
            reason = f"the cost budget (${st['max_cost_usd']}) ran out"
            break
        if pause(s, sid, st, "build", situation=situation):
            return None, None
        st["attempts"] += 1
        n = st["attempts"]
        say(f"{sid}: attempt {n}/{st['max_attempts']}")
        res = s.agent("builder", builder_prompt(s, sid, st, situation + correction_note(st)), wt, sid, f"build-{n}")
        if res["blocked"]:
            st["attempts"] -= 1
            charge(st, res)  # nothing, unless the plan's limit stopped it in the middle of its work
            if agent_worked(res) and CUT_SHORT not in situation:
                situation += f"\n\n{CUT_SHORT}"
            pause_blocked(s, sid, st, "build", "builder", res["blocked"], situation=situation)
            return None, None
        check.pop("granted", None)
        verdict = record_agent(s, sid, st, res, f"attempt {n}")
        if other_branch(st) and pause(s, sid, st, "build", situation=(  # what is in the worktree is someone's own now
                f"This is attempt {n + 1} of {st['max_attempts']}. Someone checked out another branch in the worktree "
                "during the last attempt, so nobody checked what it did.")):
            return None, None
        tampered = restore_contract(s, sid, st)
        tampered = restore_inputs(s, sid, st) or tampered
        commit_leftovers(wt, sid, f"attempt {n}")
        if res.get("sandbox_refused"):
            st["status"] = "parked"
            st["question"] = res["sandbox_refused"]
            s.save(sid, st, "parked: burner refused the run")
            say(f"{sid}: parked: {st['question']}")
            return None, None
        if verdict.get("status") == "park" and not tampered:
            if granted:
                check["granted"] = True  # the correction is still to be made, once this question is answered
            st["status"] = "parked"
            st["question"] = str(verdict.get("question") or "(the builder parked without a question)")
            s.save(sid, st, "parked")
            say(f"{sid}: parked: {st['question']}")
            return None, None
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
        if res.get("sandbox_error"):
            timeout_note += (f"Nothing of your last attempt reached the worktree: {res['sandbox_error']}\n"
                             "Work from the worktree as it is now. ")
        situation = (f"This is attempt {n + 1} of {st['max_attempts']}. {timeout_note}After your last attempt "
                     + failed_checks_note(ev))
    if ok:
        say(f"{sid}: green after {st['attempts']} attempt(s)")
    else:
        say(f"{sid}: not proven: {reason}")
        st["unproven_reason"] = reason
    return ok, ev


SEVERITIES = ("high", "medium", "low", "nit")


def finding_counts(findings: list) -> str:
    """'1 medium, 3 low', most severe first, or 'no finding'."""
    sev: dict = {}
    for f in findings:
        k = str(f.get("severity", "?")).lower()
        sev[k] = sev.get(k, 0) + 1
    order = sorted(sev, key=lambda k: SEVERITIES.index(k) if k in SEVERITIES else len(SEVERITIES))
    return ", ".join(f"{sev[k]} {k}" for k in order) or "no finding"


def review_spec(s: Stip, sid: str, st: dict, proven: bool) -> bool:
    """A fresh reviewer reads the engine-computed diff. When the build is
    green, its findings get one fix round; a round that breaks the tests or
    changes a locked file is undone. Returns False when the spec pauses before the
    review or before the fix round: the daily budget is spent, or the agent could not start."""
    if pause(s, sid, st, "review", proven=proven):
        return False
    wt = Path(st["worktree"])
    lines = diff_lines(wt, st, sid)
    st["diff_lines"] = lines
    diff = git(wt, "diff", st["base_commit"], "HEAD")
    contract = (wt / ".stip" / "specs" / sid / "contract.md").read_text()
    missing = docs_not_changed((st.get("evidence") or [None])[-1])
    prompt = REVIEWER_PROMPT.format(sid=sid, title=st.get("title", sid), wt=wt, contract=contract,
                                    cited=with_gap(s.cited_block(s.spec_json(sid, wt), st["base_commit"])),
                                    base=st["base"], lines=lines, diff=tail(diff, DIFF_LIMIT),
                                    docs=DOCS_NOT_CHANGED.format(docs=", ".join(missing)) if missing else "")
    say(f"{sid}: fresh review ({lines} changed lines)")
    res = s.agent("reviewer", prompt, wt, sid, "review")
    charge(st, res)
    sweep(s, sid, wt, "after its review")
    if res["blocked"]:
        pause_blocked(s, sid, st, "review", "reviewer", res["blocked"], proven=proven)
        return False
    v = last_json(res["text"], "verdict") or {"verdict": "none", "findings": []}
    findings = [f for f in v.get("findings", []) or [] if isinstance(f, dict)]
    review = {"at": now(), "verdict": str(v.get("verdict")), "findings": findings, "fixed": False}
    st["review"] = review
    save_paid(s, sid, st, f"review {review['verdict']}: {finding_counts(findings)}", "review", lambda late: charge(late, res))
    return fix_round(s, sid, st, proven)


def fix_round(s: Stip, sid: str, st: dict, proven: bool) -> bool:
    """The one fix round of the review kept in the state, for its high and medium findings.
    Also where a later run continues a spec that paused before this round: the review is not
    run again. Returns False when the spec pauses here, as in `review_spec`."""
    wt = Path(st["worktree"])
    review = st.setdefault("review", {"at": now(), "verdict": "none", "findings": [], "fixed": False})
    real = [f for f in review.get("findings") or []
            if isinstance(f, dict) and str(f.get("severity", "")).lower() in {"high", "medium"}]
    if proven and real:
        if pause(s, sid, st, "fix", proven=proven):
            return False
        before = git(wt, "rev-parse", "HEAD")
        listing = "\n".join(f"- [{f.get('severity', '?')}] {f.get('where', '?')}: {f.get('problem', '')}"
                            for f in real)
        situation = ("The build is green. A fresh reviewer read the diff and reported the findings below. "
                     "Fix the ones that hold up, in one round, and keep the acceptance tests passing. Record "
                     f"each finding you reject as a decision, with the reason.\n{listing}")
        say(f"{sid}: fixing {len(real)} review finding(s)")
        res = s.agent("builder", builder_prompt(s, sid, st, situation), wt, sid, "fix")
        if res["blocked"]:  # the round is not spent
            charge(st, res)
            if agent_worked(res):  # half a fix: the round is made again from the green build
                sweep(s, sid, wt, "after its review fix was cut short", before)
            pause_blocked(s, sid, st, "fix", "builder", res["blocked"], proven=proven)
            return False
        record_agent(s, sid, st, res, "review fix")
        if other_branch(st):  # what is in the worktree is someone's own now, not the fix: the round is made again later
            sweep(s, sid, wt, "after its review fix", before)
            return not pause(s, sid, st, "fix", proven=proven)
        tampered = restore_contract(s, sid, st)
        tampered = restore_inputs(s, sid, st) or tampered
        commit_leftovers(wt, sid, "the review fix")
        lost, unchecked = res.get("sandbox_error"), None
        if not lost:
            try:
                green = evaluate(s, sid, st)[0]
            except ChecksNotRun as e:  # no verdict on the fix: it is not kept, and the spec parks below
                green, unchecked = False, e
        if lost:
            # Nothing reached the worktree: the round fixed nothing and there is nothing to undo or
            # to check again. The round is spent all the same: the review gets one, never a retry.
            review["fixed"] = False
            review["undone"] = lost.splitlines()[0]
            review["note"] = f"the fix round was lost: {review['undone']}"
        elif green and not tampered:
            review["fixed"] = True
        else:
            sweep(s, sid, wt, "after its review fix", before)
            review["fixed"] = False
            broke = "changed locked files" if tampered else "could not be checked" if unchecked else "broke the checks"
            review["undone"] = f"it {broke}"
            review["note"] = f"the fix round {broke}, so the engine undid it"
        st["diff_lines"] = diff_lines(wt, st, sid)
        s.save(sid, st, "review fix kept" if review["fixed"] else f"review fix undone: {review['undone']}")
        if unchecked:
            raise unchecked
    return True


# ---------- the check of the criteria ----------------------------------------------
# With `agents.checker`, a proven build opens no pull request before a fresh agent used the product and saw every
# criterion hold. The engine reads its verdicts and trusts none that lacks its proof. `criteria_check` in the state
# keeps the fields of `status --json` (CHECK_FIELDS), and what the engine needs to go on:
#   left        the checks this build may still get
#   correcting  what the next builder is told: "criteria" (the verdicts) or "tests" (the red checks)
#   granted     the tech lead answered: one attempt, even when the attempts are spent
#   as_is       the tech lead answered with --as-is: one check, and no builder
#   after_fix   "due" once a CI fix is pushed, "done" once the criteria were checked after it
#   untold      GitHub did not take the description that says what that last check found

CHECK_FIELDS = {"head": "", "at": None, "runs": 0, "reason": "", "criteria": [], "notes": [], "held_back": "", "opened_anyway": ""}
CHECKS_PER_BUILD = 2
VERDICTS = ("held", "not held", "unclear", "not proven")  # the worst last
EVIDENCE_KEPT = 2000  # characters of one criterion's evidence that the state keeps and a builder gets
EVIDENCE_SHOWN = 600  # and that the question and the description show
CHECK_NOTES = 20
RED_SHOWN = 1500  # characters of the red tests' output in the question

CHECKER_PROMPT = """You are a fresh checker: you did not write this code. Its tests are green and its diff was reviewed. That does not prove that it does what was promised. Use the product as its user would, and say for each criterion whether it holds.

Spec: {sid} ({title})
Worktree: {wt}
Commit: {head}

The criteria to check, all of them, word for word:
{criteria}

Contract:
{contract}

{cited}How its author suggests to try it:
{kit}

{answers}What to do:
1. For each criterion, run the product yourself: first the normal case, then the failure path. Write down the command and what it printed.
2. Never count a green test as a proof, neither the project's nor the acceptance tests. Reading the code is no proof either.
3. When something fails, do it a second time before you say that it fails.
4. Judge the words of the criterion, not what you would have liked. What no criterion says goes into the notes, and blocks nothing.

Give each criterion one verdict:
- "held": you saw it work. Give the evidence: the command and what it printed.
- "not held": you saw it fail, twice. Give the evidence, and in "quote" the words of the criterion that do not hold, copied exactly.
- "unclear": its words read in two ways, and the product satisfies only one. Give in "quote" the words, copied exactly, and both "readings".
- "not proven": you could not check it. Give as evidence what you tried, what stopped you, and what it would take.

Do not change the code, commit or push. Work in this worktree or in a temporary folder: the engine removes what you leave in the worktree. Do not contact people or outside services. Nobody can answer a question: decide. Stop the processes you start, by their PID; never use pkill or killall.

End your reply with this JSON object, alone on the last lines, with one entry per criterion:
{{"criteria": [{{"id": "AC-1", "verdict": "held" or "not held" or "unclear" or "not proven", "quote": "", "readings": [], "evidence": "the command and what it printed"}}], "notes": ["what no criterion says"]}}
"""


def check_record(st: dict) -> dict:
    """What the state keeps of the check of the criteria, {} without one: to read, see open_record to write."""
    return st.get("criteria_check") or {}


def open_record(st: dict) -> dict:
    if not st.get("criteria_check"):
        st["criteria_check"] = json.loads(json.dumps(CHECK_FIELDS))
    return st["criteria_check"]


def check_view(st: dict) -> dict | None:
    """`criteria_check` in `status --json`."""
    kept = check_record(st)
    return {k: kept.get(k, default) for k, default in CHECK_FIELDS.items()} if kept else None


def held_back(st: dict) -> str:
    """What holds a parked spec back from its pull request: `criteria`, `tests`, or '' for any other question."""
    return str(check_record(st).get("held_back") or "") if st.get("status") == "parked" else ""


def criteria_words(contract: str) -> dict[str, str]:
    """Each criterion of a contract word for word, with the lines it goes on over: contract_criteria keeps the first."""
    words: dict[str, list[str]] = {}
    current, after_blank = None, False
    for line, plan in contract_lines(contract):
        m = None if plan else AC_LINE.match(line)
        if m:
            current = None if m.group(1) in words else words.setdefault(m.group(1), [m.group(2)])
        elif not line.strip():
            after_blank = True
            continue
        elif current is not None and not plan and (
                line[:1].isspace() or not (after_blank or re.match(r"[-*+#>|]|\d+[.)]\s", line))):
            current.append(line)
        else:
            current = None
        after_blank = False
    return {ac: " ".join(" ".join(parts).split()) for ac, parts in words.items()}


def one_verdict(entry: dict, text: str, clean=str) -> dict:
    """One verdict of the checker as the engine counts it: `not proven`, with the reason, when it is not one of the
    four or lacks what it must carry. `clean` takes the paths of this machine out of a text: before any cut, since half
    a path is not recognized any more, and after the quote is looked for in the criterion."""
    flat = lambda x: " ".join(x.split()) if isinstance(x, str) else ""
    shown = lambda x: flat(clean(x)) if isinstance(x, str) else ""
    said, quote, evidence = flat(entry.get("verdict")).lower(), flat(entry.get("quote")), shown(entry.get("evidence"))
    readings = entry.get("readings") if isinstance(entry.get("readings"), list) else []
    readings = [shown(x) for x in readings if shown(x)]
    problem = ""
    if said not in VERDICTS:
        problem = f"the checker gave a verdict that does not exist: {shown(entry.get('verdict'))[:80] or '(none)'}"
    elif said != "unclear" and not evidence:
        problem = f"the checker said {said} without evidence"
    elif said in {"not held", "unclear"} and not quote:
        problem = f"the checker said {said} without quoting the criterion"
    elif said in {"not held", "unclear"} and quote.casefold() not in flat(text).casefold():
        problem = f"the checker said {said} about words that the criterion does not have"
    elif said == "unclear" and len(readings) < 2:
        problem = "the checker said unclear without giving both readings"
    if problem:
        said, evidence = "not proven", problem + (f". Its evidence: {evidence}" if evidence else "")
    if len(evidence) > EVIDENCE_KEPT:
        evidence = evidence[:EVIDENCE_KEPT - 1] + "…"
    return {"verdict": said, "quote": shown(entry.get("quote"))[:EVIDENCE_KEPT],
            "readings": [x[:EVIDENCE_KEPT] for x in readings[:4]], "evidence": evidence}


def read_verdicts(reply: dict, words: dict[str, str], clean=str) -> list[dict]:
    """The verdict on every criterion of the contract, in its order. Of two verdicts on one, the worst counts."""
    given: dict[str, list[dict]] = {}
    for entry in reply["criteria"]:
        if isinstance(entry, dict):
            given.setdefault(str(entry.get("id")).strip().upper(), []).append(entry)
    out = []
    for ac, text in words.items():
        found = [one_verdict(x, text, clean) for x in given.get(ac, [])] or [
            {"verdict": "not proven", "quote": "", "readings": [], "evidence": "the checker gave no verdict on it"}]
        out.append({"id": ac, **max(found, key=lambda x: VERDICTS.index(x["verdict"]))})
    return out


def not_held(record: dict) -> list[dict]:
    return [c for c in record.get("criteria") or [] if c["verdict"] != "held"]


def verdict_counts(criteria: list[dict]) -> str:
    """`AC-1 not held, AC-3 unclear`."""
    return ", ".join(f"{c['id']} {c['verdict']}" for c in criteria)


def verdict_proof(c: dict, limit: int = EVIDENCE_SHOWN) -> str:
    """The quote, the readings and the evidence of one verdict, on one line."""
    evidence = c["evidence"] if len(c["evidence"]) <= limit else c["evidence"][:limit - 1] + "…"
    if c["verdict"] == "held":
        return evidence
    return " · ".join(x for x in (f"“{c['quote']}”" if c["quote"] else "",
                                  "it reads as " + " or as ".join(f"“{r}”" for r in c["readings"]) if c["readings"] else "",
                                  evidence) if x)


def verdict_line(c: dict, limit: int = EVIDENCE_SHOWN) -> str:
    return f"{c['id']} {c['verdict']}: {verdict_proof(c, limit)}"


def check_section(st: dict) -> list[str]:
    """`## Acceptance criteria` for the description and the notes, [] when no check gave a verdict."""
    record = check_record(st)
    if not record.get("head"):
        return []
    out = ["## Acceptance criteria", "", f"Checked on commit `{record['head'][:10]}` by an agent that used the product.", "",
           "| Criterion | Verdict | Evidence |", "|---|---|---|"]
    out += [f"| {c['id']} | {c['verdict']} | {cell(verdict_proof(c))} |" for c in record.get("criteria") or []]
    if record.get("notes"):
        out += ["", "Notes, on what no criterion says:", "", *[f"- {' '.join(n.split())}" for n in record["notes"]]]
    return [*out, ""]


def without_paths(s: Stip, st: dict, text: str) -> str:
    """A text for the public, without the folders of this machine: paths in the worktree and in the repository become
    relative, the home folder becomes `~`."""
    names: dict[str, str] = {}
    for path, name in ((st.get("worktree"), "."), (s.root, "."), (Path.home(), "~")):
        for p in {str(path), os.path.realpath(path)} if path else ():
            for form in (p, p.removeprefix("/private")):  # macOS gives its temporary folders both names
                if len(form) > 1:
                    names.setdefault(form, name)
    for p in sorted(names, key=len, reverse=True):
        if names[p] == ".":
            text = re.sub(re.escape(p) + r"/(?=[\w.@-])", "", text)
        text = re.sub(re.escape(p) + r"(?![\w-])", names[p], text)
    return text


def correction_note(st: dict) -> str:
    """What a builder that corrects a held or refused build is told, after its situation; '' for any other builder."""
    record = check_record(st)
    if not record.get("correcting"):
        return ""
    parts = []
    refused = not_held(record)
    if record["correcting"] == "tests" and st.get("evidence"):
        parts.append("The spec was held back because its checks are red: " + failed_checks_note(st["evidence"][-1]))
    if refused:
        parts.append("An agent used the product and checked every criterion of the contract. These do not hold, green tests or not:\n"
                     + "\n".join(f"- {verdict_line(c, EVIDENCE_KEPT)}" for c in refused)
                     + "\nReproduce each one, then correct the product so that the criterion holds in the normal case and on the failure "
                     "path. Cover it with a test of your own. Every criterion is checked again after you, so break none.")
    if st.get("answers"):
        parts.append("The tech lead answered:\n- " + "\n- ".join(x["text"] for x in st["answers"]))
    return "".join(f"\n\n{x}" for x in parts)


def no_verdict(res: dict) -> str:
    """Why a checker that gave no verdict stopped: the line that names the plan's limit, else the last line it printed."""
    if res["blocked"]:
        return res["blocked"]
    out, err = ([" ".join("".join(c if c.isprintable() else " " for c in x).split()) for x in text.splitlines()
                 if x.strip() and not (event_of(x) or {}).get("type")] for text in (res["text"], res["err"]))
    lines = [x for x in (out + err if res["code"] else err + out) if x]
    said = next((x for x in reversed(lines) if plan_limit(x)), "") or (lines[-1] if lines else "")
    said = said if len(said) <= BLOCKED_MESSAGE else said[:BLOCKED_MESSAGE - 1] + "…"
    if plan_limit(said):
        return said
    if res["timed_out"]:
        return "it ran out of time" + (f": {said}" if said else "")
    return said or f"it printed nothing (exit {res['code']})"


def run_checker(s: Stip, sid: str, st: dict, head: str, kind: str) -> tuple[dict | None, str, dict]:
    """One fresh checker on the commit `head`, which is checked out in the worktree: (its reply, '', the step), or
    (None, why it gave no verdict, the step). Its cost is charged, and what it leaves in the worktree is swept."""
    wt = Path(st["worktree"])
    spec, contract = s.spec_json(sid, wt), s.contract_text(sid, st)
    t = spec.get("try") if isinstance(spec.get("try"), dict) else {}
    scenarios = t.get("scenarios") if isinstance(t.get("scenarios"), list) else []
    kit = [f"{name.capitalize()}: {t[name]}" for name in ("command", "port") if t.get(name)]
    kit += [f"{i}. {x}" for i, x in enumerate(scenarios, 1)]
    answers = [f"- {x['text']}" + (f"\n  It answers this question: {' '.join(str(x['question']).split())}" if x.get("question") else "")
               for x in st.get("answers", [])]
    prompt = CHECKER_PROMPT.format(
        sid=sid, title=st.get("title", sid), wt=wt, head=head, contract=contract, kit="\n".join(kit) or "(nothing)",
        criteria="\n".join(f"- {ac}: {text}" for ac, text in criteria_words(contract).items()),
        cited=with_gap(s.cited_block(spec, st["base_commit"])),
        answers="What the tech lead answered on this spec, which settles how to read it:\n" + "\n".join(answers) + "\n\n" if answers else "")
    say(f"{sid}: check of the criteria on {head[:10]}")
    try:
        res = s.agent("checker", prompt, wt, sid, kind)
    except (StipError, OSError) as e:  # its command is not there: nothing is wrong with the spec
        res = {"text": "", "err": "", "code": 1, "timed_out": False, "cost": 0.0, "blocked": " ".join(str(e).split())}
    charge(st, res)
    sweep(s, sid, wt, "after the check of its criteria", head)  # a commit too: only `head` was built and tested
    reply = None if res["blocked"] or res["timed_out"] or res["code"] else last_json(res["text"], "criteria")
    if reply is None or not isinstance(reply["criteria"], list):
        return None, no_verdict(res), res
    return reply, "", res


def keep_verdicts(s: Stip, sid: str, st: dict, reply: dict, head: str) -> list[dict]:
    """Write a checker's verdicts into the state's record. Returns the criteria that are not held."""
    record, clean = open_record(st), lambda text: without_paths(s, st, text)
    notes = reply.get("notes") if isinstance(reply.get("notes"), list) else [reply.get("notes")]
    record.update(head=head, at=now(), runs=record.get("runs", 0) + 1,
                  criteria=read_verdicts(reply, criteria_words(s.contract_text(sid, st)), clean),
                  notes=[clean(x.strip())[:EVIDENCE_SHOWN] for x in notes if isinstance(x, str) and x.strip()][:CHECK_NOTES])
    record["reason"] = verdict_counts(not_held(record))
    return not_held(record)


def check_criteria(s: Stip, sid: str, st: dict, head: str) -> bool | None:
    """The check of a proven build before its pull request opens. True when every criterion is held; False when a
    builder corrects the refused ones first; None when the spec stops here, held back or paused."""
    if not criteria_words(s.contract_text(sid, st)):
        return True  # a contract that lists no criterion: there is nothing to check
    record = open_record(st)
    if record.get("head") == head and record["criteria"] and not not_held(record):
        return True  # checked just before a pause
    if pause(s, sid, st, "check", proven=True):
        return None
    # a run that dies during the check makes the check again, and nothing else
    st["paused"] = {"at": now(), "stage": "check", "proven": True}
    s.save(sid, st, "check of the criteria")
    st.pop("paused")
    reply, why, res = run_checker(s, sid, st, head, "check")
    if reply is None:
        pause_blocked(s, sid, st, "check", "checker", why, proven=True)
        return None
    refused = keep_verdicts(s, sid, st, reply, head)
    record["left"] = record.get("left", CHECKS_PER_BUILD) - 1
    record.pop("as_is", None)
    record.pop("correcting", None)
    paid = lambda late: charge(late, res)
    if not refused:
        save_paid(s, sid, st, f"criteria: all {len(record['criteria'])} held", "check", paid)
        say(f"{sid}: every criterion is held")
        return True
    left = record["left"] > 0 and st["attempts"] < st["max_attempts"] and not cost_spent(st)
    if left and all(c["verdict"] == "not held" for c in refused):
        record["correcting"] = "criteria"
        save_paid(s, sid, st, f"criteria: {record['reason']}: a builder corrects them", "check", paid)
        say(f"{sid}: {record['reason']}: a builder corrects them")
        return False
    hold_back(s, sid, st, "criteria", f"{len(refused)} of {len(record['criteria'])} criteria are not held, so no pull request is open:\n"
              + "\n".join(f"- {verdict_line(c)}" for c in refused), paid)
    return None


def hold_back(s: Stip, sid: str, st: dict, by: str, question: str, paid=lambda late: None) -> None:
    """No pull request: the spec waits, parked, for the tech lead's decision."""
    record = open_record(st)
    record["held_back"] = by
    record.pop("as_is", None)
    record.pop("granted", None)
    st.pop("paused", None)
    st["status"], st["question"], st["unproven_reason"] = "parked", question, record["reason"]
    write_notes(s, sid, st, (st.get("evidence") or [None])[-1], False)
    save_paid(s, sid, st, f"held back: {record['reason']}", "check", paid)
    say(f"{sid}: held back, no pull request: {record['reason']}")


def hold_red(s: Stip, sid: str, st: dict, ev: dict | None) -> None:
    """With `agents.checker`, a build that is not proven opens no pull request, and no checker starts on it."""
    reason = open_record(st)["reason"] = st.get("unproven_reason") or "the checks fail"
    red = failure_text(ev) if ev else ""
    hold_back(s, sid, st, "tests", f"The build is not proven: {reason}. No pull request is open."
              + (f"\nThe end of the red checks:\n{tail(red, RED_SHOWN)}" if red else ""))


def settle_held(st: dict, as_is: bool) -> None:
    """The tech lead answered a spec that was held back: one full check, after one correction or on the code as it is."""
    record = st["criteria_check"]
    by, record["held_back"], record["left"] = record["held_back"], "", 1
    if as_is:
        record["as_is"] = True
        st["paused"] = {"at": now(), "stage": "check", "proven": True, "answered": True}
    else:
        record.update(correcting=by, granted=True)


def cmd_open(s: Stip, a) -> None:
    """`open <id> "<why>"`: the draft pull request of a spec that is held back, as NOT PROVEN."""
    st, reason = s.load(a.id), " ".join(a.reason.split())
    by = held_back(st)
    if not by:
        raise StipError(f"{a.id} is not held back (status {st.get('status')}): there is no pull request to open anyway.")
    if not reason:
        raise StipError(f'Say why it opens although it is not proven: open {a.id} "<why>"')
    if not Path(st["worktree"]).is_dir():
        raise StipError(f"The worktree of {a.id} is gone: {st['worktree']}")
    record = st["criteria_check"]
    seen = record["head"] if by == "criteria" else ((st.get("evidence") or [{}])[-1]).get("head", "")
    if ref_tip(s, f"refs/heads/{st['branch']}") != seen:
        again = (f'Check it as it is now: answer {a.id} "<answer>" --as-is' if by == "criteria"
                 else f'Have it corrected and checked: answer {a.id} "<answer>"')
        raise StipError(f"{st['branch']} moved since the check: nobody checked its last commit. {again}")
    if other_branch(st):
        raise StipError(f"{other_branch(st)} ({st['worktree']}): switch it back to {st['branch']} first.")
    try:
        with s.hold(a.id, "parked", st):
            record.update(held_back="", opened_anyway=reason)
            event = f"opened anyway: {reason}"
            st.setdefault("history", []).append({"at": now(), "event": event, **({"said": a.said} if a.said else {})})
            open_pr(s, a.id, st, (st.get("evidence") or [None])[-1], proven=False)
            s.emit("spec", id=a.id, event=event, status=st["status"])
    except TakenOver as e:
        raise StipError(f"{a.id} was {e} meanwhile: see its status.") from e
    if st.get("pr_error"):
        print(f"Warning: GitHub did not take it, the pull request is only a local file: {st['pr_error']}", file=sys.stderr)


def check_after_fix(s: Stip, sid: str, st: dict) -> None:
    """Once the CI is green after a fix the engine pushed: every criterion once more, on the commit of the pull request,
    and its description says what was found. Without a verdict, or while someone works in the worktree, the next run does it."""
    record, ci, wt = check_record(st), st["ci"], Path(st["worktree"])
    if check_due(st):
        if not s.checker():  # the setting was removed since: nothing waits for a check any more
            record.pop("after_fix")
            s.save(sid, st, "criteria not checked after the ci fix: no agents.checker")
            return
        if pause_ci(s, sid, st, "the check of its criteria waits"):
            return
        busy, head = worktree_in_use(s, sid, st), git(wt, "rev-parse", "HEAD")
        if not busy and head != (ref_tip(s, f"refs/remotes/origin/{st['branch']}") or head):
            busy = f"{st['branch']} is not on the commit of its pull request"
        if busy:
            ci["waits"] = f"someone works in its worktree: {busy}"
            save_once(s, sid, st, "check of the criteria waits: someone works in its worktree")
            say(f"{sid}: the check of its criteria waits: {busy} ({wt})")
            return
        sweep(s, sid, wt, "before the check of its criteria")
        reply, why, res = run_checker(s, sid, st, head, "ci-check")
        if reply is None:
            s.blocked.add(sid)
            ci["blocked"] = blocked_by(s, "checker", why)
            s.save(sid, st, f"paused: {blocked_text('checker', why)}")
            say(f"{sid}: the check of its criteria waits: {blocked_agent(st)}")
            return
        refused = keep_verdicts(s, sid, st, reply, head)
        record.update(after_fix="done", untold=True)
        if refused:
            st["proven"], st["unproven_reason"] = False, record["reason"]
        save_paid(s, sid, st, f"criteria after the ci fix: {record['reason'] or 'all held'}", "check", lambda late: charge(late, res))
        say(f"{sid}: after its CI fix: {record['reason'] + ' (NOT PROVEN)' if refused else 'every criterion is held'}")
    if record.get("untold"):
        tell_check(s, sid, st)


def tell_check(s: Stip, sid: str, st: dict) -> None:
    """Rewrite the pull request's description with the last check. What GitHub refuses, the next run sends again."""
    ev, proven, path = (st.get("evidence") or [None])[-1], bool(st.get("proven")), s.state_dir / sid / "PR.md"
    if other_branch(st):  # the description is written from the spec's files
        return
    path.write_text(pr_body(s, sid, st, ev, proven))
    write_notes(s, sid, st, ev, proven)
    for wait_s in GH_TRIES:
        time.sleep(wait_s)
        p = run(["gh", "pr", "edit", st["pr"], "--body-file", str(path)], s.root, timeout=GH_TIMEOUT)
        if p.code == 0:
            st["criteria_check"].pop("untold")
            s.save(sid, st, "pull request description updated")
            return
    st["pr_error"] = tail(p.err.strip(), 500)
    save_once(s, sid, st, "pull request description not updated")
    say(f"{sid}: GitHub did not take the new description of its pull request: the next run sends it again")



def cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def pr_notes(s: Stip, sid: str, st: dict, ev: dict | None, proven: bool) -> str:
    """The engine's own notes on a spec: its evidence, the decisions made without the human,
    the fresh review, the try kit, the cost and the contract. They stay in the state."""
    wt = Path(st["worktree"])
    spec = s.spec_json(sid, wt)
    contract = (wt / ".stip" / "specs" / sid / "contract.md").read_text()
    out = [f"# {sid}: {st.get('title', sid)}", "", f"PR: {st.get('pr_title') or pr_title(spec, sid, st.get('title', ''))}", ""]
    if not proven:
        out += [f"> **NOT PROVEN**: {st.get('unproven_reason', 'the checks fail')}. The evidence below shows what fails.", ""]
    corrected = [h["event"] for h in st.get("history", []) if str(h.get("event", "")).startswith(SETTINGS_TAKEN)
                 and str(h.get("at", "")) >= str(st.get("approved_at", ""))]
    if corrected:
        out += ["> **Corrected since the approval**: "
                + ", ".join(dict.fromkeys(x for e in corrected for x in e.removeprefix(SETTINGS_TAKEN).split(", "))) + ".", ""]
    limit = int(s.cfg["max_diff_lines"])
    if st.get("diff_lines", 0) > limit:
        out += [f"> **Large diff**: {st['diff_lines']} changed lines outside the contract, over the {limit} target.", ""]
    out += ["## Evidence (run by the engine on this commit)", ""]
    if ev:
        acc = ev["acceptance"]
        out += [f"- Commit: `{ev['head'][:10]}`", f"- `{acc['cmd']}` → exit **{acc['code']}**"]
        if ev["check"]:
            out.append(f"- `{ev['check']['cmd']}` → exit **{ev['check']['code']}**")
        if acc.get("where") == "sandbox":
            out.append("- Run in a burner sandbox (`burner exec`), on a copy of the worktree, not on the host")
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
    if check_section(st):
        out += ["", *check_section(st)[:-1]]
    fix = (st.get("ci") or {}).get("last_fix") or {}
    if fix:
        frv = fix.get("review") or {}
        out += ["", "## CI fix", "", f"Attempt {fix.get('attempt', '?')}: "
                + ("pushed" if fix.get("kept") else f"undone: {fix.get('why', 'no reason kept')}") + "."]
        if frv:
            out.append(f"Review of the fix: **{frv.get('verdict', 'none')}**.")
        out += [f"- [{f.get('severity', '?')}] `{f.get('where', '?')}`: {cell(f.get('problem', ''))}"
                for f in frv.get("findings", [])]
    if st.get("qa"):
        out += ["", "## QA", ""] + [f"- {qa_note(q)}" for q in st["qa"] if isinstance(q, dict)]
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


def notes_path(s: Stip, sid: str) -> Path:
    return s.state_dir / sid / "notes.md"


def write_notes(s: Stip, sid: str, st: dict, ev: dict | None, proven: bool) -> None:
    """Keep the engine's notes next to the spec's state. They are a record, never a gate:
    notes that cannot be written are reported, kept in the state as `notes_error` and in
    the history, and the spec goes on. The caller saves the state."""
    try:
        path = notes_path(s, sid)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(pr_notes(s, sid, st, ev, proven))
        st.pop("notes_error", None)
    except (OSError, StipError, KeyError, ValueError, TypeError, AttributeError) as e:
        st["notes_error"] = tail(str(e), 500)
        st.setdefault("history", []).append({"at": now(), "event": f"notes not written: {tail(str(e), 200)}"})
        print(f"stip: notes of {sid} not written: {e}", file=sys.stderr)


def stacked_on(s: Stip, st: dict) -> str:
    """What the PR is stacked on: `#<n>` of the PR of the spec below, its branch when that
    PR is local, or "" when the PR is based on the base branch."""
    base = str(st.get("base") or "")
    if not base.startswith("bot/"):
        return ""
    n = pr_number(s.load(base[len("bot/"):], must=False).get("pr"))
    return f"#{n}" if n else f"`{base}`"


def pr_body(s: Stip, sid: str, st: dict, ev: dict | None, proven: bool) -> str:
    """The PR's public description, for a reviewer who does not use Stip: why, what changes,
    how to test and the risk, in the contract's and the spec's own words."""
    wt = Path(st["worktree"])
    spec = s.spec_json(sid, wt)
    contract = (wt / ".stip" / "specs" / sid / "contract.md").read_text()
    out = []
    if not proven:
        out += [f"> **NOT PROVEN**: {st.get('unproven_reason', 'the checks fail')}.", ""]
        if check_record(st).get("opened_anyway"):
            out += [f"Opened anyway by the tech lead: {check_record(st)['opened_anyway']}", ""]
    if docs_not_changed(ev):
        out += [f"> **Docs not changed**: {', '.join(docs_not_changed(ev))}.", ""]
    for heading, text in (("Why", contract_section(contract, "Why")),
                          ("What changes", contract_section(contract, "Scope")),
                          ("Breaking change", str(spec.get("breaking") or "").strip())):
        if text:
            out += [f"## {heading}", "", text, ""]
    out += ["## How to test", ""]
    t = spec.get("try") if isinstance(spec.get("try"), dict) else {}
    command = str(t.get("command") or "").strip()
    scenarios = t.get("scenarios") if isinstance(t.get("scenarios"), list) else []
    if command:
        out += ["Run:", "", *code_block(command), ""]
    if scenarios:
        out += ["Check each scenario:", "", *[f"{i}. {sc}" for i, sc in enumerate(scenarios, 1)], ""]
    acc_cmd = (ev or {}).get("acceptance", {}).get("cmd") or s.acceptance_cmd(spec, wt / "tests" / "acceptance" / sid, wt)
    out += ["Acceptance tests:", "", *code_block(acc_cmd), ""]
    out += check_section(st)
    risk, risks = str(spec.get("risk") or "").strip(), contract_section(contract, "Risks and rollback")
    if risk or risks:
        out += ["## Risk", ""] + ([f"Risk: {risk}.", ""] if risk else []) + ([risks, ""] if risks else [])
    out += ["---", f"Spec: .stip/specs/{sid}/contract.md"]
    below = stacked_on(s, st)
    if below:
        out.append(f"Stacked on {below}")
    body = "\n".join(out) + "\n"
    return without_paths(s, st, body) if st.get("criteria_check") else body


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
    s.catch_up(sid, st)  # a rejected build is not pushed
    wt = Path(st["worktree"])
    st["pr_title"] = title = pr_title(s.spec_json(sid, wt), sid, st.get("title", ""))
    body = pr_body(s, sid, st, ev, proven)
    out_dir = s.state_dir / sid
    out_dir.mkdir(exist_ok=True)
    (out_dir / "PR.md").write_text(body)
    write_notes(s, sid, st, ev, proven)
    url = None
    if on_github(s):
        p = run(["git", "push", "-q", "-u", "origin", st["branch"]], wt)
        if p.code == 0:
            q = run(["gh", "pr", "create", "--draft", "--base", st["base"], "--head", st["branch"],
                     "--title", title, "--body-file", str(out_dir / "PR.md")], wt)
            if q.code == 0:
                url = q.out.strip().splitlines()[-1]
            else:
                st["pr_error"] = tail(q.err.strip(), 500)
        else:
            st["pr_error"] = tail(p.err.strip(), 500)
    st["pr"] = url or str((out_dir / "PR.md").relative_to(s.root))
    if url and check_record(st).get("opened_anyway"):
        st["ci"] = {"state": "pending"}  # no run is there to follow it: the next one reads it
    st["proven"] = proven
    st["status"] = "pr"
    st["finished_at"] = now()
    try:
        s.save(sid, st, "draft pr")
    except TakenOver as e:  # a rejected build is closed and kept by its pull request: the state must name it
        s.leave(sid, f"draft pr opened just before the spec was {e}", lambda late: late.update(pr=st["pr"], pr_title=title))
        raise
    say(f"{sid}: draft PR {st['pr']}{'' if proven else ' (NOT PROVEN)'}")


# ---------- the PR's CI ---------------------------------------------------------------
# After the draft PR, the spec's worker follows its checks on GitHub: it waits
# for them, reruns a red one once, then has a builder fix it within the spec's
# budget. A job GitHub never gave a machine has no verdict: its run is rerun
# until it gets one. Only `gh pr checks`, `gh run rerun`, `gh run view` and
# `gh api repos/<owner>/<repo>/actions/jobs/<job>` are used.

CI_FIELDS = "name,state,bucket,link,workflow"  # only name, bucket and link are relied on
CI_RED = {"fail", "cancel"}
CI_GRACE_S = 120  # how long a PR may show no check at all before the engine concludes it has no CI
CI_LOG_TAIL = 6000  # characters of each failed run's log that go into the fix prompt
CI_LOG_RUNS = 3
GH_TIMEOUT = 120
GH_TRIES = (0, 1, 3)  # seconds before each try of a question asked once per run
RUN_ID = re.compile(r"/actions/runs/(\d+)(?:/|$)")
JOB_LINK = re.compile(r"//[^/]+/([\w.-]+)/([\w.-]+)/actions/runs/\d+/job/(\d+)")

CI_SITUATION = """This spec is built and its draft PR is open ({pr}), but the PR's CI is red. This is attempt {n} of {max}: a CI fix counts in the spec's budget.

Failed checks:
{checks}

The end of their failed logs:
```
{logs}
```
{note}
Find the cause and fix it in the files this spec owns and its docs, and keep the acceptance tests passing. The engine undoes every other change (.github/, linter settings, the contract, the acceptance tests, files of other specs), so a fix there is lost. {hand_over}
When no change to the spec's files can fix the failure (the check fails on something that is not this spec's code: a commit message, a missing secret, a broken runner, another spec's file), park: say what fails, why the code cannot fix it, and what the tech lead should do."""

CI_REVIEW_PROMPT = """You are a fresh reviewer: you did not write this code. The spec below already has an open PR, and its CI was red. A builder made one fix to turn it green. Read the diff of that fix alone, then report the real problems.

Spec: {sid} ({title})
Worktree: {wt}
Failed checks the fix answers: {checks}

Contract:
{contract}

Diff of the CI fix alone ({lines} changed lines), not of the whole PR:
```diff
{diff}
```

You may read files in the worktree for context. Do not change any file.
Look for a fix that silences or weakens the check instead of fixing its cause, behaviour that breaks a criterion, unhandled failure paths, security holes, and data loss. Give file:line evidence, worst first, with at most five style nits.

End your reply with this JSON object, alone on the last lines:
{{"verdict": "ok" or "changes", "findings": [{{"where": "file:line", "problem": "what is wrong and why", "severity": "high, medium, low or nit"}}]}}
"""


def ci_counts(ci: dict, check: dict) -> bool:
    """A check counts when the base branch requires it, or when the branch requires none."""
    return bool(check.get("required")) or ci.get("counted") == "all"


def ci_failed(ci: dict) -> list[str]:
    """The names of the counted checks that are red."""
    return [str(c.get("name")) for c in ci.get("checks") or [] if c.get("bucket") in CI_RED and ci_counts(ci, c)]


def fix_waits(ci: dict) -> str:
    """Why the fix of a red CI has not reached the PR, or why the check after it was not made, or ''."""
    held, blocked = ci.get("paused_fix"), ci.get("blocked")
    if blocked and blocked["role"] == "checker":
        return "the check of its criteria waits: the checker could not start"
    if ci.get("waits") and ci.get("state") != "fail":
        return f"the check of its criteria waits: {ci['waits']}"
    because = f": the {blocked['role']} could not start" if blocked else ""
    if ci.get("waits"):
        return f"its fix waits: {ci['waits']}"
    if held:
        return "a reviewed fix waits for its push" if held.get("review") else f"a tested fix waits for its review{because}"
    return f"its fix waits{because}" if blocked else ""


def ci_label(st: dict) -> str:
    ci = st.get("ci") or {}
    red, waits = ci_failed(ci), fix_waits(ci)
    return (f"CI {ci_state(st)}" + (f": {', '.join(red)}" if ci_state(st) == "fail" and red else "")
            + (f" ({waits})" if waits else ""))


def never_started(s: Stip, link: str) -> bool:
    """True when the job a check's link names ended without a machine: GitHub
    says it is completed, with no runner name and no step. False when the link
    names no job, or when GitHub's answer cannot be read: the check stays red."""
    m = JOB_LINK.search(link)
    if not m:
        return False
    r = run(["gh", "api", f"repos/{m.group(1)}/{m.group(2)}/actions/jobs/{m.group(3)}"], s.root, timeout=GH_TIMEOUT)
    try:
        job = json.loads(r.out) if r.code == 0 else None
    except ValueError:
        return False
    return (isinstance(job, dict) and job.get("status") == "completed"
            and "runner_name" in job and not job["runner_name"] and job.get("steps") == [])


def no_machine_only(ci: dict) -> bool:
    """True when the counted checks wait for nothing but a machine: none runs, none is really red."""
    waiting = ci.get("no_machine") or []
    return bool(waiting) and not any(
        ci_counts(ci, c) and (c["bucket"] in CI_RED or (c["bucket"] == "pending" and c["name"] not in waiting))
        for c in ci["checks"])


def ci_open(st: dict) -> bool:
    """A PR whose CI a run still has to read: pending, or red (a fix needs budget, a read does not). Also one whose
    criteria have to be checked after a CI fix, or whose description does not say yet what that check found."""
    return (st.get("status") == "pr" and str(st.get("pr", "")).startswith("http")
            and (ci_state(st) in {"pending", "fail"} or check_due(st) or bool(check_record(st).get("untold"))))


def gh_checks(s: Stip, pr: str, required: bool) -> tuple[list[dict] | None, str]:
    """(checks, "") from `gh pr checks --json`, or (None, what gh said). gh exits
    non-zero while checks fail or are pending, so only its stdout decides."""
    r = run(["gh", "pr", "checks", pr, *(["--required"] if required else []), "--json", CI_FIELDS],
            s.root, timeout=GH_TIMEOUT)
    try:
        data = json.loads(r.out)
    except ValueError:
        data = None
    if not isinstance(data, list):
        return None, (r.err or r.out).strip() or f"gh pr checks printed nothing (exit {r.code})"
    return [c for c in data if isinstance(c, dict) and c.get("name")], ""


def merge_checks(listed: list[dict], required: set[str]) -> tuple[list[dict], list[str]]:
    """One entry per check name (the same job can run for a push and for a
    pull_request event): the worst result wins, red before pending before the
    rest. Also the GitHub Actions run ids of every red entry that counts."""
    rank = lambda c: 0 if c.get("bucket") in CI_RED else 1 if c.get("bucket") == "pending" else 2
    merged: dict[str, dict] = {}
    runs: list[str] = []
    for c in listed:
        name = str(c["name"])
        if name not in merged or rank(c) < rank(merged[name]):
            merged[name] = c
        m = RUN_ID.search(str(c.get("link") or ""))
        if m and c.get("bucket") in CI_RED and (not required or name in required) and m.group(1) not in runs:
            runs.append(m.group(1))
    checks = [{"name": name, "bucket": str(c.get("bucket") or ""), "required": name in required,
               "link": str(c.get("link") or "")} for name, c in merged.items()]
    return checks, runs


def read_ci(s: Stip, pr: str) -> dict | str:
    """The PR's checks now: {"checks", "counted", "red_runs", "no_machine", "no_machine_runs"},
    or what gh said when it could not be read. A counted red check whose job never
    started is `pending` and named in `no_machine`; `no_machine_runs` are the runs
    of such jobs that are over, so that GitHub accepts to rerun them."""
    listed, err = gh_checks(s, pr, required=False)
    if listed is None:
        if "no checks reported" not in err.lower():
            return err
        listed = []
    if not listed:
        return {"checks": [], "counted": "all", "red_runs": [], "no_machine": [], "no_machine_runs": []}
    needed, err = gh_checks(s, pr, required=True)
    if needed is None and "no required checks" not in err.lower():
        return err
    required = {str(c["name"]) for c in needed or []}
    asked: dict[str, bool] = {}  # link -> its job never started; each job is read once per reading
    for c in listed:
        link = str(c.get("link") or "")
        if c.get("bucket") in CI_RED and (not required or str(c["name"]) in required):
            if link not in asked:
                asked[link] = never_started(s, link)
            if asked[link]:
                c["bucket"] = "pending"  # no verdict yet: it is not red
    idle = [link for link, never in asked.items() if never]
    busy = {m.group(1) for c in listed if c.get("bucket") == "pending" and c.get("link") not in idle
            and (m := RUN_ID.search(str(c.get("link") or "")))}
    checks, runs = merge_checks(listed, required)
    return {"checks": checks, "counted": "required" if required else "all", "red_runs": runs,
            "no_machine": [c["name"] for c in checks if c["link"] in idle],
            "no_machine_runs": [i for i in dict.fromkeys(RUN_ID.search(link).group(1) for link in idle) if i not in busy]}


def checks_state(ci: dict) -> str:
    """`pending` while a counted check runs, then `fail` when one is really red. A CI
    whose only open checks wait for a machine is `pending` too: it has no verdict."""
    counted = [c for c in ci["checks"] if ci_counts(ci, c)]
    waiting = ci.get("no_machine") or []
    if any(c["bucket"] == "pending" and c["name"] not in waiting for c in counted):
        return "pending"
    if any(c["bucket"] in CI_RED for c in counted):
        return "fail"
    return "pending" if waiting else "pass"


def wait_ci(s: Stip, sid: str, st: dict) -> str | None:
    """Read the PR's checks every `ci_poll_s` until no counted check runs
    or `ci_wait_s` runs out. Returns the state, or None when gh never answered.
    `pending` comes back at once when the checks only wait for a machine."""
    ci = st["ci"]
    poll, limit = max(0.05, float(s.cfg["ci_poll_s"])), float(s.cfg["ci_wait_s"])
    grace = min(CI_GRACE_S, limit)
    start, answered = time.time(), False
    while True:
        got = read_ci(s, st["pr"])
        waited = time.time() - start
        seen = lambda: json.dumps([ci.get("state"), ci.get("checks"), ci.get("error"), ci.get("no_machine")], sort_keys=True)
        before = seen()
        if isinstance(got, str):
            ci["error"] = tail(got, 500)
        else:
            answered = True
            ci.pop("error", None)
            passed_at = ci.get("at") if ci.get("state") == "pass" else None
            ci.update(got, at=now())
            # a PR just opened or pushed shows no check for a moment; one that still shows none has no CI
            ci["state"] = checks_state(ci) if ci["checks"] else ("pending" if waited < grace else "none")
            if passed_at and ci["state"] == "pass":
                ci["at"] = passed_at  # still green: `at` stays the time it was first seen passing (time.total)
        if seen() != before:
            idle = ci.get("no_machine") if ci["state"] == "pending" else None
            label = ci_label(st) + (f": no machine for {', '.join(idle)}" if idle else "")
            s.save(sid, st, label if not ci.get("error") else f"ci not read: {ci['error'].splitlines()[0][:120]}")
        else:
            s.write(sid, st)  # only the time of the reading moved: no event
        if answered and (ci["state"] != "pending" or no_machine_only(ci)):
            return ci["state"]
        if waited >= limit or (not answered and waited >= grace):
            say(f"{sid}: {'CI still pending' if answered else 'CI not read: ' + ci.get('error', '')[:200]}"
                f" after {waited:.0f}s: a later run reads it again")
            return ci["state"] if answered else None
        time.sleep(min(poll, max(0.05, limit - waited)))


def follow_ci(s: Stip, sid: str, st: dict) -> None:
    """Follow the CI of the spec's PR: wait, rerun a red check once per pushed
    commit, then fix it with a builder while the spec has budget left and the
    daily budget is not spent. A job GitHub never gave a machine is rerun too, at
    most `ci_no_machine_reruns` times per spec in one `run`: that costs no free
    rerun, no attempt, no builder."""
    ci = st.setdefault("ci", {})
    for key, default in (("state", "pending"), ("checks", []), ("reruns", 0), ("fixes", 0), ("at", None),
                         ("no_machine", [])):
        ci.setdefault(key, default)
    ci.pop("waits", None)
    ci.pop("blocked", None)
    note = ci.get("note", "")  # why the last fix was undone, when no builder has been told yet
    wt, poll = Path(st["worktree"]), max(0.05, float(s.cfg["ci_poll_s"]))
    stale_since = refused_since = None
    while True:
        state = wait_ci(s, sid, st)
        idle = state == "pending" and no_machine_only(ci)
        if state != "fail" and not idle:
            if state in {"pass", "none"}:
                drop_held_fix(s, sid, st, "the CI passed without it")
                if [k for k in ("answered", "note") if ci.pop(k, None)]:
                    s.write(sid, st)
                check_after_fix(s, sid, st)
            return
        names = ", ".join(ci["no_machine"] if idle else ci_failed(ci))
        # the commit the CI tested: a later one, committed by hand, may wait on the branch for its push
        head = ref_tip(s, f"refs/remotes/origin/{st['branch']}") or git(wt, "rev-parse", "HEAD")
        held = held_fix(s, sid, st)  # a fix that stopped before its review: only that is left
        if ci_stale(s, ci, head):  # the previous commit's red result: neither a rerun nor a fix answers it
            stale_since = stale_since or time.time()
            if time.time() - stale_since < float(s.cfg["ci_wait_s"]):
                time.sleep(poll)
                continue
            ci["state"] = "pending"
            s.save(sid, st, "ci of the pushed fix not listed yet")
            say(f"{sid}: GitHub still shows the checks of the commit before the fix: a later run reads the CI again")
            return
        stale_since = None
        if idle:  # no verdict to answer: GitHub is asked again
            used = s.no_machine_reruns.get(sid, 0)
            if used >= int(s.cfg["ci_no_machine_reruns"]):
                s.save(sid, st, f"ci still without a machine: {names}")
                say(f"{sid}: GitHub still has no machine for {names}")
                return
            if [i for i in ci.get("no_machine_runs") or []
                    if run(["gh", "run", "rerun", i, "--failed"], s.root, timeout=GH_TIMEOUT).code == 0]:
                s.no_machine_reruns[sid], refused_since = used + 1, None
                s.save(sid, st, f"ci no machine: {names}: rerun {used + 1}")
                say(f"{sid}: GitHub had no machine for {names}: rerun {used + 1}")
            else:  # the run is not over, or GitHub refused: nothing is counted
                refused_since = refused_since or time.time()
                if time.time() - refused_since >= float(s.cfg["ci_wait_s"]):
                    s.save(sid, st, f"ci no machine, not rerun: {names}")
                    say(f"{sid}: GitHub has no machine for {names} and did not rerun it: a later run asks again")
                    return
            time.sleep(poll)  # let GitHub replace the old result before the next reading
            continue
        refused_since = None
        if not held and ci.get("rerun_head") != head:  # the free rerun, before any paid fix
            ci["rerun_head"] = head
            done = [i for i in ci.get("red_runs") or []
                    if run(["gh", "run", "rerun", i, "--failed"], s.root, timeout=GH_TIMEOUT).code == 0]
            if done:
                ci["reruns"] += len(done)
                ci["state"] = "pending"
                s.save(sid, st, f"ci rerun: {names}")
                say(f"{sid}: CI red ({names}): reran {len(done)} run(s) once")
                time.sleep(poll)  # let GitHub replace the old result before the next reading
                continue
        why = sent_back_base({x["id"]: x for x in s.all_states()}, st)
        if not st.get("proven"):
            why = "the PR is not proven, so no CI fix is started"
        elif not why and not budget_left(st):
            why = "the budget is spent"
        if why:
            s.save(sid, st, f"ci red, left to the tech lead: {why}")
            say(f"{sid}: CI red ({names}) and {why}")
            return
        if not (held or {}).get("review") and pause_ci(
                s, sid, st, "the review of the CI fix waits" if held else f"CI red ({names}), its fix waits"):
            return
        busy = worktree_in_use(s, sid, st)
        if busy:
            ci["waits"] = f"someone works in its worktree: {busy}"
            save_once(s, sid, st, "ci fix waits: someone works in its worktree")
            say(f"{sid}: {'the tested CI fix still waits for its review' if held else f'CI red ({names}), its fix waits'}: "
                f"{busy} ({st['worktree']}). Commit or undo it on {st['branch']}, and the next run goes on")
            return
        sweep(s, sid, wt, "before its CI fix")  # what `try` or `check` left there
        outcome, note = ci_fix(s, sid, st, note)
        if outcome in {"parked", "stop"}:
            return
        if outcome == "pushed":
            note = ""
            time.sleep(poll)


def ci_stale(s: Stip, ci: dict, head: str) -> bool:
    """True when a red run, or one without a machine, tested another commit than
    the fix the engine just pushed: GitHub has not replaced the previous commit's
    result yet. Only asked after a pushed fix; a run gh cannot describe is taken as current."""
    if not ((ci.get("last_fix") or {}).get("kept") and ci["last_fix"].get("head") == head):
        return False
    for i in [*(ci.get("red_runs") or []), *(ci.get("no_machine_runs") or [])]:
        r = run(["gh", "run", "view", i, "--json", "headSha"], s.root, timeout=GH_TIMEOUT)
        try:
            sha = json.loads(r.out).get("headSha")
        except (ValueError, AttributeError):
            continue
        if sha and sha != head:
            return True
    return False


def ci_logs(s: Stip, run_ids: list[str]) -> str:
    parts = []
    for i in run_ids[:CI_LOG_RUNS]:
        r = run(["gh", "run", "view", i, "--log-failed"], s.root, timeout=GH_TIMEOUT)
        parts.append(f"$ gh run view {i} --log-failed\n{tail((r.out or r.err).strip(), CI_LOG_TAIL) or '(no log)'}")
    return "\n\n".join(parts) or "(no GitHub Actions log: these checks have no run link)"


def owned_by(patterns: list[str], path: str) -> bool:
    """True when `path` is one of the spec's files or docs: the path itself, a path under a listed folder, or a glob match."""
    for pat in patterns:
        pat = str(pat).strip().removeprefix("./")
        base, flat = pat.rstrip("/"), pat.replace("**/", "")  # `docs/**/*.md` names docs/a.md too
        if base and (path == base or path.startswith(base + "/") or any(fnmatch.fnmatchcase(path, x) for x in (pat, flat))):
            return True
    return False


def drop_outside(s: Stip, sid: str, st: dict, before: str) -> list[str]:
    """Undo what a CI fix changed outside the spec's `files` and `docs`, and
    return those paths. The fix is rewritten as one commit, so a change to
    .github/ never reaches the PR, not even in its history. A spec that lists
    no files claims the whole repository, as it does for the schedule."""
    wt = Path(st["worktree"])
    spec = s.spec_json(sid, wt)
    if not spec.get("files"):
        return []
    owned = list(spec.get("files") or []) + list(spec.get("docs") or [])
    changed = git(wt, "-c", "core.quotepath=false", "diff", "--name-only", "--no-renames", before, "HEAD").splitlines()
    outside = [p for p in changed if p and not owned_by(owned, p)]
    if not outside:
        return []
    subjects = git(wt, "log", "--reverse", "--format=- %s", f"{before}..HEAD")
    keep_swept(s, sid, wt, "after its CI fix")  # what is undone below stays there
    git(wt, "reset", "-q", "--soft", before)
    for rel in outside:
        if run(["git", "cat-file", "-e", f"{before}:{rel}"], wt).code == 0:
            git(wt, "checkout", "-q", before, "--", rel)
        else:
            git(wt, "rm", "-q", "-f", "--cached", "--", rel)
            if (wt / rel).is_symlink() or not (wt / rel).is_dir():  # a folder is a git repository: it stays, in no commit
                (wt / rel).unlink(missing_ok=True)
    if git(wt, "diff", "--cached", "--name-only"):
        git(wt, "commit", "-q", "-m", f"fix({sid}): CI fix, kept to the spec's files\n\n{subjects}")
    return outside


def review_fix(s: Stip, sid: str, st: dict, before: str, head: str, names: str) -> dict:
    """A fresh reviewer reads the diff of the CI fix alone, up to the commit that was checked.
    When it could not start there is no review: only `blocked`, with its message."""
    wt = Path(st["worktree"])
    diff = git(wt, "diff", before, head)
    stat = git(wt, "diff", "--numstat", before, head).splitlines()
    lines = sum(int(x) for row in stat for x in row.split("\t")[:2] if x.isdigit())
    prompt = CI_REVIEW_PROMPT.format(sid=sid, title=st.get("title", sid), wt=wt, checks=names, lines=lines,
                                     contract=s.contract_text(sid, st), diff=tail(diff, DIFF_LIMIT))
    say(f"{sid}: fresh review of the CI fix ({lines} changed lines)")
    res = s.agent("reviewer", prompt, wt, sid, "ci-review")
    charge(st, res)
    sweep(s, sid, wt, "after the review of its CI fix")
    if res["blocked"]:
        return {"blocked": res["blocked"]}
    v = last_json(res["text"], "verdict") or {"verdict": "none", "findings": []}
    findings = [f for f in v.get("findings", []) or [] if isinstance(f, dict)]
    review = {"at": now(), "verdict": str(v.get("verdict")), "findings": findings}
    save_paid(s, sid, st, f"ci fix review {review['verdict']}: {finding_counts(findings)}", "ci fix review",
              lambda late: charge(late, res))
    return review


def save_once(s: Stip, sid: str, st: dict, event: str) -> None:
    """Save the state, with `event` unless it is already the last one: a wait that many runs find is told once."""
    if ((st.get("history") or [{}])[-1]).get("event") != event:
        s.save(sid, st, event)
    else:
        s.write(sid, st)


def pause_ci(s: Stip, sid: str, st: dict, what: str) -> bool:
    """Called before an agent step on an open PR. True when the daily budget is spent: the
    spec stays `pr`, and the next run with budget left reads its CI and goes on from there.
    The pause is recorded once, however many runs find the budget still spent."""
    hit = budget_spent(s)
    if not hit:
        return False
    s.budget_hit = hit
    save_once(s, sid, st, paused_event(hit[1]))
    say(f"{sid}: {what}: the daily budget (${usd(hit[1])}) is spent")
    return True


# A CI fix that stopped before its review (the daily budget is spent, or the reviewer could not
# start) is paid for, green and unreviewed. It
# waits on a private ref, never pushed, and the worktree goes back to the PR's commit: `try`, `qa`
# and `check` run what the PR holds, and a tech lead can work there. `ci.paused_fix` says which
# commit waits and on which one it stands.

def held_ref(sid: str) -> str:
    return f"refs/stip/held/{sid}"


def other_branch(st: dict) -> str:
    """What is checked out in the spec's worktree when it is not the spec's branch, or ''."""
    branch = git(Path(st["worktree"]), "rev-parse", "--abbrev-ref", "HEAD")
    return "" if branch == st["branch"] else f"{'a detached commit' if branch == 'HEAD' else branch} is checked out there"


def worktree_in_use(s: Stip, sid: str, st: dict) -> str:
    """What someone is doing in the spec's worktree, so that the engine leaves it alone, or '': another
    branch is checked out there, a file git tracks has changed, or there is a new one among the spec's
    files and docs. Any other new file (the log of an app someone tried, a report of `check`) holds
    nothing back: it is swept."""
    wt, elsewhere = Path(st["worktree"]), other_branch(st)
    if elsewhere:
        return elsewhere
    spec = s.spec_json(sid, wt)
    owned = [*(spec.get("files") or []), *(spec.get("docs") or [])]
    new = git(wt, "ls-files", "-z", "--others", "--exclude-standard").split("\0")
    n = len(git(wt, "diff", "--name-only", "--ignore-submodules=dirty", "HEAD").splitlines())
    n += sum(owned_by(owned, x) for x in new if x and not x.endswith("/"))  # a folder here is a repository of its own
    return f"{n} uncommitted change(s) there" if n else ""


def held_fix(s: Stip, sid: str, st: dict) -> dict | None:
    """The CI fix that waits for its review. It lasts while its branch stays on the PR's commit, or
    while someone works in the worktree. Once they committed there, the fix no longer fits: it is
    dropped, and the CI is followed as for any other commit."""
    held = (st.get("ci") or {}).get("paused_fix")
    if held and not worktree_in_use(s, sid, st) and git(Path(st["worktree"]), "rev-parse", "HEAD") != held["from"]:
        drop_held_fix(s, sid, st, "the branch moved since the pause")
        return None
    return held


def release_held_fix(s: Stip, sid: str, st: dict) -> dict | None:
    """End the hold, if there is one, and return it. The worktree is not touched. The ref goes in any
    case: a spec rejected just as its fix was put aside leaves one that no state names."""
    held = (st.get("ci") or {}).pop("paused_fix", None)
    git(s.root, "update-ref", "-d", held_ref(sid), check=False)
    return held


def drop_held_fix(s: Stip, sid: str, st: dict, why: str) -> None:
    """Give up the fix that waited for its review, if there is one, and say why."""
    held = release_held_fix(s, sid, st)
    if not held:
        return
    st["ci"]["last_fix"] = {"at": now(), "attempt": held["attempt"], "kept": False, "head": held["head"], "why": why}
    write_notes(s, sid, st, (st.get("evidence") or [None])[-1], bool(st.get("proven")))
    s.save(sid, st, f"ci fix dropped: {why}")
    say(f"{sid}: CI fix dropped ({held['head'][:10]}): {why}")


def ci_fix(s: Stip, sid: str, st: dict, note: str) -> tuple[str, str]:
    """One builder attempt at the red CI. Returns (outcome, why): `pushed`,
    `undone` (with the reason, for the next attempt), `parked`, or `stop`
    when the fix could not be pushed, when its builder could not start, or when it
    waits for its review: the daily budget is spent, or the reviewer could not start. A fix that waited that way is taken up again at its checks: the
    caller made sure that nobody works in the worktree (`worktree_in_use`).
    It stays held until it is pushed or undone: a run that stops before that,
    or a sandbox that cannot run the checks, does not lose it."""
    ci, wt = st["ci"], Path(st["worktree"])
    red = [c for c in ci["checks"] if c["bucket"] in CI_RED and ci_counts(ci, c)]
    names = ", ".join(c["name"] for c in red)
    held = ci.get("paused_fix")
    if held:
        before, n, outside = held["from"], held["attempt"], list(held.get("outside") or [])
        st["status"], ci["fix_from"] = "building", before  # interrupted, it restarts from this commit too
        s.save(sid, st, f"ci fix, attempt {n}: continued at its review")
        git(wt, "reset", "-q", "--keep", held["head"])
        say(f"{sid}: CI red ({names}): the fix of attempt {n} goes to its review")
    else:
        before = git(wt, "rev-parse", "HEAD")
        st["attempts"] += 1
        n = st["attempts"]
        st["status"], ci["fix_from"] = "building", before  # an interrupted fix restarts from this commit
        s.save(sid, st, f"ci fix, attempt {n}: {names}")
        say(f"{sid}: CI red ({names}): fix, attempt {n}/{st['max_attempts']}")
        extra = ""
        answers = [x["text"] for x in st.get("answers", [])] if ci.get("answered") else []
        if answers:
            extra += "\nThe tech lead answered the question parked earlier:\n- " + "\n- ".join(answers) + "\n"
        if note:
            extra += f"\nYour last CI fix was undone: {note}\n"
        ci.pop("note", None)  # told now
        unchecked = ci.pop("unchecked", None)
        if unchecked:
            extra += f"\nYour CI fix before that answer was undone, because it could not be checked: {unchecked}\n"
        situation = CI_SITUATION.format(
            pr=st["pr"], n=n, max=st["max_attempts"], logs=ci_logs(s, ci.get("red_runs") or []), note=extra,
            hand_over=(IN_SANDBOX if s.builder_sandbox() else ON_HOST)["fix"],
            checks="\n".join(f"- {c['name']}" + (f" ({c['link']})" if c["link"] else "") for c in red))
        res = s.agent("builder", builder_prompt(s, sid, st, situation), wt, sid, f"ci-fix-{n}")
        if res["blocked"]:
            charge(st, res)
        verdict = {} if res["blocked"] else record_agent(s, sid, st, res, f"ci fix, attempt {n}")
        taken, tampered = other_branch(st), False
        if not taken:
            tampered = restore_contract(s, sid, st)
            tampered = restore_inputs(s, sid, st) or tampered
            commit_leftovers(wt, sid, f"the CI fix, attempt {n}")

    def back(status: str, event: str) -> None:
        sweep(s, sid, wt, f"after its CI fix, attempt {n}", before)
        ci.pop("fix_from", None)
        st["status"] = status
        # the attempt, its cost and its decisions count even when the fix is not kept
        write_notes(s, sid, st, (st.get("evidence") or [None])[-1], bool(st.get("proven")))
        s.save(sid, st, event)

    def undo(why: str) -> tuple[str, str]:
        release_held_fix(s, sid, st)
        ci["last_fix"] = {"at": now(), "attempt": n, "kept": False, "why": why.splitlines()[0]}
        ci["note"] = why  # for the next builder, in this run or in a later one
        back("pr", f"ci fix undone: {why.splitlines()[0]}")
        say(f"{sid}: CI fix undone: {why.splitlines()[0]}")
        return "undone", why

    def wait_for_agent(role: str, why: str) -> tuple[str, str]:
        s.blocked.add(sid)
        ci["blocked"] = blocked_by(s, role, why)
        back("pr", f"paused: {blocked_text(role, why)}")
        say(f"{sid}: {'the CI fix' if role == 'builder' else 'the review of the CI fix'} waits: {blocked_agent(st)}")
        return "stop", ""

    if not held:
        if res["blocked"]:  # this attempt was not made: the next run makes it, with the same prompt
            st["attempts"] -= 1
            ci.update({k: v for k, v in (("unchecked", unchecked), ("note", note)) if v})
            return wait_for_agent("builder", res["blocked"])
        if verdict.get("status") == "park" and not tampered:
            st["question"] = str(verdict.get("question") or "(the builder parked without a question)")
            ci["parked"] = True  # the answer resumes the CI fix, not the build
            back("parked", "parked")  # the PR's branch stays as it was pushed
            say(f"{sid}: parked: {st['question']}")
            return "parked", ""
        if res.get("sandbox_refused"):
            st["question"] = res["sandbox_refused"]
            ci["parked"] = True  # the answer resumes the CI fix, not the build
            back("parked", "parked: burner refused the run")
            say(f"{sid}: parked: {st['question']}")
            return "parked", ""
        if tampered:
            return undo("it changed the locked contract, acceptance tests or project inputs")
        if res.get("sandbox_error"):
            return undo(res["sandbox_error"])
        if taken:  # what is in the worktree now is someone's own, not the fix
            return undo(f"someone works in its worktree: {taken}")
        outside = drop_outside(s, sid, st, before)
        if outside:
            say(f"{sid}: CI fix: undid changes outside the spec's files: {', '.join(outside)}")
    if not git(wt, "diff", "--name-only", before, "HEAD"):
        gone = f" (the engine undid your changes to {', '.join(outside)})" if outside else ""
        return undo(f"it changed nothing in the spec's files{gone}")
    try:
        ok, ev = evaluate(s, sid, st)
    except ChecksNotRun as e:  # no verdict on the fix, and the next one would meet the same sandbox
        st["question"] = str(e)
        if not held:  # undone: the next fix is told, with the answer. A held one keeps waiting
            ci["unchecked"] = e.for_builder()
        ci["parked"] = True  # the answer resumes the CI fix, not the build
        back("parked", f"parked: {SANDBOX_NO_CHECKS}")
        say(f"{sid}: parked: {st['question']}")
        return "parked", ""
    if not ok:
        return undo(f"the engine ran the checks after it and they failed:\n```\n{failure_text(ev)}\n```")
    review = (held or {}).get("review")  # it passed, and GitHub refused the push: only the push is left
    hit = None if review else budget_spent(s)
    if not review and not hit:
        review = review_fix(s, sid, st, before, ev["head"], names)
    if hit or review.get("blocked"):
        # The builder's fix is paid for and green: it is kept aside, unpushed, and a later run
        # has it reviewed before anything reaches the PR.
        git(wt, "update-ref", held_ref(sid), ev["head"])
        ci["paused_fix"] = {"at": now(), "from": before, "head": ev["head"], "attempt": n, "outside": outside}
        if not hit:
            return wait_for_agent("reviewer", review["blocked"])
        s.budget_hit = hit
        back("pr", paused_event(hit[1]))
        say(f"{sid}: the review of the CI fix waits: the daily budget (${usd(hit[1])}) is spent")
        return "stop", ""
    real = [f for f in review["findings"] if str(f.get("severity", "")).lower() in {"high", "medium"}]
    if real:
        listing = "\n".join(f"- [{f.get('severity', '?')}] {f.get('where', '?')}: {f.get('problem', '')}" for f in real)
        return undo(f"a fresh reviewer found {finding_counts(real)} in it:\n{listing}")
    # the commit that was checked and reviewed, and no other: one made by hand meanwhile stays on the local branch
    p = run(["git", "push", "-q", "origin", f"{ev['head']}:refs/heads/{st['branch']}"], wt)
    if p.code != 0:
        ci["error"] = "the CI fix was not pushed: " + tail(p.err.strip(), 400)
        if held:
            ci["paused_fix"]["review"] = review  # it stays held: the next run only pushes it
        back("pr", "ci fix not pushed")
        say(f"{sid}: {ci['error']}")
        return "stop", ""
    release_held_fix(s, sid, st)
    st.setdefault("evidence", []).append(ev)
    ci.pop("fix_from", None)
    ci["fixes"] += 1
    ci["state"] = "pending"
    ci["last_fix"] = {"at": now(), "attempt": n, "kept": True, "head": ev["head"], "review": review,
                      "undone_outside": outside}
    if s.checker() and check_record(st).get("head") and not st["criteria_check"].get("after_fix"):
        st["criteria_check"]["after_fix"] = "due"  # once the CI is green: the verdicts are about another commit
    st["status"] = "pr"
    write_notes(s, sid, st, ev, bool(st.get("proven")))
    s.save(sid, st, f"ci fix pushed, attempt {n}")
    say(f"{sid}: CI fix pushed to {st['branch']}")
    return "pushed", ""


def follow_ci_safely(s: Stip, sid: str, st: dict) -> None:
    """The PR exists: a failure while following its CI leaves the spec `pr`, with the reason under `ci`."""
    try:
        follow_ci(s, sid, st)
    except TakenOver:
        raise
    except Exception as e:  # noqa: BLE001 - a failed CI follow must not stop the night
        ci = st.setdefault("ci", {})
        before = ci.pop("fix_from", None)
        if before:  # a fix was under way: drop it, the PR's branch is unchanged
            with contextlib.suppress(StipError, OSError):
                sweep(s, sid, Path(st["worktree"]), "after a CI fix that failed", before)
        ci["error"] = f"{type(e).__name__}: {e}"
        if st.get("status") == "building":
            st["status"] = "pr"
        s.save(sid, st, "ci error")
        say(f"{sid}: CI not followed: {ci['error']}")


def resume_ci(s: Stip, sid: str, st: dict) -> None:
    """Back to the CI of an open PR, after an answer to a parked CI fix or an interrupted run."""
    ci, wt = st["ci"], Path(st["worktree"])
    before = ci.pop("fix_from", None)
    if before:
        sweep(s, sid, wt, "after a CI fix that was interrupted", before)
    if ci.pop("parked", False):
        ci["answered"] = True  # for every fix until the CI passes, in this run or a later one: nothing may read it before
    st["status"] = "pr"
    s.save(sid, st, "ci followed again")
    follow_ci_safely(s, sid, st)


def let_go(sid: str, status: object) -> None:
    say(f"{sid}: {status} by the tech lead: this run lets it go")


def safe_ci(s: Stip, sid: str) -> None:
    """The CI of a PR an earlier run opened. Runs in a worker thread."""
    try:
        with s.hold(sid, "pr"):
            follow_ci_safely(s, sid, s.load(sid))
    except TakenOver as e:
        let_go(sid, e)
    except Exception as e:  # noqa: BLE001
        say(f"{sid}: CI not followed: {e}")


def safe_build(s: Stip, sid: str) -> None:
    try:
        with s.hold(sid, "building"):
            try:
                build_spec(s, sid)
            except TakenOver:
                raise
            except Exception as e:  # noqa: BLE001 - a failed spec must not stop the night
                st = s.load(sid)
                st["status"] = "error"
                st["error"] = f"{type(e).__name__}: {e}"
                s.save(sid, st, "error")
                say(f"{sid}: error: {e}")
    except TakenOver as e:
        let_go(sid, e)
    except Exception as e:  # noqa: BLE001 - nor one whose state cannot be read or written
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


def standing(s: Stip) -> tuple:
    """Where every spec stands: its status and its approval. A spec that could not start (its draft
    changed, another spec is built on its old build) is worth another try once this changes."""
    return tuple((st["id"], st.get("status"), approval(st)) for st in s.all_states())


def hold_changed_inputs(s: Stip, only: list[str] | None = None) -> None:
    """An approved spec whose cited text changed on the base waits for the tech lead."""
    for st in s.all_states():
        if st.get("status") != "approved" or (only and st["id"] not in only):
            continue
        stale = s.stale_inputs(st)
        if not stale:
            continue
        try:
            with s.hold(st["id"], "approved", st):
                st["status"], st["changed_inputs"] = "changed", stale
                s.save(st["id"], st, "cited text changed since approval: " + ", ".join(stale))
        except TakenOver:  # rejected or approved again since it was read
            continue
        say(f"{st['id']}: {changed_note(stale, s.base)}")


def cmd_run(s: Stip, a) -> None:
    budget = daily_budget(s)  # refused before anything starts when it is not a number: it would cap nothing
    if s.checker() and s.cfg.get("builder_sandbox"):
        raise StipError("agents.checker and builder_sandbox in .stip/config.json do not go together: the checker would run on this "
                        "machine the code that the sandbox keeps away from it. Remove one of them.")
    s.asks_github = True
    if a.dry_run:
        ready, waiting = schedule(s, only=a.only)
        print("Ready now: " + (", ".join(ready) or "none"))
        for sid, why in waiting.items():
            print(f"- {sid}: {why}")
        if budget is not None:
            print(f"Daily budget: ${usd(spent_today(s))} of ${usd(budget)} spent today")
        return
    if s.builder_sandbox() and not shutil.which("burner"):
        raise StipError(BUILDER_SANDBOX_NO_BURNER)  # before anything starts: a builder never falls back to the host
    retry, wait_left = max(0.05, float(s.cfg["limit_retry_s"])), 3600 * float(s.cfg["limit_wait_hours"])
    lock = take_lock(s)
    s.run_id = f"{time.strftime('%Y%m%dT%H%M%S')}-{os.urandom(3).hex()}"
    s.emit("run", status="start")
    try:
        for st in s.all_states():  # this run owns the specs: anything still building was interrupted
            if st["status"] == "building":
                with contextlib.suppress(TakenOver), s.hold(st["id"], "building", st):
                    wt = Path(st["worktree"])
                    with contextlib.suppress(StipError, OSError):  # left there, the spec waits: see resume_in_use
                        # it had just gone on from a pause: what is on its branch, uncommitted, is that step's
                        if (st.get("paused") or {}).get("stage") in {"review", "qa", "check"} and not other_branch(st):
                            sweep(s, st["id"], wt, "after the interrupted run")
                        elif st.get("paused") and not other_branch(st):  # a builder was at work
                            commit_leftovers(wt, st["id"], "the interrupted run")
                    st["status"] = "resume"
                    s.save(st["id"], st, "previous run interrupted")
        say(f"stip run: up to {s.max_parallel} specs in parallel")
        running: dict[str, object] = {}
        beat_path, stop = s.state_dir / "run.beat", threading.Event()
        beat = {"pid": os.getpid(), "started": now(), "beat": now(), "running": [], "ended": None, "waits": "", "merges_as": None}

        def heartbeat() -> None:
            while not stop.is_set():
                beat.update(beat=now(), running=sorted(running))
                write_json(beat_path, beat)
                stop.wait(BEAT_SECONDS)

        beater = threading.Thread(target=heartbeat, daemon=True)
        beater.start()
        with ThreadPoolExecutor(max_workers=s.max_parallel) as pool:
            for st in s.all_states():  # the CI of the PRs an earlier run left pending or red
                if ci_open(st) and not (a.only and st["id"] not in a.only):
                    say(f"{st['id']}: reading the CI of {st['pr']}")
                    running[st["id"]] = pool.submit(safe_ci, s, st["id"])
            # could not start: they do not keep the others waiting. Tried again once any spec moved
            refused: dict[str, tuple] = {}  # spec -> where the specs stood just before it was refused
            told: dict[str, str] = {}  # spec -> the refusal already printed
            far: set[str] = set()  # the limits already said to end later than this run waits
            again_at = 0.0  # when the agents the plan's limit stopped are started again, 0 while there is none
            while True:
                for st in s.all_states():  # sent back or approved again since its agent could not start: nothing holds it
                    if st["id"] in s.blocked and st["id"] not in running and not what_blocked(st):
                        s.blocked.discard(st["id"])
                limited = limited_specs(s)
                if again_at and (not limited or time.time() >= again_at):
                    for sid in [x for x in limited if x not in running]:
                        limited.pop(sid)
                        s.blocked.discard(sid)
                        if ci_open(s.load(sid)):  # the others go through the schedule
                            running[sid] = pool.submit(safe_ci, s, sid)
                    wait_left += max(0.0, again_at - time.time())  # sent back meanwhile: what was not waited is left
                    again_at, beat["waits"] = 0.0, ""
                if limited and not again_at and wait_left > 0:
                    left = {b["text"]: limit_wait(b["text"]) for b in limited.values()}
                    said, seconds = min(((x, min(retry, wait_left) if n is None else n) for x, n in left.items()), key=lambda x: x[1])
                    if seconds <= wait_left:
                        again_at, wait_left = time.time() + seconds, wait_left - seconds
                        clock = time.strftime("%H:%M", time.localtime(again_at))
                        beat["waits"] = f"waits for the plan's limit until {clock}"
                        say(f"the plan's limit is reached ({said}): trying again at {clock}")
                    elif said not in far:  # another agent may still meet a nearer one, on another plan
                        far.add(said)
                        say(f"the plan's limit is reached ({said}): later than this run waits (limit_wait_hours), the next run goes on")
                hold_changed_inputs(s, a.only)
                stand = standing(s)
                refused = {sid: seen for sid, seen in refused.items() if seen == stand}
                ready, _ = schedule(s, set(running), set(refused) | s.blocked, a.only)
                beat["merges_as"] = s.method
                if any(b["role"] == "builder" for b in limited.values()):
                    ready = []  # the next builder would meet the same limit
                again = False
                for sid in ready:
                    if budget_spent(s):  # spent since the schedule was read: the spec stays as it is
                        break
                    try:
                        start_spec(s, sid)
                    except TakenOver as e:
                        let_go(sid, e)
                        again = True
                        continue
                    except (StipError, OSError) as e:
                        why = str(e) if str(e).startswith(f"{sid}:") else f"{sid}: not started: {e}"
                        if told.get(sid) != why:
                            say(why)
                        told[sid], refused[sid], again = why, stand, True
                        continue
                    say(f"{sid}: started")
                    running[sid] = pool.submit(safe_build, s, sid)
                if again:
                    continue  # schedule once more without them, or with them when a spec moved meanwhile
                if not running and not again_at:
                    break
                # a CI wait can last hours: meanwhile a day may start, or a spec be approved or answered
                pause_s = max(1.0, float(s.cfg["ci_poll_s"]))
                if again_at:
                    pause_s = min(pause_s, max(0.0, again_at - time.time()))
                if not running:
                    time.sleep(pause_s)
                    continue
                done, _ = wait(list(running.values()), timeout=pause_s, return_when=FIRST_COMPLETED)
                for sid in [k for k, f in running.items() if f in done]:
                    running.pop(sid)
        stop.set()
        beater.join()  # two writers of run.beat would share its temporary file
        beat.update(beat=now(), running=[], ended=now())
        write_json(beat_path, beat)
    finally:
        s.emit("run", status="end")
        s.run_id = None
        lock.unlink(missing_ok=True)
    print()
    cmd_status(s, a)
    hit = budget_spent(s) or s.budget_hit  # the day may have changed since a spec paused
    if hit:
        print(f"daily budget spent: ${usd(hit[0])} of ${usd(hit[1])} today")


# ---------- human review --------------------------------------------------------

def cmd_check(s: Stip, a) -> None:
    """Run a spec's acceptance tests now, without spending an attempt: where its builders run, so
    in the sandbox with `builder_sandbox`. A sandbox that cannot run them is an error, exit 1."""
    st = s.load(a.id, must=False)
    if st.get("worktree") and Path(st["worktree"]).exists():
        ok, ev = evaluate(s, a.id, st, tidy=False)  # the reports of the checks stay there for the tech lead to read
        where = " (checked in the sandbox)" if ev["acceptance"].get("where") == "sandbox" else ""
        print(failure_text(ev) if not ok else f"{a.id}: green on {ev['head'][:10]}{where}")
        if ok and docs_not_changed(ev):
            print(f"Docs not changed: {', '.join(docs_not_changed(ev))}")
        sys.exit(0 if ok else 2)
    r, cmd = run_draft_tests(s, a.id)
    print(tail(r.out + r.err) + f"\n[{cmd}] -> exit {r.code}")
    sys.exit(0 if r.code == 0 else 2)


CHECK_SIGNS = {"ok": "✓", "failed": "✗", "untried": "·"}


def try_kit(s: Stip, sid: str, st: dict) -> tuple[Path, dict]:
    """Where a spec is tried and its try kit: the worktree's copy of the spec once it has one."""
    wt = Path(st["worktree"]) if st.get("worktree") and Path(st["worktree"]).exists() else s.root
    spec = s.spec_json(sid, wt if (wt / ".stip" / "specs" / sid).exists() else None)
    if not isinstance(spec, dict):
        raise StipError(f"Cannot read the spec.json of {sid}: it is not a JSON object.")
    t = spec.get("try")
    return wt, t if isinstance(t, dict) else {}


def try_checks(scenarios: list, st: dict) -> list[dict]:
    """The try checklist: one item per scenario, in order. A mark counts only while the
    scenario still has the text it was made on, so a changed scenario is untried again."""
    marks = st.get("try_checks") if isinstance(st.get("try_checks"), dict) else {}
    out = []
    for n, scenario in enumerate(scenarios if isinstance(scenarios, list) else [], 1):
        m = marks.get(str(n))
        if not (isinstance(m, dict) and m.get("scenario") == scenario and m.get("state") in ("ok", "failed")):
            m = {}
        out.append({"n": n, "scenario": scenario, "state": m.get("state", "untried"),
                    "note": str(m.get("note") or ""), "at": m.get("at")})
    return out


def kit_checks(s: Stip, sid: str, st: dict) -> list[dict]:
    """The checklist of a spec, read strictly: a try kit that cannot be read, or that is
    not shaped as one, is an error and never an empty checklist."""
    wt = Path(st["worktree"]) if st.get("worktree") and Path(st["worktree"]).exists() else s.root
    spec = s.spec_json(sid, wt if (wt / ".stip" / "specs" / sid).exists() else None)
    if not isinstance(spec, dict):
        raise StipError(f"The spec.json of {sid} is not a JSON object.")
    t = spec.get("try")
    if t is not None and not isinstance(t, dict):
        raise StipError(f"The try kit of {sid} is not a JSON object.")
    scenarios = (t or {}).get("scenarios")
    if scenarios is not None and not isinstance(scenarios, list):
        raise StipError(f"The try scenarios of {sid} are not a list.")
    return try_checks(scenarios, st)


def spec_checks(s: Stip, sid: str, st: dict) -> list[dict]:
    """The checklist of a spec, or nothing when its try kit cannot be read: for the
    commands that must go on without it (reject). accept reads it with kit_checks."""
    try:
        return kit_checks(s, sid, st)
    except StipError:
        return []


def check_line(c: dict) -> str:
    tail = f" — {c['note']}" if c["state"] == "failed" and c["note"] else ""
    return f"{CHECK_SIGNS[c['state']]} {c['n']}. {c['scenario']}{tail}"


def mark_scenario(s: Stip, a, st: dict, scenarios: list) -> None:
    """`try <id> --ok <n>` or `--failed <n> --note <text>`: the tech lead's mark on one scenario."""
    note = (a.note or "").strip()
    if os.environ.get("STIP_AGENT"):
        raise StipError("Ticking a try scenario is the human's decision; an agent started by Stip cannot do it.")
    if a.run or a.local or a.sandbox:
        raise StipError("Mark a scenario or run the try, one at a time.")
    if a.ok is not None and a.failed is not None:
        raise StipError("Give --ok or --failed, not both: one scenario per command.")
    if a.ok is None and a.failed is None:
        raise StipError("--note goes with --failed <n>.")
    if a.ok is not None and a.note is not None:
        raise StipError("--note goes with --failed <n>; an ok scenario has no note.")
    if a.failed is not None and not note:
        raise StipError(f'A failed scenario needs what you saw: try {a.id} --failed {a.failed} --note "<text>".')
    if st.get("status") != "pr":
        raise StipError(f"{a.id} has no PR to try (status {st.get('status')}).")
    raw = a.ok if a.ok is not None else a.failed
    n = int(raw) if raw.isascii() and raw.isdigit() else 0
    if not 1 <= n <= len(scenarios):
        has = f"its scenarios are numbered 1 to {len(scenarios)}" if scenarios else "its try kit has no scenario"
        raise StipError(f"{a.id} has no try scenario {raw}: {has}.")
    state = "ok" if a.ok is not None else "failed"
    marks = st.get("try_checks") if isinstance(st.get("try_checks"), dict) else {}
    marks[str(n)] = {"scenario": scenarios[n - 1], "state": state, "note": note, "at": now()}
    st["try_checks"] = marks
    s.save(a.id, st, f"try check {n} {state}" + (f": {note}" if note else ""))


def cmd_try(s: Stip, a) -> None:
    st = s.load(a.id)
    wt, t = try_kit(s, a.id, st)
    if a.ok is not None or a.failed is not None or a.note is not None:
        mark_scenario(s, a, st, list(t.get("scenarios") or []))
        for c in try_checks(t.get("scenarios"), st):
            print(check_line(c))
        return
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
    for c in try_checks(t.get("scenarios"), st):
        print(check_line(c))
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


# ---------- QA in burner --------------------------------------------------------------
# A spec may list burner recipes in `qa` (spec.json). Once its build is proven, and before
# its PR opens, the engine plays each one with `burner run` on the spec's worktree and keeps
# the verdict in the spec's state. Only `type` and `report` are read from burner's events,
# and `metrics` and `counts` from its report.json: anything else is recorded as an error,
# never as a failed build.

QA_RECIPE = re.compile(r"[a-z0-9-]+/[a-z0-9-]+\Z")
QA_ONCE = "failed once, passed on the second run"
QA_NO_BURNER = "burner not found"
QA_NOT_PLAYED = "no scenario was played"
QA_NOT_CHECKED = "burner reports nothing checked"
QA_SCENARIO_METRICS = ("scenarios_passed", "scenarios_failed", "scenarios_blocked")
QA_PAGES_RULE = 'a list of paths starting with /, such as ["/", "/stats"]'


def qa_recipes(spec: dict) -> list[str]:
    """The QA recipes of a spec, or nothing when `qa` is absent or not shaped as a list of ids."""
    qa = spec.get("qa") if isinstance(spec, dict) else None
    return [r for r in qa if isinstance(r, str) and QA_RECIPE.match(r)] if isinstance(qa, list) else []


def qa_pages_sound(pages: object) -> bool:
    """Whether a `pages` (of a spec's `try`, or of `qa_promote`) is absent or a list of paths starting with `/`."""
    return pages is None or (isinstance(pages, list) and all(isinstance(x, str) and x.startswith("/") for x in pages))


def qa_pages(pages: object) -> list[str]:
    """The pages a `pages` names, each one once; nothing when it is absent, empty or not sound."""
    return list(dict.fromkeys(pages)) if pages and qa_pages_sound(pages) else []


def qa_problems(spec: dict) -> list[str]:
    """Why `approve` refuses the `qa` of a spec.json; nothing when it is absent, empty or sound."""
    qa = spec.get("qa")
    if qa is None:
        return []
    if not isinstance(qa, list):
        return ['qa must be a list of burner recipe ids, such as ["qa/scenarios"]']
    bad = [r for r in qa if not (isinstance(r, str) and QA_RECIPE.match(r))]
    if bad:
        return ["qa holds " + ", ".join(json.dumps(r) for r in bad) + ": a recipe id is <category>/<name>, "
                "in lowercase letters, digits and dashes"]
    if not qa:
        return []
    t = spec.get("try") if isinstance(spec.get("try"), dict) else {}
    missing = [k for k in ("command", "port") if not t.get(k)]
    problems = []
    if missing:
        problems.append("qa needs a web app to run: set " + " and ".join(f"try.{k}" for k in missing) + " in spec.json")
    if not qa_pages_sound(t.get("pages")):
        problems.append(f"try.pages is {json.dumps(t['pages'])}: it must be {QA_PAGES_RULE}")
    return problems


def qa_item(recipe: str, state: str, reason: str = "", runs: int = 0, counts: dict | None = None,
            report: str | None = None) -> dict:
    c = counts or {}
    return {"recipe": recipe, "state": state, "passed": c.get("passed", 0), "failed": c.get("failed", 0),
            "blocked": c.get("blocked", 0), "runs": runs, "report": report, "reason": reason}


def qa_reason(said: str, detail: str = "") -> str:
    """The reason the state, the terminal and `--json` keep. `said` is the engine's own words: they alone
    go into a pull request, which can be public. `detail` is what came from burner or from the system
    (its stderr, a path, an error): it can name anything of this machine, so it never does."""
    return f"{said}: {detail}" if detail else said


def qa_count(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def qa_counts(report: dict) -> dict:
    """The counts of a burner report.json. Raises ValueError when it gives no failed count."""
    if not isinstance(report, dict):
        raise ValueError("it is not a JSON object")
    metrics = report.get("metrics") if isinstance(report.get("metrics"), dict) else {}
    counts = report.get("counts") if isinstance(report.get("counts"), dict) else {}
    failed = metrics["scenarios_failed"] if "scenarios_failed" in metrics else counts.get("findings")
    if qa_count(failed) is None:
        raise ValueError("it has no metrics.scenarios_failed and no counts.findings")
    return {"failed": failed, "passed": qa_count(metrics.get("scenarios_passed")) or 0,
            "blocked": qa_count(metrics.get("scenarios_blocked")) or 0}


def qa_unchecked(report: dict, counts: dict) -> tuple[str, str]:
    """Why a report that shows no failure still gives no verdict: it says it checked nothing.
    The two parts of a `qa_reason`, both "" when it checked something, and when it has no number to
    tell from: then the failed count decides alone. A recipe that only counts problems must also say
    how much it checked."""
    if counts["failed"]:
        return "", ""
    metrics = report.get("metrics") if isinstance(report.get("metrics"), dict) else {}
    if any(k in metrics for k in QA_SCENARIO_METRICS):
        if counts["passed"]:
            return "", ""
        return QA_NOT_PLAYED + (f" ({counts['blocked']} blocked)" if counts["blocked"] else ""), ""
    numbers = {k: v for k, v in metrics.items()
               if k != "cost_usd" and isinstance(v, (int, float)) and not isinstance(v, bool)}
    if not numbers or any(v > 0 for v in numbers.values()):
        return "", ""
    return f"{QA_NOT_CHECKED}, no finding and no count over 0 in its report", ", ".join(sorted(numbers))


def qa_once(s: Stip, burner: str, recipe: str, wt: Path, t: dict, prompts: list[Path],
            runs_dir: Path) -> tuple[dict | None, str | None, tuple[str, str], float]:
    """One `burner run`: its counts, the path of its report.md, why it gives no verdict, as the
    two parts of a `qa_reason` (both "" when it gives one), and what it cost (`metrics.cost_usd` of
    its report.json), which is kept for the day's spend. A report that checked nothing has counts
    and no verdict."""
    cmd = [burner, "run", recipe, "--target-app", str(wt), "--app-cmd", str(t["command"]), "--app-port", str(t["port"])]
    if t.get("health"):
        cmd += ["--app-health", str(t["health"])]
    for prompt in prompts:
        cmd += ["--prompt-file", str(prompt)]
    cmd += ["--runs-dir", str(runs_dir), *BURNER_MACHINE_FLAGS]
    minutes = float(s.cfg["qa_timeout_minutes"])
    started = now()
    r = run(cmd, s.root, timeout=minutes * 60)
    detail = tail("\n".join([x for x in r.err.strip().splitlines() if x.strip()][-5:]), 500)
    if r.timed_out:
        return None, None, (f"burner ran longer than {minutes:g} minutes", detail), 0.0
    done = None
    for line in r.out.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "done":
            done = event
    if done is None:
        return None, None, (f"burner gave no done event (exit {r.code})", detail), 0.0
    report = done.get("report")
    if not (isinstance(report, str) and report):
        return None, None, (f"burner ended without a report (exit {r.code})", detail), 0.0
    path = Path(report) if Path(report).is_absolute() else s.root / report
    counts, why, cost = None, "", 0.0
    try:
        data = json.loads(path.with_name("report.json").read_text())
        cost = report_cost(data)  # a run that gives no verdict was paid for all the same
        counts = qa_counts(data)
        why = qa_unchecked(data, counts)
    except (OSError, ValueError) as e:
        why = ("unreadable report.json", qa_reason(f"{path.with_name('report.json')}: {tail(str(e), 200)}", detail))
    if cost:
        note_qa_cost(s, started, recipe, report, cost)
    return counts, report, why, cost


def write_qa_try(path: Path, block: dict) -> None:
    """The try block a recipe reads as a `--prompt-file`: the command, the scenarios and the pages."""
    path.write_text(json.dumps(block, ensure_ascii=False, indent=1) + "\n")


def qa_recipe(s: Stip, sid: str, recipe: str, wt: Path, t: dict) -> tuple[dict, float]:
    """Run one recipe, and once more when it fails: a failure counts only when it reproduces.
    Returns its result and what its runs cost."""
    burner = shutil.which("burner")
    if not burner:
        return qa_item(recipe, "unavailable", QA_NO_BURNER), 0.0
    if not (t.get("command") and t.get("port")):
        return qa_item(recipe, "error", "the try has no command or no port"), 0.0
    qa_dir = s.state_dir / sid / "qa"
    (qa_dir / "runs").mkdir(parents=True, exist_ok=True)
    scenarios = t.get("scenarios") if isinstance(t.get("scenarios"), list) else []
    write_qa_try(qa_dir / "try.json", {"command": t["command"], "scenarios": scenarios,
                                       "pages": qa_pages(t.get("pages")) or ["/"]})
    q, _, cost = qa_rounds(s, burner, recipe, wt, t, [qa_dir / "try.json"], qa_dir / "runs",
                           lambda n: say(f"{sid}: QA {recipe}, run {n}"))
    return q, cost


def qa_rounds(s: Stip, burner: str, recipe: str, wt: Path, t: dict, prompts: list[Path], runs_dir: Path,
              tell) -> tuple[dict, str, float]:
    """The QA run a spec and a promotion share: one `burner run`, and one more when it fails.
    `tell(n)` announces run `n`. Returns the result, its reason in the engine's words alone, the
    one a pull request may show, and what its runs cost."""
    def result(state: str, said: str, detail: str, *kept) -> tuple[dict, str, float]:
        return qa_item(recipe, state, qa_reason(said, detail), *kept), said, cost

    first, cost = None, 0.0
    for n in (1, 2):
        tell(n)
        counts, report, (said, detail), spent = qa_once(s, burner, recipe, wt, t, prompts, runs_dir)
        cost += spent
        if said:  # no verdict: no readable report, or one that says nothing was checked. It is not run again
            if first:  # the failure neither reproduced nor went away: keep what the first run saw
                return result("error", f"the first run failed, the second gave no verdict: {said}", detail, n,
                              first[0], report or first[1])
            return result("error", said, detail, n, counts, report)
        if not counts["failed"]:
            return result("passed", QA_ONCE if first else "", "", n, counts, report)
        first = first or (counts, report)
    return result("failed", "the failure reproduced on the second run", "", 2, counts, report)


def qa_safely(s: Stip, sid: str, recipe: str, wt: Path, t: dict) -> tuple[dict, float]:
    try:
        return qa_recipe(s, sid, recipe, wt, t)
    except Exception as e:  # noqa: BLE001 - QA informs the PR, it never breaks the build
        return qa_item(recipe, "error", tail(f"{type(e).__name__}: {e}", 500)), 0.0


def charge_qa(st: dict, cost: float) -> None:
    """A spec's `cost_usd` includes its QA runs."""
    st["cost_usd"] = round(st.get("cost_usd", 0.0) + cost, 4)


def qa_line(q: dict) -> str:
    return f"{q['recipe']}: {q['state']}, {q['passed']} passed, {q['failed']} failed, {q['blocked']} blocked"


def qa_note(q: dict) -> str:
    """One recipe in the engine's notes: its state, the counts, the runs and the report."""
    runs = q.get("runs", 0)
    return (f"`{q.get('recipe', '?')}`: **{q.get('state', '?')}**, {q.get('passed', 0)} passed, {q.get('failed', 0)} failed, "
            f"{q.get('blocked', 0)} blocked, {runs} run{'' if runs == 1 else 's'}, "
            + (f"report `{q['report']}`" if q.get("report") else "no report")
            + (f" ({cell(q['reason'])})" if q.get("reason") else ""))


def qa_failed(st: dict) -> list[dict]:
    return [q for q in st.get("qa") or [] if isinstance(q, dict) and q.get("state") == "failed"]


def qa_spec(s: Stip, sid: str, st: dict, resumed: bool = False) -> bool:
    """The QA of a proven build, before its PR opens: each recipe of the spec, in order.
    The results go into `st["qa"]`; whatever they are, the build goes on. `resumed` continues
    a QA that the daily budget paused: the recipes already played keep their results. Returns
    False when the daily budget pauses the spec before a recipe."""
    try:
        wt, t = try_kit(s, sid, st)
        recipes = qa_recipes(s.spec_json(sid, wt))
    except (StipError, OSError) as e:
        print(f"stip: QA of {sid} skipped: {e}", file=sys.stderr)
        return True
    if not recipes:
        return True
    st["qa"] = [q for q in st.get("qa") or [] if isinstance(q, dict)][:len(recipes)] if resumed else []
    for recipe in recipes[len(st["qa"]):]:
        # without burner nothing would start and nothing would cost: there is no QA to wait for
        if shutil.which("burner") and pause(s, sid, st, "qa", proven=True):
            return False
        q, cost = qa_safely(s, sid, recipe, wt, t)
        sweep(s, sid, wt, f"after its QA {recipe}")
        st["qa"].append(q)
        charge_qa(st, cost)
        save_paid(s, sid, st, f"qa {recipe}: {q['state']}", f"qa {recipe}", lambda late: charge_qa(late, cost))
        say(f"{sid}: QA {qa_line(q)}" + (f" ({q['reason']})" if q["reason"] else ""))
    return True


def cmd_qa(s: Stip, a) -> None:
    """`qa <id>`: run the spec's QA again now, on its worktree, and replace its results."""
    if os.environ.get("STIP_AGENT"):
        raise StipError("Running a spec's QA again starts a sandbox and replaces its results; "
                        "an agent started by Stip cannot do it.")
    st = s.load(a.id)
    if not (st.get("worktree") and Path(st["worktree"]).exists()):
        raise StipError(f"{a.id} has no worktree to run its QA on (status {st.get('status')}).")
    wt, t = try_kit(s, a.id, st)
    recipes = qa_recipes(s.spec_json(a.id, wt))
    if not recipes:
        raise StipError(f'{a.id} has no QA: its spec.json lists no recipe in "qa".')
    results = []
    for recipe in recipes:
        q, cost = qa_safely(s, a.id, recipe, wt, t)
        results.append(q)
        st = s.load(a.id)  # the run took minutes: keep what was written meanwhile
        charge_qa(st, cost)
        # the recipes not run again yet keep their place, so a stopped command loses no result
        st["qa"] = results + [x for x in st.get("qa") or [] if isinstance(x, dict) and x.get("recipe") in recipes[len(results):]]
        if st.get("status") == "pr":
            write_notes(s, a.id, st, (st.get("evidence") or [None])[-1], bool(st.get("proven")))
        s.save(a.id, st, f"qa {recipe}: {q['state']}")
        print(qa_line(q) + (f" ({q['reason']})" if q["reason"] else ""), flush=True)
    if any(q["state"] != "passed" for q in results):
        sys.exit(1)


MERGE_METHODS = ("merge", "squash", "rebase")


def merge_method(s: Stip) -> str:
    """The merge method for gh: `merge_method` in the config, else the first one the repository allows
    (a merge commit keeps stacked branches simplest, then squash, then rebase)."""
    chosen = s.cfg.get("merge_method")
    return chosen if chosen in MERGE_METHODS else allowed_method(s) or "merge"


def allowed_method(s: Stip) -> str | None:
    """The first merge method the repository allows on GitHub, None when GitHub does not say."""
    p = run(["gh", "repo", "view", "--json", "mergeCommitAllowed,squashMergeAllowed,rebaseMergeAllowed"], s.root, timeout=GH_TIMEOUT)
    try:
        allowed = json.loads(p.out) if p.code == 0 else {}
    except ValueError:
        allowed = {}
    keys = ("mergeCommitAllowed", "squashMergeAllowed", "rebaseMergeAllowed")
    return next((method for method, key in zip(MERGE_METHODS, keys) if allowed.get(key)), None)


def pr_is_draft(s: Stip, pr: str) -> bool:
    """True unless GitHub says the PR is already ready for review (a retried accept)."""
    p = run(["gh", "pr", "view", pr, "--json", "isDraft"], s.root)
    try:
        return p.code != 0 or bool(json.loads(p.out).get("isDraft", True))
    except ValueError:
        return True


def merge_message(s: Stip, sid: str, st: dict) -> tuple[str, str]:
    """The subject and the body of a spec's merge: its PR title and the contract's Why.
    A PR opened before titles were kept in the state gets its title from its spec.json."""
    title = st.get("pr_title")
    if not title:
        wt = Path(st["worktree"]) if st.get("worktree") else None
        try:
            spec = s.spec_json(sid, wt if wt and (wt / ".stip" / "specs" / sid / "spec.json").exists() else None)
        except StipError:
            spec = {}
        title = pr_title(spec if isinstance(spec, dict) else {}, sid, st.get("title", ""))
    return title, contract_section(s.contract_text(sid, st), "Why")


def unpushed(s: Stip, st: dict) -> int:
    """How many commits of bot/<id> its pull request does not have: a merge on GitHub goes without them,
    and deletes the branch. The remote branch is gone when someone merged the pull request by hand."""
    tip = ref_tip(s, f"refs/heads/{st['branch']}")
    pushed = (remote_tip(s, st["branch"]) or ref_tip(s, f"refs/remotes/origin/{st['branch']}")) if tip and has_origin(s) else ""
    return int(git(s.root, "rev-list", "--count", tip, f"^{pushed}")) if pushed else 0


def remove_worktree(s: Stip, sid: str, st: dict) -> None:
    """Remove the worktree of a spec that is being merged. What nobody committed there is not in the merge:
    it is kept, and told. When it cannot be kept, or another branch is checked out there, the worktree stays."""
    wt = Path(st["worktree"])
    try:
        elsewhere = other_branch(st) if (wt / ".git").exists() else ""
        if elsewhere:
            raise StipError(f"{elsewhere}. Once you are done there: git worktree remove {wt}")
        if (wt / ".git").exists() and sweep(s, sid, wt, "before its merge"):
            print(f"Warning: the merge goes without them. See them with: git diff {swept_ref(sid)}^ {swept_ref(sid)}", file=sys.stderr)
    except (StipError, OSError) as e:
        print(f"Warning: {wt} is not removed: {e}", file=sys.stderr)
        return
    git(s.root, "worktree", "remove", "--force", str(wt), check=False)


def cmd_accept(s: Stip, a) -> None:
    st = s.load(a.id)
    if st["status"] != "pr":
        raise StipError(f"{a.id} has no PR to accept (status {st['status']}).")
    reason = (a.reason or "").strip()
    try:
        checks, unreadable = kit_checks(s, a.id, st), ""
    except StipError as e:  # no checklist to go by: that is not "nothing to tick"
        checks, unreadable = [], str(e)
    if unreadable and not reason:
        raise StipError(
            f"{a.id} is not merged: its try kit cannot be read, so its try scenarios cannot be checked.\n  {unreadable}"
            + f'\nRepair its spec.json, or merge anyway, with the reason kept in the history: accept {a.id} --reason "<why>"')
    broken = [] if goes_on(st) else not_held(check_record(st))  # what its CI fix broke
    if broken and not reason:
        raise StipError(
            f"{a.id} is not merged: its criteria were checked again after its CI fix, and not all of them hold.\n  "
            + "\n  ".join(verdict_line(c) for c in broken)
            + f'\nSend it back, or merge anyway, with the reason kept in the history: accept {a.id} --reason "<why>"')
    not_ok = [c for c in checks if c["state"] != "ok"]
    failed_qa = qa_failed(st)
    qa_lines = [f"QA {qa_line(q)} in {q.get('runs', 2)} runs. Report: {q.get('report') or 'none'}" for q in failed_qa]
    if not_ok and not reason:
        lines = [check_line(c) + (" (untried)" if c["state"] == "untried" else " (failed)") for c in not_ok]
        raise StipError(
            f"{a.id} is not merged: {len(not_ok)} of its {len(checks)} try scenarios are not ok.\n  "
            + "\n  ".join(lines)
            + ("\nIts QA failed too:\n  " + "\n  ".join(qa_lines) if qa_lines else "")
            + f"\nTick each one with: try {a.id} --ok <n>"
            + f'\nOr merge anyway, with the reason kept in the history: accept {a.id} --reason "<why>"')
    if failed_qa and not reason:
        raise StipError(
            f"{a.id} is not merged: its QA failed, and the failure reproduced.\n  " + "\n  ".join(qa_lines)
            + f"\nRead the report, then run it again with: qa {a.id}"
            + f'\nOr merge anyway, with the reason kept in the history: accept {a.id} --reason "<why>"')
    target = st["base"]
    stacked = target.startswith("bot/")
    if stacked:  # a stacked spec lands on the base once the spec below is merged
        below = target[len("bot/"):]
        if s.load(below, must=False).get("status") != "merged":
            raise StipError(f"Merge {below} first: {a.id} is stacked on it.")
        target = st["base"] = s.base
    if not st.get("proven"):
        print(f"Warning: {a.id} is NOT PROVEN. You are merging it on your own judgement.", file=sys.stderr)
    if check_due(st):
        print(f"Warning: the criteria of {a.id} were not checked again since its CI fix.", file=sys.stderr)
    if (st.get("ci") or {}).get("paused_fix"):
        print(f"Warning: a CI fix of {a.id} still waits for its review: the merge goes without it.", file=sys.stderr)
    for q in st.get("qa") or []:
        if isinstance(q, dict) and q.get("state") in ("unavailable", "error"):
            print(f"Warning: QA {q.get('recipe')} gave no verdict on {a.id} ({q['state']}: "
                  f"{' '.join(str(q.get('reason') or 'no reason kept').split())}).", file=sys.stderr)
    pr = st.get("pr", "")
    title, why = merge_message(s, a.id, st)
    if pr.startswith("http"):
        ahead = unpushed(s, st)
        if ahead:
            here = Path(st["worktree"]).is_dir() and not other_branch(st)
            raise StipError(
                f"{a.id} is not merged: {st['branch']} has {ahead} commit(s) that its pull request does not have, "
                "and the merge would lose them.\n"
                f"Put them in the pull request: git push origin {st['branch']}\nOr drop them: "
                + (f"git -C {st['worktree']} reset --hard" if here else f"git branch -f {st['branch']}") + f" origin/{st['branch']}")
        # the branch must not be checked out in a worktree when gh deletes it
        remove_worktree(s, a.id, st)
        method, n = merge_method(s), pr_number(pr)
        # a rebase keeps the branch's own commits: there is no merge message to write
        subject = ["--subject", f"{title} (#{n})" if n else title, "--body", why] if method != "rebase" else []
        steps = ([["gh", "pr", "edit", pr, "--base", target]] if stacked else []) + (
            [["gh", "pr", "ready", pr]] if pr_is_draft(s, pr) else []) + [
            # GitHub closes an open PR whose base branch is deleted: move the PRs stacked on this one first
            ["gh", "pr", "edit", url, "--base", target] for url in prs_based_on(s, st["branch"])] + [
            ["gh", "pr", "merge", pr, f"--{method}", "--delete-branch", *subject]]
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
        git(s.root, "merge", "--no-ff", "-q", st["branch"], "-m", title, *(["-m", why] if why else []))
        remove_worktree(s, a.id, st)
    git(s.root, "branch", "-D", st["branch"], check=False)
    release_held_fix(s, a.id, st)
    st["status"] = "merged"
    if broken:  # only with a reason
        s.save(a.id, st, f"merged with criteria that do not hold ({verdict_counts(broken)}): {reason}")
    if failed_qa:  # only with a reason
        s.save(a.id, st, f"merged with a failed QA ({', '.join(q['recipe'] for q in failed_qa)}): {reason}")
    if unreadable:
        s.save(a.id, st, f"{NO_KIT}{reason}")
    elif checks and reason:  # with every scenario ok too: the checklist was used, so "without a try" would be false
        s.save(a.id, st, f"{NOT_OK_PREFIX}{len(not_ok)} try checks not ok: {reason}")
    elif reason:  # no scenario to tick
        s.save(a.id, st, f"{UNTRIED}{reason}")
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


COCKPIT = "stip-cockpit"
COCKPIT_INSTALL = "go install github.com/BRYANN2K/stip/packages/cockpit/cmd/stip-cockpit@latest"


def cmd_cockpit(s: Stip, a) -> None:
    """Open stip-cockpit on this project, with this engine. Where it is not installed, the simple monitor opens
    instead, and says how to get it. A snapshot, or an output that is no terminal, stays text."""
    wanted = not (a.once or a.simple) and sys.stdin.isatty() and sys.stdout.isatty()
    tool, why = shutil.which(COCKPIT) if wanted else None, ""
    if tool:
        try:
            os.execv(tool, [tool, "--root", str(s.root), "--engine", str(Path(__file__).resolve()), "--python", sys.executable])
        except OSError as e:
            why = f"{tool} did not start: {e}\n"
    monitor().main(s, sys.modules[__name__], once=a.once)
    if wanted:
        print(f"{why}This was the simple monitor. The cockpit, where you read, approve and answer, is one command away:\n  {COCKPIT_INSTALL}")


cmd_tui = cmd_cockpit  # its first name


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


def resume_detail(st: dict, run_waits: str = "") -> str:
    """Why a spec waits as `resume`, for the text `status`. `run_waits` is what the active run waits for, if it does."""
    paused = st.get("paused") or {}
    if paused.get("stage") in PAUSE_STAGES:
        if blocked_agent(st):
            by_itself = run_waits and plan_limit(what_blocked(st).get("text", ""))
            return (f"paused before its {PAUSE_STAGES[paused['stage']]}: {blocked_agent(st)} · "
                    + (f"the run {run_waits}, then starts it again" if by_itself else "the next run starts it again"))
        run = "the next run" if paused.get("in_use") else "the next run with daily budget left"
        if paused.get("answered"):
            return "answered: the next run checks its criteria again, as it is"
        return f"paused before its {PAUSE_STAGES[paused['stage']]}: {run} continues it"
    return "answered: the next run resumes it"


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
    run_waits = str(active_beat(s).get("waits") or "")
    by_id = {st["id"]: st for st in states}
    print(f"{'spec':<24} {'status':<9} {'tries':<6} {'cost':>7}  detail")
    for st in states:
        sid, status = st["id"], st["status"]
        detail = {
            "pr": f"{'PR' if st.get('proven') else 'PR NOT PROVEN'}: {st.get('pr', '')}"
                  + (f" ({st['diff_lines']} lines)" if st.get("diff_lines") else "")
                  + (f" · {ci_label(st)}" if ci_state(st) != "none" else "")
                  + (f" · QA failed: {', '.join(q['recipe'] for q in qa_failed(st))}" if qa_failed(st) else ""),
            "parked": "question: " + (" ".join(st.get("question", "").split()) if held_back(st) else str(st.get("question", ""))),
            "rejected": f"sent back: {st.get('rejection', '')}",
            "error": f"error: {st.get('error', '')}",
            "changed": changed_detail(st, s.base),
            "resume": sent_back_base(by_id, st) or resume_in_use(s, st) or resume_detail(st, run_waits),
        }.get(status, waiting.get(sid, ""))
        detail += input_warning(s, st)
        print(f"{sid:<24} {status:<9} {st.get('attempts', 0)}/{st.get('max_attempts', '-'):<4} "
              f"${st.get('cost_usd', 0):>6.2f}  {detail}")
    total = sum(st.get("cost_usd", 0) for st in states)
    tokens = sum_tokens(spec_tokens(st) for st in states)
    print(f"\nTotal cost: ${total:.2f} · tokens "
          + " · ".join(f"{format_tokens(tokens[k])} {k}" for k in TOKEN_KEYS))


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
NOT_OK_PREFIX = "merged with "  # then `<k> try checks not ok: <reason>`
NOT_OK = re.compile(r"merged with \d+ try checks not ok: ")
NO_KIT = "merged with an unreadable try kit: "
NO_TRY = "no try record"


def try_record(s: Stip, sid: str) -> str:
    """What .stip/state says about the human's try of the build that was merged: the latest event."""
    try:
        history = s.load(sid, must=False).get("history") or []
    except (OSError, ValueError):
        return NO_TRY
    for entry in reversed(history):
        event = str(entry.get("event", "")) if isinstance(entry, dict) else ""
        if event == TRIED or event.startswith((UNTRIED, NO_KIT)) or NOT_OK.match(event):
            return event
        if event.startswith("started on "):  # what comes before is the try of a build rejected since
            return NO_TRY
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


# ---------- QA at promotion -----------------------------------------------------------
# `promote <target> --qa` plays the recipes of `qa_promote` (.stip/config.json) on the commit
# being promoted, frozen in a detached worktree, and reports them in the promotion body.
# Its `qa/` recipes play what is promoted: the try scenarios and the pages of the promoted web apps.
# It informs the human's decision: whatever the results, the pull request is written.

QA_INFORMS, QA_CAN_BLOCK = "informs", "can block"
QA_PROMOTE_INPUTS = ("PRODUCT.md", "DESIGN.md")  # each one that exists at the commit is given to the recipe


def qa_effect(recipe: str) -> str:
    """A `ux/` recipe gives a model's opinion: it informs. Any other one can block."""
    return QA_INFORMS if recipe.split("/", 1)[0] == "ux" else QA_CAN_BLOCK


def qa_promote_kit(s: Stip) -> tuple[list[str], dict]:
    """The recipes and the app of `qa_promote`, or a StipError that says what it lacks."""
    hint = ('Set it in .stip/config.json: "qa_promote": {"recipes": ["qa/a11y"], "command": "<start the app>", '
            '"port": <n>}.')
    cfg = s.cfg.get("qa_promote")
    if cfg is None:
        raise StipError(f"--qa needs qa_promote, and .stip/config.json has none. {hint}")
    if not isinstance(cfg, dict):
        raise StipError(f"qa_promote must be an object. {hint}")
    recipes, problems = cfg.get("recipes"), []
    if not (isinstance(recipes, list) and recipes):
        problems.append("it lists no recipe")
    else:
        bad = [r for r in recipes if not (isinstance(r, str) and QA_RECIPE.match(r))]
        if bad:
            problems.append("its recipes hold " + ", ".join(json.dumps(r) for r in bad)
                            + " (a recipe id is <category>/<name>, in lowercase letters, digits and dashes)")
    command, port, health, pages = cfg.get("command"), cfg.get("port"), cfg.get("health"), cfg.get("pages")
    if not (isinstance(command, str) and command.strip()):
        problems.append("it has no command")
    if port is None:
        problems.append("it has no port")
    elif isinstance(port, bool) or not isinstance(port, int) or not 0 < port < 65536:
        problems.append(f"its port is {json.dumps(port)}, not a port number")
    if health is not None and not (isinstance(health, str) and health.startswith("/")):
        problems.append(f"its health is {json.dumps(health)}, not an HTTP path such as /health")
    if not qa_pages_sound(pages):
        problems.append(f"its pages are {json.dumps(pages)}, not {QA_PAGES_RULE}")
    if problems:
        raise StipError(f"qa_promote cannot run: {'; '.join(problems)}. {hint}")
    return list(dict.fromkeys(recipes)), {"command": command, "port": port, "health": health, "pages": qa_pages(pages)}


def qa_promotion_try(s: Stip, commit: str, sids: list[str], app: dict) -> dict | None:
    """What the `qa/` recipes of a promotion play: the try scenarios of the promoted web apps, each
    under its spec id, and the pages to look at. None when no scenario and no page is set anywhere."""
    scenarios, pages = [], []
    for sid in sids:
        try:
            spec = json.loads(blob(s.root, commit, f".stip/specs/{sid}/spec.json") or "{}")
        except ValueError:
            continue
        t = spec.get("try") if isinstance(spec, dict) else None
        if not (isinstance(t, dict) and t.get("port")):
            continue  # not a web app: nothing a browser can play
        if isinstance(t.get("scenarios"), list):
            scenarios += [f"{sid}: {x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)}" for x in t["scenarios"]]
        pages += qa_pages(t.get("pages"))
    pages = app.get("pages") or list(dict.fromkeys(pages))
    if not (scenarios or pages):
        return None
    return {"command": app["command"], "scenarios": scenarios, "pages": pages or ["/"]}


def qa_promotion(s: Stip, target: str, commit: str, sids: list[str], recipes: list[str],
                 app: dict) -> list[tuple[dict, str]]:
    """Run each recipe on `commit`, checked out in a detached worktree that is removed at the end.
    `sids` are the promoted specs, in the order of the table: a `qa/` recipe plays their try.
    Each result comes with its reason in the engine's words alone, the one the pull request shows."""
    results = []

    def add(q: dict, said: str) -> None:
        results.append(({**q, "effect": qa_effect(q["recipe"])}, said))
        # the terminal gets the whole reason: the body does not
        print(f"stip: promotion QA {qa_line(q)}" + (f" ({q['reason']})" if q["reason"] else ""),
              file=sys.stderr, flush=True)

    def none_ran(state: str, said: str, detail: str = "") -> list[tuple[dict, str]]:
        for r in recipes:
            add(qa_item(r, state, qa_reason(said, detail)), said)
        return results

    burner = shutil.which("burner")
    if not burner:  # nothing would run: no worktree to make
        return none_ran("unavailable", QA_NO_BURNER)
    wt = s.dir / "worktrees" / ("promote-" + re.sub(r"[^A-Za-z0-9._-]+", "-", target))
    runs_dir = s.state_dir / "promotions" / target / "runs"
    try_path = runs_dir.with_name("try.json")

    def remove() -> None:
        run(["git", "worktree", "remove", "--force", str(wt)], s.root)
        if wt.exists():
            shutil.rmtree(wt, ignore_errors=True)
        run(["git", "worktree", "prune"], s.root)

    try:
        remove()  # what a stopped promotion left behind
        try:
            runs_dir.mkdir(parents=True, exist_ok=True)
            git(s.root, "worktree", "add", "-q", "--detach", str(wt), commit)
            prompts = [wt / name for name in QA_PROMOTE_INPUTS if (wt / name).is_file()]
        except (StipError, OSError) as e:
            return none_ran("error", "the commit could not be checked out", tail(str(e), 500))
        try:
            block = qa_promotion_try(s, commit, sids, app)
            if block:
                write_qa_try(try_path, block)
            else:  # the block of an earlier promotion is not this one's
                try_path.unlink(missing_ok=True)
        except OSError as e:
            return none_ran("error", "what the promotion plays could not be written", tail(f"{try_path}: {e}", 500))
        for recipe in recipes:
            def tell(n: int, recipe: str = recipe) -> None:
                print(f"stip: promotion QA {recipe}, run {n}", file=sys.stderr, flush=True)
            given = prompts + ([try_path] if block and recipe.split("/", 1)[0] == "qa" else [])
            try:
                q, said, _ = qa_rounds(s, burner, recipe, wt, app, given, runs_dir, tell)
            except Exception as e:  # noqa: BLE001 - QA informs the promotion, it never breaks it
                said = f"the QA stopped on an error of its own ({type(e).__name__})"
                q = qa_item(recipe, "error", qa_reason(said, tail(str(e), 500)))
            add(q, said)
    finally:
        remove()
    return results


def repo_relative(root: Path, path: str) -> str | None:
    """A report's path as a pull request shows it: from the repository. None when it is not a file of
    the repository: where it is instead is nobody else's business."""
    try:
        real = Path(os.path.realpath(root / path))  # burner gives an absolute path, or one from the repository
        return real.relative_to(os.path.realpath(root)).as_posix() if real.is_file() else None
    except (OSError, ValueError):
        return None


def qa_public(root: Path, q: dict, said: str) -> dict:
    """A QA result as a pull request shows it: `said`, the engine's words, for its reason, and its report
    from the repository. The state and `--json` keep what burner gave."""
    return {**q, "report": repo_relative(root, q["report"]) if q["report"] else None, "reason": said}


def qa_promotion_section(short: str, qa: list[dict]) -> list[str]:
    out = ["", "## QA at promotion", "",
           f"Run on `{short}`, the commit this pull request carried when `promote --qa` ran. A failure counts "
           "only when it reproduces on a second run. `ux/` recipes only inform: their findings are a model's "
           "opinion and never fail a promotion.", "",
           "| Recipe | Result | Counts | Effect |", "|---|---|---|---|"]
    out += [f"| {cell(q['recipe'])} | {cell(q['state'])} | {q['passed']} passed, {q['failed']} failed, "
            f"{q['blocked']} blocked | {q['effect']} |" for q in qa]
    notes = [f"- `{q['recipe']}`: " + "; ".join(x for x in (cell(q["reason"]) if q["reason"] else "",
                                                           f"report `{q['report']}`" if q["report"] else "") if x)
             for q in qa if q["reason"] or q["report"]]
    return out + ([""] + notes if notes else [])


def promotion_body(source: str, target: str, commits: int, specs: list[dict],
                   qa: list[dict] | None = None, qa_short: str = "") -> str:
    plural = lambda n, word: f"{n} {word}{'' if n == 1 else 's'}"
    out = [f"Promotes `{source}` into `{target}`: {plural(len(specs), 'spec')}, {plural(commits, 'commit')}.", ""]
    if specs:
        out += ["| Spec | Title | Criteria | Try |", "|---|---|---|---|"]
        out += [f"| {cell(x['id'])} | {cell(x['title'])} | {x['criteria']} | {cell(x['try'])} |" for x in specs]
    else:
        out.append(f"No spec is new to `{target}`: these commits carry no contract.")
    if qa:
        out += qa_promotion_section(qa_short, qa)
    out += ["", "## Before you merge", "",
            f"- [ ] The `{CI_JOB}` check is green on this pull request.",
            "- [ ] Every spec listed was tried, or the reason it was merged without a try still holds."]
    if qa:
        out.append("- [ ] No QA recipe that can block has failed, or you know why it may.")
    out += [f"- [ ] You want all of it on `{target}`: a promotion carries every spec listed, not a subset.",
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
    qa_kit = qa_promote_kit(s) if a.qa else None  # refused before anything is fetched, run or opened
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
              "specs": carried_specs(s, refs[source], refs[a.target]) if commits else [], "pr": None,
              "qa": [], "qa_commit": None}
    title = f"promote: {source} → {a.target}"
    qa_short, qa_shown = "", []
    if qa_kit and commits:
        if not a.dry_run and not shutil.which("gh"):  # before the long QA, not after it
            raise StipError("gh is not installed: install the GitHub CLI, or read the body with --dry-run "
                            "and open the pull request by hand.")
        result["qa_commit"] = git(s.root, "rev-parse", f"{refs[source]}^{{commit}}")
        qa_short = git(s.root, "rev-parse", "--short", result["qa_commit"])
        ran = qa_promotion(s, a.target, result["qa_commit"], [x["id"] for x in result["specs"]], *qa_kit)
        result["qa"] = [q for q, _ in ran]
        qa_shown = [qa_public(s.root, q, said) for q, said in ran]
    body = promotion_body(source, a.target, commits, result["specs"], qa_shown, qa_short)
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
        base = "dev" if "dev" in branches else (git(root, "branch", "--show-current") or "main")
        cfg = {"base": base, "acceptance": detect_acceptance(root),
               "check": "bash scripts/check.sh" if (root / "scripts" / "check.sh").exists() else "",
               "max_parallel": DEFAULT_CONFIG["max_parallel"], "max_attempts": DEFAULT_CONFIG["max_attempts"],
               "max_diff_lines": DEFAULT_CONFIG["max_diff_lines"],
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
    print("- Watch a run with: python3 .stip/stip.py cockpit")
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
    x.add_argument("--qa", action="store_true", help="Run the qa_promote recipes in burner on the promoted commit and report them in the body")
    x.add_argument("--json", action="store_true", help="The result as versioned JSON (schema_version)")
    x = sub.add_parser("new", help="Create a spec draft"); x.add_argument("id"); x.add_argument("--title", required=True)
    x = sub.add_parser("draft-test", help="Run a draft's acceptance tests (they must fail before the build)"); x.add_argument("id")
    x = sub.add_parser("approve", help="HUMAN: approve one contract or several"); x.add_argument("id", nargs="+")
    x.add_argument("--retest", action="store_true", help="Run the draft's tests again, even when they were already seen failing")
    x.add_argument("--said", metavar="WORDS", help="The human's own words that carried the decision, kept in the history")
    x = sub.add_parser("comment", help="HUMAN: comment a line of a draft's contract, for the next revise")
    x.add_argument("id"); x.add_argument("text", nargs="?", help="The comment, with --line")
    x.add_argument("--line", metavar="N", help="The line of the draft's contract.md, numbered from 1")
    x.add_argument("--delete", metavar="COMMENT", help="Remove an open comment by its id (c1, c2...)")
    x = sub.add_parser("revise", help="HUMAN: the define agent revises a draft from its open comments")
    x.add_argument("id"); x.add_argument("--undo", action="store_true", help="Put the draft back as it was before the last revision")
    x = sub.add_parser("answer", help="HUMAN: answer a parked spec"); x.add_argument("id"); x.add_argument("text")
    x.add_argument("--as-is", action="store_true", help="For a spec held back by its criteria: check the code again as it is, with no builder")
    x = sub.add_parser("open", help="HUMAN: open the draft PR of a spec that is held back, as NOT PROVEN")
    x.add_argument("id"); x.add_argument("reason", help="Why it opens although it is not proven: the PR's description gives it")
    x.add_argument("--said", metavar="WORDS", help="The human's own words that carried the decision, kept in the history")
    x = sub.add_parser("reject", help="HUMAN: send a spec back to the contract"); x.add_argument("id"); x.add_argument("reason"); x.add_argument("--said", metavar="WORDS", help="The human's own words that carried the decision, kept in the history")
    x = sub.add_parser("run", help="Build every ready spec, in parallel, until nothing is left")
    x.add_argument("--only", nargs="+", help="Build only these specs"); x.add_argument("--dry-run", action="store_true", help="Show what would start")
    x = sub.add_parser("check", help="Run a spec's acceptance tests now"); x.add_argument("id")
    x = sub.add_parser("try", help="HUMAN: show (or --run) the try kit"); x.add_argument("id"); x.add_argument("--run", action="store_true")
    x.add_argument("--ok", metavar="N", help="HUMAN: mark scenario N ok (numbered from 1, as `try <id>` prints them)")
    x.add_argument("--failed", metavar="N", help="HUMAN: mark scenario N failed; needs --note")
    x.add_argument("--note", metavar="TEXT", help="What you saw, with --failed")
    g = x.add_mutually_exclusive_group()
    g.add_argument("--local", action="store_true", help="run the command on this machine, never in a sandbox")
    g.add_argument("--sandbox", action="store_true", help="require the burner sandbox, or exit 1")
    x = sub.add_parser("qa", help="Run a spec's QA recipes again in burner, on its worktree, and replace its results"); x.add_argument("id")
    x = sub.add_parser("accept", help="HUMAN: merge the PR"); x.add_argument("id")
    x.add_argument("--reason", "--untried", dest="reason", metavar="REASON",
                   help="Merge although a try scenario is not ok, a QA recipe failed, or without a try, and keep the reason in the history")
    x = sub.add_parser("status", help="State of every spec")
    x.add_argument("--json", action="store_true", help="The full model, as versioned JSON (schema_version)")
    x = sub.add_parser("log", help="The latest step of a spec, readable: agent messages and tool calls")
    x.add_argument("id"); x.add_argument("--step", type=int, help="Step number instead of the latest")
    x = sub.add_parser("events", help="The event stream (.stip/state/events.ndjson) as NDJSON, oldest first")
    x.add_argument("--id", help="Only this spec's lines (run lines are dropped)")
    x.add_argument("--since", type=int, metavar="SEQ", help="Only lines whose seq is greater")
    x.add_argument("--follow", action="store_true", help="Keep printing new lines until interrupted")
    for name, what in (("cockpit", "Open the cockpit (stip-cockpit), or the simple monitor where it is not installed"),
                       ("tui", "The same as cockpit")):
        x = sub.add_parser(name, help=what)
        x.add_argument("--once", action="store_true", help="Print one snapshot and exit")
        x.add_argument("--simple", action="store_true", help="The simple monitor, even where the cockpit is installed")
    # Before Python 3.15 argparse gives an optional positional its (empty) value as soon
    # as it meets it, so `comment <id> --line N <text>` leaves the text over: take it here.
    a, extra = p.parse_known_args()
    if a.cmd == "comment" and a.text is None and len(extra) == 1 and not extra[0].startswith("-"):
        a.text, extra = extra[0], []
    if extra:
        p.error("unrecognized arguments: " + " ".join(extra))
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
