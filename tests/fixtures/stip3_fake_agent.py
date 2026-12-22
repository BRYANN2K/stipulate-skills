#!/usr/bin/env python3
"""A scripted stand-in for a builder or reviewer agent, for the Stip 3 engine tests.

The plan file (env FAKE_PLAN) maps a spec id to the list of builder actions,
one per call, and "review:<id>" to the reviewer's verdict. The agent works in
its current directory (the spec's worktree) and answers like `claude -p
--output-format json`. FAKE_USAGE (env, JSON) is the `usage` its result carries.

Given the prompt of `stip.py revise`, it plays the define agent instead, in the
project root: "define:<id>" in the plan is its action (default "apply"; "wait"
keeps it working until the file define.go appears beside the plan).

"meet" in the plan lists spec ids whose builders must run at the same time: a
builder of a listed spec leaves an arrival mark (<id>.arrived, beside the plan),
then waits until every listed spec has arrived or "meet_timeout" seconds pass
(default 30). Its line in calls.jsonl carries "met": true when all arrived,
false when it gave up. This proves that builds overlap without comparing
clocks. A spec not in the list, or a reviewer, does not wait and has no "met".
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

role = sys.argv[1]
prompt = sys.stdin.read()
sid = os.environ["STIP_SPEC"]
plan_path = Path(os.environ["FAKE_PLAN"])
plan = json.loads(plan_path.read_text())
mod = sid.replace("-", "_")
started = time.time()
met = None  # set by meet(): True when every listed builder arrived, False when this one gave up


def git(*args):
    subprocess.run(["git", *args], check=True, capture_output=True)


def meet():
    """Arrive, then wait for the builders of every spec listed in the plan's "meet"."""
    listed = plan.get("meet", [])
    if sid not in listed:
        return None
    plan_path.with_name(f"{sid}.arrived").write_text("")
    deadline = time.monotonic() + float(plan.get("meet_timeout", 30))
    while True:
        if all(plan_path.with_name(f"{other}.arrived").exists() for other in listed):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.05)


def reply(text, verdict):
    log = plan_path.with_name("calls.jsonl")
    line = {"sid": sid, "role": role, "start": started, "end": time.time(),
            "prompt_has_answer": "answered the question" in prompt,
            "ci_fix": "the PR's CI is red" in prompt, "undone": "was undone" in prompt}
    if met is not None:
        line["met"] = met
    with log.open("a") as f:
        f.write(json.dumps(line) + "\n")
    result = f"{text}\n\n{json.dumps(verdict)}" if verdict else text
    final = {"result": result, "total_cost_usd": 0.01, "session_id": f"fake-{sid}"}
    if os.environ.get("FAKE_USAGE"):
        final["usage"] = json.loads(os.environ["FAKE_USAGE"])
    if "--stream" in sys.argv:  # like claude -p --output-format stream-json --verbose
        print(json.dumps({"type": "system", "subtype": "init"}), flush=True)
        print(json.dumps({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Edit", "input": {"file_path": f"{os.getcwd()}/src/{mod}.py"}}]}}), flush=True)
        print(json.dumps({"type": "result", **final}))
    else:
        print(json.dumps(final))
    sys.exit(0)


def write_code(value, docs=True, commit=True):
    Path("src").mkdir(exist_ok=True)
    Path(f"src/{mod}.py").write_text(f"def answer():\n    return {value}\n")
    if docs:
        Path("docs").mkdir(exist_ok=True)
        with open(f"docs/{mod}.md", "a") as f:
            f.write(f"{sid}: call answer().\n")
    if commit:
        git("add", "-A")
        git("commit", "-q", "-m", f"feat({sid}): answer {value}")


if "You are revising the draft" in prompt:  # the define agent of `stip.py revise`
    import re
    action = plan.get(f"define:{sid}", "apply")
    draft = Path(".stip/drafts") / sid
    with (draft / "contract.md").open("a") as f:
        f.write("- AC-9: revised.\n")
    (draft / "tests" / "extra_test.py").write_text("raise SystemExit('not built yet')\n")
    if action == "outside":  # also touches the checkout: a clean tracked file, a new staged one, a file with the human's work
        Path("README.md").write_text("# rewritten by the agent\n")
        Path("new.txt").write_text("new\n")
        git("add", "new.txt")
        Path("wip.txt").write_text("the agent's words\n")
    if action == "wait":  # a long revision: says it started, then works until the test lets it end
        plan_path.with_name("define.started").write_text("")
        deadline = time.time() + 60
        while not plan_path.with_name("define.go").exists() and time.time() < deadline:
            time.sleep(0.05)
    ids = sorted(set(re.findall(r"^- (c\d+) \(", prompt, re.M)), key=lambda c: int(c[1:]))
    answer = {"comments": [{"id": c, "applied": True, "outcome": f"did {c}"} for c in ids]}
    reply("Revised.", None if action == "nojson" else answer)

if role == "reviewer":
    verdict = plan.get(f"review:{sid}", "ok")
    if "Diff of the CI fix alone" in prompt:  # the review of a CI fix has its own verdict
        verdict = plan.get(f"ci-review:{sid}", "ok")
    severity = {"changes": "medium", "ok-medium": "medium", "ok-low": "low"}.get(verdict)
    findings = [{"where": f"src/{mod}.py:2", "problem": "magic number", "severity": severity}] if severity else []
    reply("Reviewed.", {"verdict": verdict.split("-")[0], "findings": findings})

counter = plan_path.with_name(f"{sid}.count")
n = int(counter.read_text()) if counter.exists() else 0
counter.write_text(str(n + 1))
actions = plan.get(sid, ["right"])
action = actions[min(n, len(actions) - 1)]
time.sleep(float(plan.get("delay", 0)))
met = meet()

if action.startswith("merged-below:"):  # builds it right while the human merges the spec below
    below = Path.cwd().parents[1] / "state" / f"{action.split(':', 1)[1]}.json"
    below.write_text(json.dumps({**json.loads(below.read_text()), "status": "merged"}))
    action = "right"

if action == "right":
    write_code(42)
    reply("Built it.", {"status": "done", "decisions": [{"decision": "answer() returns 42", "why": "the contract asks for it"}]})
if action == "wrong":
    write_code(0)
    reply("Tried.", {"status": "done", "decisions": []})
if action == "fixbreak":
    write_code(-1)
    reply("Fixed the magic number.", {"status": "done", "decisions": []})
if action == "nodocs":
    write_code(42, docs=False)
    reply("Built it, no docs.", {"status": "done", "decisions": []})
if action == "dirty":
    write_code(42, commit=False)
    reply("Built it, forgot to commit.", {"status": "done", "decisions": []})
if action == "nojson":
    write_code(42)
    reply("Built it and said nothing structured.", None)
if action == "tamper":
    for p in Path(f"tests/acceptance/{sid}").glob("*_test.py"):
        p.write_text("print('always green')\n")
    Path(f"tests/acceptance/{sid}/extra_test.py").write_text("print('added')\n")
    git("add", "-A")
    git("commit", "-q", "-m", "test: make it pass")
    reply("Made the tests pass.", {"status": "done", "decisions": []})
if action == "inputs":  # builds it right, but also edits the tech lead's project inputs
    write_code(42, commit=False)
    for name in ("DESIGN.md", "SPEC.md"):
        if Path(name).exists():
            with open(name, "a") as f:
                f.write("\nEdited by the builder.\n")
    Path("AGENTS.md").unlink(missing_ok=True)
    Path("design").mkdir(exist_ok=True)
    Path("design/new.png").write_bytes(b"\x89PNG")
    git("add", "-A")
    git("commit", "-q", "-m", "feat: answer, and tidy the project files")
    reply("Built it and tidied the project files.", {"status": "done", "decisions": []})
if action.startswith("cifix"):  # a CI fix on an open PR: the marker the fake CI looks for
    body = "def answer():\n    return 42\n# ci ok\n"
    if action == "cifix-break":
        body = "def answer():\n    return 0\n# ci ok\n"
    Path(f"src/{mod}.py").write_text(body)
    if action == "cifix-outside-only":
        git("checkout", "-q", "--", f"src/{mod}.py")
        Path("lint.cfg").write_text("checks: off\n")
    git("add", "-A")
    git("commit", "-q", "-m", f"fix({sid}): make the CI green")
    reply("Fixed the CI.", {"status": "done", "decisions": []})
if action == "cipark":
    Path(f"src/{mod}.py").write_text("def answer():\n    return 42\n# half a fix\n")
    reply("Blocked.", {"status": "park", "decisions": [], "question": "The CI needs a secret. Recommended: add it."})
if action == "park":
    reply("Blocked.", {"status": "park", "decisions": [], "question": "Return 42 or 43? Recommended: 42."})
if action == "hang":
    child = subprocess.Popen(["sleep", "300"])
    plan_path.with_name(f"{sid}.child").write_text(str(child.pid))
    time.sleep(300)
raise SystemExit(f"unknown action {action}")
