#!/usr/bin/env python3
"""stip tui: a live monitor of a Stip 3 project. Python standard library only.

Started by `python3 .stip/stip.py cockpit --simple`, or by `cockpit` where stip-cockpit
is not installed. It reads the engine's files and never
writes them: the state of every spec, the run's heartbeat, the event log and
each agent's live activity. It shows the project's progress, every spec with
its stage, attempts, criteria and cost, the selected spec in detail, and the
latest events. Keys open the diff, the step's log, the PR and the try kit.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

BLOCKS = " ▏▎▍▌▋▊▉"
STAGES = ["approved", "build", "review", "PR", "merged"]
# status -> (glyph, label, colour name, sort order)
STATUS = {
    "building": ("●", "build", "amber", 0),
    "resume": ("↻", "resume", "blue", 1),
    "parked": ("‖", "parked", "orange", 2),
    "error": ("✖", "error", "red", 3),
    "changed": ("!", "changed", "red", 3),
    "pr": ("◆", "PR", "cyan", 4),
    "approved": ("○", "ready", "blue", 5),
    "merged": ("✔", "merged", "green", 6),
    "rejected": ("✗", "rejected", "grey", 7),
}


# ---------- model ------------------------------------------------------------

def parse_time(stamp: str | None) -> float | None:
    if not stamp:
        return None
    try:
        return time.mktime(time.strptime(stamp, "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        return None


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def pid_alive(pid) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, ValueError, TypeError):
        return False


def duration(seconds: float | None) -> str:
    if seconds is None or seconds < 0:
        return ""
    seconds = int(seconds)
    if seconds < 3600:
        return f"{seconds // 60}:{seconds % 60:02d}"
    return f"{seconds // 3600}h{(seconds % 3600) // 60:02d}"


def ago(seconds: float | None) -> str:
    if seconds is None:
        return ""
    if seconds < 60:
        return f"{int(seconds)}s ago"
    if seconds < 3600:
        return f"{int(seconds // 60)} min ago"
    return f"{int(seconds // 3600)} h ago"


def run_state(s) -> dict:
    beat = read_json(s.state_dir / "run.beat")
    if not beat:
        return {"state": "idle", "label": "no run yet"}
    if beat.get("ended"):
        return {"state": "idle", "label": f"last run ended {ago(time.time() - (parse_time(beat['ended']) or time.time()))}"}
    age = time.time() - (parse_time(beat.get("beat")) or 0)
    started = parse_time(beat.get("started"))
    if age < 15 and pid_alive(beat.get("pid")):
        waits = str(beat.get("waits") or "")  # for the plan's limit to pass
        return {"state": "running", "label": f"run active · {duration(time.time() - started) if started else ''}"
                + (f" · {waits}" if waits else ""), "running": beat.get("running", []), "waits": waits}
    return {"state": "interrupted", "label": f"run interrupted · last sign of life {ago(age)}"}


def evidence_view(last: dict) -> dict | None:
    """The spec's last evidence, as the engine measured it: the commit, the acceptance
    command and the repository check with their exit codes, and each listed doc."""
    if not last:
        return None
    part = lambda r: {"cmd": r.get("cmd", ""), "code": r.get("code")} if isinstance(r, dict) else None
    docs = last.get("docs")
    if not isinstance(docs, list):  # evidence from before the docs were listed: only the missing ones are known
        docs = [{"path": d, "ok": False} for d in last.get("docs_missing") or []]
    return {"head": last.get("head", ""), "acceptance": part(last.get("acceptance")) or {"cmd": "", "code": None},
            "check": part(last.get("check")), "docs": docs}


def spec_view(s, engine, st: dict, waiting: dict, now: float) -> dict:
    sid, status = st["id"], st["status"]
    contract = s.contract_text(sid, st)
    criteria = engine.planned_criteria(st.get("criteria") or engine.contract_criteria(contract), contract,
                                       tests_dir(s, sid, st))
    evidence = st.get("evidence") or []
    last = evidence[-1] if evidence else {}
    results = last.get("criteria") or {}
    proven = status == "merged" or (status == "pr" and st.get("proven"))
    passing = {c["id"] for c in criteria} if proven else {k for k, v in results.items() if v}
    live = read_json(s.state_dir / sid / "live.json")
    live_now = bool(live) and not live.get("ended") and status == "building"
    stage = {"approved": 0, "resume": 1, "building": 1, "parked": 1, "error": 1, "changed": 0,
             "pr": 3, "merged": 4, "rejected": 0}.get(status, 0)
    if status == "building" and live_now and live.get("kind") in {"review", "fix"}:
        stage = 2
    glyph, label, colour, order = STATUS.get(status, ("?", status, "grey", 9))
    reason = waiting.get(sid, "")
    if status == "approved" and reason:
        glyph, label, colour = ("⊘", "blocked", "red") if reason.startswith("blocked") else ("◌", "waiting", "grey")
    if status == "building" and stage == 2:
        glyph, label, colour = "◐", "review", "magenta"
    if status == "pr" and not st.get("proven"):
        label, colour = "PR !", "red"
    if engine.held_back(st):  # no pull request before the tech lead decides: not a builder's question
        label = "held"
    ci = ci_view(engine, st)
    if status == "pr" and st.get("proven") and ci["state"] == "fail":
        label, colour = "CI !", "red"
    started, finished = parse_time(st.get("started_at")), parse_time(st.get("finished_at"))
    if not finished and status in {"pr", "merged"}:  # older states: the "draft pr" event is the end
        finished = next((parse_time(h["at"]) for h in st.get("history", []) if h.get("event") == "draft pr"), None)
    elapsed = (finished or now) - started if started and status in {"building", "pr", "parked", "error"} else None
    pr = st.get("pr", "")
    notes = engine.notes_path(s, sid)
    pr_label = f"#{pr.rstrip('/').rsplit('/', 1)[-1]}" if pr.startswith("http") else ("PR.md" if pr and status == "pr" else "")
    if status == "pr":
        detail = f"{pr_label} {'proven' if st.get('proven') else 'NOT PROVEN: ' + st.get('unproven_reason', '')}"
        if ci["state"] != "none":
            detail += f" · {engine.ci_label(st)}"
    elif status == "parked":
        detail = f"“{st.get('question', '')}”"
    elif status == "error":
        detail = st.get("error", "")
    elif status == "changed":
        detail = engine.changed_detail(st, s.base)
    elif status == "building" and live_now:
        detail = live.get("activity", "")
    elif status == "merged":
        detail = pr_label
    else:
        detail = reason or engine.blocked_agent(st)
    try:  # a citation that changed on the base after the spec started
        warning = engine.input_warning(s, st).strip()
    except Exception:  # noqa: BLE001 - the monitor must keep showing what it can
        warning = ""
    if warning:
        detail = f"{detail}  {warning}" if detail else warning
    return {
        "id": sid, "title": st.get("title", sid), "status": status, "glyph": glyph, "label": label,
        "colour": colour, "order": order, "stage": stage, "group": st.get("group") or sid,
        "attempts": st.get("attempts", 0), "max_attempts": st.get("max_attempts", 0),
        "criteria": [{**c, "ok": c["id"] in passing, "known": proven or c["id"] in results} for c in criteria],
        "passing": len(passing & {c["id"] for c in criteria}), "total": len(criteria),
        "cost": st.get("cost_usd", 0.0), "tokens": engine.spec_tokens(st), "elapsed": elapsed,
        "time": engine.spec_time(s, st, now), "diff_lines": st.get("diff_lines"),
        "pr": pr, "pr_label": pr_label, "detail": detail, "proven": bool(st.get("proven")),
        "question": st.get("question"), "error": st.get("error"),
        "could_not_start": engine.blocked_agent(st),  # the agent a paused spec waits for and its message, or ''
        "plan_limit": engine.plan_limit(engine.what_blocked(st).get("text", "")),  # it waits for the plan's limit to pass
        "decisions": [{"decision": d.get("decision") or d.get("text", ""), "why": d.get("why", "")}
                      for d in st.get("decisions", [])], "review": st.get("review") or {},
        "findings": engine.finding_counts((st.get("review") or {}).get("findings") or []),
        "live": live if live_now else {}, "live_age": (now - (parse_time(live.get("at")) or now)) if live_now else None,
        "worktree": st.get("worktree"), "base": st.get("base"), "base_commit": st.get("base_commit"),
        "approved_at": st.get("approved_at", ""), "warning": warning,
        "branch": st.get("branch"), "unproven_reason": st.get("unproven_reason", ""),
        "inputs": sorted(st.get("inputs") or {}), "changed_inputs": st.get("changed_inputs") or [],
        "contract_path": str(contract_dir(s, sid, st) / "contract.md"), "tests_path": str(tests_dir(s, sid, st)),
        "acceptance_tail": ((last.get("acceptance") or {}).get("tail") or "") if last else "",
        "notes_path": str(notes) if notes.is_file() else None, "evidence": evidence_view(last),
        "try": spec_try(s, engine, sid, st), "history": (st.get("history") or [])[-20:], "ci": ci,
        "qa": [q for q in st.get("qa") or [] if isinstance(q, dict)],  # the QA recipes' results, [] without QA
        "criteria_check": engine.check_view(st),  # what the checker saw of each criterion, None without a check
        # the rejected builds set aside before this one, oldest first: {"branch", "pr", "rejection", "at"}
        "previous_builds": [b for b in st.get("previous_builds") or [] if isinstance(b, dict)],
        **engine.review_view(s, sid, status),
    }


def ci_view(engine, st: dict) -> dict:
    """The CI of the spec's PR, as `status --json` shows it: `state` is `none` when there is no CI to follow."""
    ci = st.get("ci") or {}
    checks = [{"name": str(c.get("name", "")), "bucket": str(c.get("bucket", "")),
               "required": bool(c.get("required")), "link": str(c.get("link", ""))}
              for c in ci.get("checks") or [] if isinstance(c, dict)]
    return {"state": engine.ci_state(st), "checks": checks, "reruns": int(ci.get("reruns") or 0),
            "fixes": int(ci.get("fixes") or 0), "at": ci.get("at"), "counted": ci.get("counted", "required"),
            "failed": engine.ci_failed(ci), "no_machine": [str(n) for n in ci.get("no_machine") or []],
            "budget_left": engine.budget_left(st), "error": ci.get("error", "")}


def contract_dir(s, sid: str, st: dict) -> Path:
    """Where the contract the spec is held to lives: its worktree once started, else the draft."""
    wt = Path(st["worktree"]) if st.get("worktree") else None
    if wt and (wt / ".stip" / "specs" / sid).exists():
        return wt / ".stip" / "specs" / sid
    return s.draft(sid)


def tests_dir(s, sid: str, st: dict) -> Path:
    wt = Path(st["worktree"]) if st.get("worktree") else None
    if wt and (wt / "tests" / "acceptance" / sid).exists():
        return wt / "tests" / "acceptance" / sid
    return s.draft(sid) / "tests"


def spec_try(s, engine, sid: str, st: dict) -> dict:
    spec = read_json(contract_dir(s, sid, st) / "spec.json")
    t = spec.get("try") if isinstance(spec, dict) else None
    t = t if isinstance(t, dict) else {}  # a kit that is not shaped as one shows as empty; accept refuses it
    scenarios = t.get("scenarios") if isinstance(t.get("scenarios"), list) else []
    return {"command": t.get("command", ""), "scenarios": scenarios,
            "checks": engine.try_checks(scenarios, st), "last_try": st.get("last_try")}


def drafts(s, engine, states: dict) -> list[dict]:
    """Drafts written by stip-define and not approved yet: the specs that wait for the tech lead."""
    out = []
    root = s.dir / "drafts"
    for d in sorted(root.iterdir()) if root.exists() else []:
        if not (d / "spec.json").exists() or states.get(d.name, {}).get("status") not in (None, "rejected"):
            continue
        spec = read_json(d / "spec.json")
        contract = (d / "contract.md").read_text() if (d / "contract.md").exists() else ""
        out.append({"id": d.name, "title": spec.get("title", d.name), "questions": list(spec.get("questions") or []),
                    "criteria": engine.planned_criteria(engine.contract_criteria(contract), contract, d / "tests"),
                    "inputs": list(spec.get("inputs") or []),
                    "contract_path": str(d / "contract.md"), "tests_path": str(d / "tests"),
                    "rejected": states.get(d.name, {}).get("rejection", ""),
                    **engine.review_view(s, d.name, states.get(d.name, {}).get("status"))})
    return out


# What needs the tech lead, most urgent first: a parked builder waits for an
# answer, a PR with a red CI is not ready to merge, a proven PR waits for a
# review, then the rest.
NEEDS = ("question", "ci", "review", "unproven", "changed", "approve", "error", "warning")


def needs_you(specs: list[dict], pending: list[dict], run_waits: bool = False) -> list[dict]:
    """`run_waits`: a run is there and starts the agents the plan's limit stopped again by itself."""
    items = []
    for v in specs:
        sid, status = v["id"], v["status"]
        if status == "parked":
            held = (v.get("criteria_check") or {}).get("held_back")
            items.append({"kind": "question", "id": sid, "text": v["question"] or "",
                          "commands": [f'answer {sid} "<your answer>"',
                                       *([f'answer {sid} "<your answer>" --as-is'] if held == "criteria" else []),
                                       *([f'open {sid} "<why>"'] if held else []), f'reject {sid} "<why>"']})
        elif status == "pr":
            kind = "review" if v["proven"] else "unproven"
            text = (f"{v['pr_label'] or 'PR'} · {v['passing']}/{v['total']} AC · review {v['review'].get('verdict', '-')}"
                    if v["proven"] else f"{v['pr_label'] or 'PR'} NOT PROVEN: {v['unproven_reason']}")
            items.append({"kind": kind, "id": sid, "text": text, "commands": [f"accept {sid}", f'reject {sid} "<why>"']})
            ci = v.get("ci") or {}
            if ci.get("state") == "fail" and not (run_waits and v.get("plan_limit")):  # the run repairs it by itself
                left = v["proven"] and ci.get("budget_left")
                items.append({"kind": "ci", "id": sid, "commands": [f'reject {sid} "<why>"'],
                              "text": f"{v['pr_label'] or 'PR'} · CI red: {', '.join(ci.get('failed') or []) or '?'} · "
                                      + ("the next run reruns or fixes it" if left
                                         else "the engine stops here: fix it on the PR's branch, or reject")})
        elif status == "changed":
            items.append({"kind": "changed", "id": sid, "text": v["detail"], "commands": [f"approve {sid}"]})
        elif status == "error":
            items.append({"kind": "error", "id": sid, "text": v["error"] or "", "commands": [f'reject {sid} "<why>"']})
        if v.get("could_not_start") and not (run_waits and v.get("plan_limit")):  # signed out, most often: the next run starts it again
            items.append({"kind": "error", "id": sid, "text": v["could_not_start"], "commands": ["run"]})
        if v.get("warning") and status not in {"changed", "merged", "rejected"}:
            items.append({"kind": "warning", "id": sid, "text": v["warning"].lstrip("⚠ "), "commands": []})
    for d in pending:
        text = (f"{len(d['questions'])} open question(s): approval is refused until they are settled" if d["questions"]
                else f"revised by the LLM · {d['revision']['changes']} change(s) · read the diff, then approve"
                if d.get("revision") else f"{len(d['criteria'])} AC · read the contract and its tests, then approve")
        items.append({"kind": "approve", "id": d["id"], "text": text, "commands": [] if d["questions"] else [f"approve {d['id']}"]})
    return sorted(items, key=lambda i: NEEDS.index(i["kind"]))


def stale_approval(s, st: dict) -> dict:
    """An approved spec whose contract or tests were edited afterwards shows as changed at
    once, not only when a run reaches it, so the tech lead approves it again
    first. Corrected settings show as they will be built. Only the view changes: the run
    records it when it gets there."""
    if st.get("status") == "approved" and st.get("hash") and s.draft(st["id"]).exists() and s.draft_changed(st):
        return {**st, "status": "changed"}
    return s.with_settings(st)


def sandbox_recipe(s) -> str | None:
    """The burner recipe the builders run in, or None. A malformed value is shown as written:
    `run` refuses it, and the monitor must keep showing what it can."""
    try:
        return s.builder_sandbox()
    except Exception:  # noqa: BLE001
        return str(s.cfg.get("builder_sandbox"))


def build_model(s, engine) -> dict:
    now = time.time()
    states = [stale_approval(s, st) for st in s.all_states() if st.get("id")]
    try:
        _, waiting = engine.schedule(s)
    except Exception:  # noqa: BLE001 - the monitor must keep showing what it can
        waiting = {}
    specs = sorted((spec_view(s, engine, st, waiting, now) for st in states),
                   key=lambda v: (v["order"], v["approved_at"]))
    counted = [v for v in specs if v["status"] != "rejected"]
    total = sum(v["total"] for v in counted)
    passing = sum(v["passing"] for v in counted)
    merged_crit = sum(v["total"] for v in counted if v["status"] == "merged")
    groups: dict[str, list[dict]] = {}
    for v in counted:
        groups.setdefault(v["group"], []).append(v)
    events = sorted(({"at": h.get("at", ""), "id": st["id"], "event": h.get("event", "")}
                     for st in states for h in st.get("history", [])
                     if not str(h.get("event", "")).endswith("agent exit 0")), key=lambda e: e["at"])[-200:]
    pending, run = drafts(s, engine, {st["id"]: st for st in states}), run_state(s)
    return {
        "project": s.root.name, "root": str(s.root), "base": s.base, "run": run, "specs": specs,
        "builder_sandbox": sandbox_recipe(s),
        "budget": engine.budget_view(s),  # the daily budget and today's spend, None without `daily_budget_usd`
        "drafts": pending, "needs_you": needs_you(specs, pending, bool(run.get("waits"))),
        "progress": passing / total if total else 0.0, "passing": passing, "total": total,
        "merged_progress": merged_crit / total if total else 0.0,
        "merged": sum(1 for v in counted if v["status"] == "merged"), "count": len(counted),
        "cost": sum(v["cost"] for v in specs), "tokens": engine.sum_tokens(v["tokens"] for v in specs),
        "groups": [{"id": g, "specs": vs, "progress": (sum(x["passing"] for x in vs) / max(1, sum(x["total"] for x in vs)))}
                   for g, vs in groups.items() if len(vs) > 1],
        "events": list(reversed(events)),
    }


def bar(fraction: float, width: int) -> str:
    fraction = max(0.0, min(1.0, fraction))
    cells = fraction * width
    full = int(cells)
    part = BLOCKS[int((cells - full) * 8)] if full < width else ""
    text = "█" * full + (part if part.strip() else "")
    return text + "░" * (width - len(text))


def stacked(done: float, proven: float, width: int) -> tuple[str, str, str]:
    """Three runs of a progress bar: merged (█), proven but not merged (▓), the rest (░)."""
    a = round(max(0.0, min(1.0, done)) * width)
    b = max(a, round(max(0.0, min(1.0, proven)) * width))
    return "█" * a, "▓" * (b - a), "░" * (width - b)


def clip(text: str, width: int) -> str:
    """Cut to width, keeping the padding that aligns columns."""
    return text if len(text) <= width else text[:max(0, width - 1)] + "…"


def fit(text: str, width: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[:max(0, width - 1)] + "…"


def spec_row(v: dict, width: int) -> str:
    tries = f"try {v['attempts']}/{v['max_attempts']}" if v["status"] in {"building", "pr", "parked", "resume", "error"} else ""
    crit = f"{bar(v['passing'] / v['total'], 8)} {v['passing']}/{v['total']} AC" if v["total"] else "no AC listed"
    cost = f"${v['cost']:.2f}" if v["cost"] else ""
    head = f"{v['glyph']} {fit(v['id'], 24):<24} {v['label']:<8} {tries:<9} {crit:<17} {cost:>6} {duration(v['elapsed']):>6}  "
    return head + fit(v["detail"], max(0, width - len(head)))


def pipeline(v: dict) -> str:
    parts = []
    for i, name in enumerate(STAGES):
        mark = "━━" if i <= v["stage"] else "──"
        parts.append(name if i == 0 else f" {mark} {name}")
    return "".join(parts)


def detail_lines(v: dict, width: int) -> list[str]:
    out = [pipeline(v)]
    crit = [f"{'✓' if c['ok'] else ('✗' if c['known'] else '·')} {c['id']} {c['text']}" for c in v["criteria"]]
    col = max(28, (width - 2) // 2)
    for i in range(0, len(crit), 2):
        pair = crit[i:i + 2]
        out.append("".join(fit(c, col - 2).ljust(col) for c in pair))
    if v["live"]:
        out.append(f"Agent: {fit(v['live'].get('activity', ''), width - 40)} · {ago(v['live_age'])} · step {v['live'].get('step', '')}")
    if v["question"] and v["status"] == "parked":
        out.append(f"Question: {v['question']}  → stip.py answer {v['id']} \"...\"")
    if v["error"] and v["status"] == "error":
        out.append(f"Error: {v['error']}")
    if v.get("warning"):
        out.append(f"Inputs: {v['warning'].lstrip('⚠ ')}: this spec started from the old text")
    if v["decisions"]:
        d = v["decisions"][-1]
        why = f" ({d['why']})" if d.get("why") else ""
        out.append(f"Decisions: {len(v['decisions'])} · last: {d.get('decision', '')}{why}")
    rv = v["review"]
    if rv:
        undone = rv.get("undone") or ("it broke the checks" if rv.get("note") else "")
        fix = " · fixed in one round" if rv.get("fixed") else (f" · fix undone, {undone}" if undone else "")
        out.append(f"Review: {rv.get('verdict', '')} · {v['findings']}{fix}")
    if v["pr"]:
        size = f" · {v['diff_lines']} lines" if v["diff_lines"] else ""
        out.append(f"PR: {v['pr']}{size}")
    ci = v.get("ci") or {}
    if ci.get("state", "none") != "none":
        marks = {"pass": "✓", "fail": "✗", "cancel": "✗", "pending": "·"}
        checks = "  ".join(f"{marks.get(c['bucket'], '-')} {c['name']}{'' if c['required'] or ci.get('counted') == 'all' else ' (not required)'}"
                           for c in ci["checks"])
        out.append(f"CI: {ci['state']} · {ci['reruns']} rerun(s) · {ci['fixes']} fix(es) · {checks}")
    return [clip(x, width) for x in out]


def event_line(e: dict, width: int) -> str:
    at = str(e.get("at", ""))[11:16]
    return clip(f"{at}  {fit(e.get('id', ''), 24):<24} {fit(e.get('event', ''), max(10, width - 32))}", width)


def render_plain(model: dict, width: int = 100) -> str:
    run = model["run"]
    lines = [f"stip · {model['project']} · {model['base']}    {run['label']} · ${model['cost']:.2f}",
             f"Project {''.join(stacked(model['merged_progress'], model['progress'], 30))} "
             f"{round(model['progress'] * 100)} % proven · {round(model['merged_progress'] * 100)} % merged   "
             f"criteria {model['passing']}/{model['total']} · specs {model['merged']}/{model['count']} merged",
             "        █ merged  ▓ proven, waiting for your review  ░ to build"]
    for g in model["groups"]:
        lines.append(f"  {fit(g['id'], 24):<24} {bar(g['progress'], 20)} {round(g['progress'] * 100)} % ({len(g['specs'])} specs)")
    lines.append("")
    lines += [spec_row(v, width) for v in model["specs"]] or ["No approved spec yet: start with stip-define."]
    focus = next((v for v in model["specs"] if v["status"] == "building"), model["specs"][0] if model["specs"] else None)
    if focus:
        lines += ["", f"— {focus['id']}: {focus['title']}"] + detail_lines(focus, width)
    if model["events"]:
        lines += ["", "Events"] + [event_line(e, width) for e in model["events"][:8]]
    return "\n".join(clip(x, width) for x in lines)


# ---------- curses -----------------------------------------------------------

def pager(text: str) -> None:
    cmd = os.environ.get("PAGER") or ("less -R" if shutil.which("less") else "")
    if cmd:
        subprocess.run(cmd, shell=True, input=text, text=True)
    else:
        print(text)
        input("\n[enter] back")


def step_log(s, v: dict, step: int | None = None) -> str:
    steps = s.state_dir / v["id"] / "steps"
    found = sorted(steps.iterdir()) if steps.exists() else []
    if step is not None:
        found = [d for d in found if d.name.split("-", 1)[0].isdigit() and int(d.name.split("-", 1)[0]) == step]
    if not found:
        return "No step yet." if step is None else f"No step {step}."
    last = found[-1]
    lines = [f"{v['id']} · {last.name}", (last / "command.txt").read_text() if (last / "command.txt").exists() else "", ""]
    raw = (last / "output.txt").read_text() if (last / "output.txt").exists() else ""
    for line in raw.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            lines.append(line)
            continue
        if not isinstance(event, dict):
            continue
        for item in (event.get("message") or {}).get("content") or []:
            if item.get("type") == "text" and str(item.get("text", "")).strip():
                lines.append(f"[{event.get('type')}] {item['text'].strip()}")
            elif item.get("type") == "tool_use":
                lines.append(f"[tool] {item.get('name')} {json.dumps(item.get('input'), ensure_ascii=False)[:300]}")
        if event.get("type") == "result":
            lines.append(f"[result] {str(event.get('result', '')).strip()}")
    meta = read_json(last / "meta.json")
    if meta:
        lines += ["", f"[meta] {json.dumps(meta)}"]
    return "\n".join(lines)


def run_curses(s, engine) -> None:
    import curses
    import locale
    locale.setlocale(locale.LC_ALL, "")

    def app(scr) -> None:
        curses.curs_set(0)
        curses.use_default_colors()
        rich = curses.COLORS >= 256
        palette = {"amber": 214 if rich else curses.COLOR_YELLOW, "green": 78 if rich else curses.COLOR_GREEN,
                   "cyan": 80 if rich else curses.COLOR_CYAN, "red": 203 if rich else curses.COLOR_RED,
                   "magenta": 177 if rich else curses.COLOR_MAGENTA, "blue": 75 if rich else curses.COLOR_BLUE,
                   "orange": 208 if rich else curses.COLOR_YELLOW, "grey": 245 if rich else curses.COLOR_WHITE}
        pairs = {}
        for i, (name, colour) in enumerate(palette.items(), start=1):
            curses.init_pair(i, colour, -1)
            pairs[name] = curses.color_pair(i)
        dim, bold = pairs["grey"], curses.A_BOLD
        selected, message, message_at = 0, "", 0.0
        scr.timeout(1000)

        def put(y: int, x: int, text: str, attr: int = 0) -> None:
            h, w = scr.getmaxyx()
            if 0 <= y < h and x < w:
                try:
                    scr.addstr(y, x, text[:max(0, w - x - (1 if y == h - 1 else 0))], attr)
                except curses.error:
                    pass

        rules: set[int] = set()

        def rule(y: int, w: int, title: str = "", left: str = "├", right: str = "┤") -> None:
            rules.add(y)
            line = left + "─" + (f" {title} " if title else "") + "─" * w
            put(y, 0, line[:w - 1] + right, dim)
            if title:
                put(y, 2, f" {title} ", bold)

        while True:
            model = build_model(s, engine)
            specs = model["specs"]
            selected = max(0, min(selected, len(specs) - 1))
            h, w = scr.getmaxyx()
            scr.erase()
            rules.clear()
            run = model["run"]
            rule(0, w, f"stip · {model['project']} · {model['base']}", "╭", "╮")
            dot = {"running": ("●", pairs["green"]), "interrupted": ("●", pairs["red"])}.get(run["state"], ("○", dim))
            status = f" {dot[0]} {run['label']} · ${model['cost']:.2f} "
            put(0, max(2, w - len(status) - 2), status, dot[1] | bold)
            y = 1
            pct = round(model["progress"] * 100)
            put(y, 2, "Project ", bold)
            barw = max(10, min(40, w - 60))
            done, waiting_review, rest = stacked(model["merged_progress"], model["progress"], barw)
            put(y, 10, done, pairs["green"])
            put(y, 10 + len(done), waiting_review, pairs["amber"])
            put(y, 10 + len(done) + len(waiting_review), rest, dim)
            put(y, 11 + barw, f" {pct:>3} % proven · {round(model['merged_progress'] * 100)} % merged · "
                              f"criteria {model['passing']}/{model['total']} · specs {model['merged']}/{model['count']} merged")
            y += 1
            for g in model["groups"][:3]:
                put(y, 3, fit(g["id"], 22), dim)
                put(y, 27, bar(g["progress"], 16), pairs["cyan"])
                put(y, 44, f" {round(g['progress'] * 100):>3} % · {len(g['specs'])} specs", dim)
                y += 1
            rule(y, w, "Specs")
            y += 1
            detail_h = 9 if specs else 0
            avail = h - y - detail_h - 3
            list_h = max(1, min(len(specs) or 1, avail - 3))
            top = max(0, selected - list_h + 1)
            if not specs:
                put(y, 2, "No approved spec yet. Start with stip-define, then approve a contract.", dim)
            for i, v in enumerate(specs[top:top + list_h]):
                idx = top + i
                row = spec_row(v, w - 4)
                attr = curses.A_REVERSE if idx == selected else 0
                put(y + i, 1, "▶" if idx == selected else " ", pairs["amber"] | bold)
                put(y + i, 3, row, attr)
                put(y + i, 3, v["glyph"], pairs[v["colour"]] | bold | attr)
                put(y + i, 30, f"{v['label']:<8}", pairs[v["colour"]] | attr)
                if v["total"]:
                    put(y + i, 49, bar(v["passing"] / v["total"], 8), pairs["green" if v["passing"] == v["total"] else "amber"] | attr)
            y += list_h
            if specs:
                v = specs[selected]
                rule(y, w, f"{v['id']} · {fit(v['title'], w - len(v['id']) - 12)}")
                y += 1
                for i, line in enumerate(detail_lines(v, w - 4)[:detail_h - 1]):
                    if i == 0:
                        x = 2
                        for j, name in enumerate(STAGES):
                            done = j <= v["stage"]
                            if j:
                                put(y, x, " ━━ " if done else " ── ", pairs["amber"] if done else dim)
                                x += 4
                            put(y, x, name, (pairs[v["colour"]] | bold) if j == v["stage"] else (0 if done else dim))
                            x += len(name)
                    else:
                        colour = pairs["green"] if line.startswith("✓") else pairs["red"] if line.startswith("✗") else 0
                        if line.startswith("Agent:"):
                            colour = pairs["amber"]
                        elif line.startswith("Question:") or line.startswith("Error:"):
                            colour = pairs["orange"]
                        put(y + i, 2, line, colour)
                y += detail_h - 1
            rule(y, w, "Events")
            y += 1
            for i, e in enumerate(model["events"][:max(0, h - y - 1)]):
                put(y + i, 2, event_line(e, w - 4), dim if i else 0)
            keys = " ↑↓ select · d diff · l step log · o open PR · t try kit · q quit "
            if message and time.time() - message_at < 4:
                keys = f" {message} "
            for row in range(1, h - 1):
                if row not in rules:
                    put(row, 0, "│", dim)
                    put(row, w - 1, "│", dim)
            rule(h - 1, w, "", "╰", "╯")
            put(h - 1, 2, keys, dim)
            try:
                scr.addstr(h - 1, w - 1, "╯", dim)
            except curses.error:
                pass
            scr.refresh()
            ch = scr.getch()
            if ch in (ord("q"), 27):
                return
            if ch in (curses.KEY_DOWN, ord("j")):
                selected += 1
            elif ch in (curses.KEY_UP, ord("k")):
                selected -= 1
            elif specs and ch in (ord("d"), ord("l"), ord("t"), ord("o")):
                v = specs[selected]
                if ch == ord("o"):
                    if v["pr"].startswith("http"):
                        opener = "open" if sys.platform == "darwin" else "xdg-open"
                        subprocess.run([opener, v["pr"]], capture_output=True)
                        message, message_at = f"opened {v['pr']}", time.time()
                    else:
                        message, message_at = "no PR on GitHub for this spec", time.time()
                    continue
                if ch == ord("d"):
                    if not (v["worktree"] and Path(v["worktree"]).exists() and v["base_commit"]):
                        message, message_at = "no worktree for this spec", time.time()
                        continue
                    text = subprocess.run(["git", "-C", v["worktree"], "diff", "--stat", "--patch", v["base_commit"], "HEAD"],
                                          capture_output=True, text=True).stdout or "No change."
                elif ch == ord("l"):
                    text = step_log(s, v)
                else:
                    r = subprocess.run([sys.executable, str(s.dir / "stip.py"), "try", v["id"]], cwd=s.root,
                                       capture_output=True, text=True)
                    text = r.stdout + r.stderr
                curses.def_prog_mode()
                curses.endwin()
                pager(text)
                curses.reset_prog_mode()
                scr.refresh()

    curses.wrapper(app)


def main(s, engine, once: bool = False) -> None:
    if once or not sys.stdout.isatty():
        print(render_plain(build_model(s, engine), shutil.get_terminal_size((100, 40)).columns))
        return
    try:
        import curses  # noqa: F401
    except ImportError:
        print(render_plain(build_model(s, engine)))
        print("\n(curses is not available here: this is a snapshot. On Windows, use WSL or `pip install windows-curses`.)")
        return
    try:
        run_curses(s, engine)
    except KeyboardInterrupt:
        pass
