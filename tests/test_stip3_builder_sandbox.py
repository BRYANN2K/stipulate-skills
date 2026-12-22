"""Unit tests for the sandboxed builder: the edges the acceptance tests leave out."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_stip3_engine import CI_GH, Lab  # noqa: E402

# A fake `burner run dev/agent-dev`. FAKE_SANDBOX_MODES is a comma-separated list, one mode per call
# (the last one repeats):
#   right     a patch that writes the answer, reply.json, summary.md and a report with a cost
#   wrong     a patch that writes a wrong answer
#   break     a patch that turns the right answer into a wrong one (for a review fix)
#   repair    a patch that turns the wrong answer into the right one (for the attempt after `wrong`)
#   summary   the right patch, no reply.json
#   nopatch   no changes.patch at all, and a report that lists none
#   lost      no changes.patch, and a report that lists it
#   counted   no changes.patch, and a report whose metrics.files_changed is 2
#   empty     an empty changes.patch
#   old       the right patch and reply in <run folder>/artifacts/, where burner does not write them
#   linksum   the right patch and reply.json, and summary.md as a link to FAKE_OUTSIDE/summary.md
#   dirpatch  a folder named changes.patch
#   badreport the right patch and reply, and a report.json that is not JSON
#   nodone    no done event, a line on stderr, exit 5
#   noreport  a done event without a report
#   refuse    like the real CLI given a flag it does not know: a note, the error, the usage, exit 2
#   crash2    exit 2 with no done event and no usage listing: a crash, or a refusal said another way
#   exit2     exit 2 after a done event with a report: a run, not a refusal
#   hang      never ends
#   park      no patch, a reply that parks
#   cifix     a patch that adds the marker the fake CI looks for
#
# It is also a fake `burner exec APP --cmd CMD ... --json`, which the engine runs the checks of a sandboxed
# spec with: CMD runs with `sh -c` in a copy of APP, never in APP, and the result is one JSON object on stdout.
# These calls are logged apart, in FAKE_BURNER_LOG + ".exec", so the `run` calls keep their own count.
# FAKE_EXEC_MODES is a comma-separated list, one mode per `exec` call (the last one repeats):
#   ok        run the command and print its result
#   pretty    the same result on several lines, after a line that is not JSON
#   fail      burner cannot start a sandbox: a note and the error on stderr, exit 3 (not ready)
#   install   the dependencies of the copy do not install: the error on stderr, exit 4 (run failed)
#   lockfile  `install` while the copy's src/ holds the wrong answer, else `ok`: the builder's own change is the cause
#   noexec    an old burner without `exec`: the error, its usage listing, exit 2
#   nojson    exit 0 and no result
#   nocode    a result without an exit code
#   timeout   a result that says the command was stopped at its time limit, with no exit code
FAKE_BURNER = r"""#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
args = sys.argv[1:]
if args[:1] == ["exec"]:
    import shutil, subprocess, tempfile
    elog = Path(os.environ["FAKE_BURNER_LOG"] + ".exec")
    n = len(elog.read_text().splitlines()) if elog.exists() else 0
    with elog.open("a") as f:
        f.write(json.dumps({"argv": args, "agent": os.environ.get("STIP_AGENT")}) + "\n")
    emodes = os.environ.get("FAKE_EXEC_MODES", "ok").split(",")
    emode = emodes[min(n, len(emodes) - 1)]
    if emode == "fail":
        print("recipe catalog updated: a \u2192 b", file=sys.stderr)
        print("sbx: not logged in", file=sys.stderr)
        sys.exit(3)
    if emode == "lockfile":
        src = "".join(p.read_text() for p in Path(args[1], "src").glob("*.py"))
        emode = "install" if "return 0" in src else "ok"
    if emode == "install":
        print("npm ci: package.json and package-lock.json are not in sync", file=sys.stderr)
        sys.exit(4)
    if emode == "noexec":
        print("burner: unknown command \"exec\"", file=sys.stderr)
        print("usage: burner <command> [flags]", file=sys.stderr)
        sys.exit(2)
    # like the real CLI, `exec` knows these flags and no other: it has no --yes
    known = {"--cmd": 1, "--app-install": 1, "--app-env": 1, "--timeout-min": 1, "--runs-dir": 1, "--dry-run": 0, "--json": 0}
    rest, opts, apps = args[1:], {}, []
    while rest:
        flag = rest.pop(0)
        if flag in known:
            opts[flag] = rest.pop(0) if known[flag] else True
        elif flag.startswith("-"):
            print(f"lab exec: error: unrecognized arguments: {flag}", file=sys.stderr)
            print("usage: lab exec [-h] --cmd CMD [--timeout-min N] [--runs-dir DIR] [--json] APP", file=sys.stderr)
            sys.exit(2)
        else:
            apps.append(flag)
    if len(apps) != 1 or "--cmd" not in opts or "--json" not in opts or not opts.get("--timeout-min", "1").isdigit():
        print("lab exec: error: bad arguments", file=sys.stderr)
        print("usage: lab exec [-h] --cmd CMD [--timeout-min N] [--runs-dir DIR] [--json] APP", file=sys.stderr)
        sys.exit(2)
    if emode == "nojson":
        print("the sandbox is gone")
        sys.exit(0)
    app, cmd = Path(apps[0]), opts["--cmd"]
    if str(app) in cmd or str(app.resolve()) in cmd:
        print("the command names a host path, which does not exist in the sandbox", file=sys.stderr)
        sys.exit(2)
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "workspace"
        shutil.copytree(app, ws, ignore=shutil.ignore_patterns(".git"))
        p = subprocess.run(["sh", "-c", cmd], cwd=ws, capture_output=True, text=True, timeout=300)
    result = {"schema_version": "1", "command": cmd, "exit_code": p.returncode, "timed_out": False,
              "seconds": 0.1, "output_tail": (p.stdout + p.stderr)[-4000:]}
    if emode == "nocode":
        del result["exit_code"]
    if emode == "timeout":
        result.update(exit_code=None, timed_out=True)
    if emode == "pretty":
        print("recipe catalog updated: a \u2192 b")
    print(json.dumps(result, indent=2 if emode == "pretty" else None))
    sys.exit(0)
log = Path(os.environ["FAKE_BURNER_LOG"])
calls = len(log.read_text().splitlines()) if log.exists() else 0
with log.open("a") as f:
    f.write(json.dumps({"argv": args, "agent": os.environ.get("STIP_AGENT")}) + "\n")
modes = os.environ.get("FAKE_SANDBOX_MODES", "right").split(",")
mode = modes[min(calls, len(modes) - 1)]
runs = Path(args[args.index("--runs-dir") + 1])
sid = runs.parent.name
mod = sid.replace("-", "_")
print("not json at all", flush=True)
print(json.dumps({"type": "step", "name": "agent"}), flush=True)
if mode == "hang":
    time.sleep(600)
if mode == "nodone":
    print("sbx: the sandbox died", file=sys.stderr)
    sys.exit(5)
if mode == "refuse":
    print("recipe catalog updated: a \u2192 b", file=sys.stderr)
    print("flag provided but not defined: -bogus", file=sys.stderr)
    print("Usage of run:\n  -agent string\n    \t (default \"claude\")\n  -yes\n    \t", file=sys.stderr)
    print("usage: burner run <recipe> [flags]", file=sys.stderr)
    sys.exit(2)
if mode == "crash2":
    print("panic: runtime error: index out of range", file=sys.stderr)
    print("goroutine 1 [running]:", file=sys.stderr)
    print("main.run(0x1400011e000)", file=sys.stderr)
    print("\t/src/cmd/burner/run.go:88 +0x1c4", file=sys.stderr)
    sys.exit(2)
if mode == "noreport":
    print(json.dumps({"type": "done", "exit_code": 1}), flush=True)
    sys.exit(1)
run_dir = runs / f"run-{calls + 1}"
art = run_dir / "artifacts" if mode == "old" else run_dir / "workspace" / "evidence" / "artifacts"
art.mkdir(parents=True)


def new_file(path, text):
    lines = text.splitlines()
    return (f"diff --git a/{path} b/{path}\nnew file mode 100644\n--- /dev/null\n+++ b/{path}\n"
            f"@@ -0,0 +1,{len(lines)} @@\n" + "".join(f"+{x}\n" for x in lines))


value = {"wrong": 0}.get(mode, 42)
patch = new_file(f"src/{mod}.py", f"def answer():\n    return {value}\n") + new_file(f"docs/{mod}.md", f"# {sid}\n")
if mode == "break":
    patch = (f"diff --git a/src/{mod}.py b/src/{mod}.py\n--- a/src/{mod}.py\n+++ b/src/{mod}.py\n"
             "@@ -1,2 +1,2 @@\n def answer():\n-    return 42\n+    return -1\n")
if mode == "repair":
    patch = (f"diff --git a/src/{mod}.py b/src/{mod}.py\n--- a/src/{mod}.py\n+++ b/src/{mod}.py\n"
             "@@ -1,2 +1,2 @@\n def answer():\n-    return 0\n+    return 42\n")
if mode == "cifix":
    patch = (f"diff --git a/src/{mod}.py b/src/{mod}.py\n--- a/src/{mod}.py\n+++ b/src/{mod}.py\n"
             "@@ -1,2 +1,3 @@\n def answer():\n     return 42\n+# ci ok\n")
if mode == "empty":
    patch = ""
has_patch = mode not in ("nopatch", "park", "lost", "counted", "dirpatch")
if has_patch:
    (art / "changes.patch").write_text(patch)
if mode == "dirpatch":
    (art / "changes.patch").mkdir()
if mode == "linksum":
    (art / "summary.md").symlink_to(Path(os.environ["FAKE_OUTSIDE"]) / "summary.md")
else:
    (art / "summary.md").write_text("Wrote answer().\n")
reply = {"status": "done", "decisions": [{"decision": f"sandbox call {calls + 1}", "why": "asked"}]}
if mode == "park":
    reply = {"status": "park", "decisions": [], "question": "Return 42 or 43? Recommended: 42."}
if mode != "summary":
    (art / "reply.json").write_text(json.dumps(reply))
listed = ["summary.md", "reply.json"] + (["changes.patch"] if has_patch or mode == "lost" else [])
(run_dir / "report.json").write_text("not json" if mode == "badreport" else json.dumps({
    "metrics": {"cost_usd": 0.25, "files_changed": 2 if has_patch or mode == "counted" else 0},
    "artifacts": [{"path": f"artifacts/{n}"} for n in listed]}))
(run_dir / "report.md").write_text("# report\n")
print(json.dumps({"type": "done", "report": "ignored: an earlier done event"}), flush=True)
print(json.dumps({"type": "done", "report": str(run_dir / "report.md")}), flush=True)
if mode == "exit2":
    sys.exit(2)
"""


class BuilderSandboxUnitTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.bin_dir = self.tmp / "bin"
        self.bin_dir.mkdir()
        (self.bin_dir / "burner").write_text(FAKE_BURNER)
        (self.bin_dir / "burner").chmod(0o755)
        self.log = self.tmp / "burner.jsonl"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def lab(self, modes: str = "right", **cfg) -> Lab:
        lab = Lab(self.tmp, **{"builder_sandbox": "dev/agent-dev", **cfg})
        lab.env["PATH"] = f"{self.bin_dir}{os.pathsep}{lab.env.get('PATH', '')}"
        lab.env["FAKE_BURNER_LOG"] = str(self.log)
        lab.env["FAKE_SANDBOX_MODES"] = modes
        return lab

    def burner_calls(self) -> list[dict]:
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def step(self, lab: Lab, name: str) -> Path:
        return next((lab.root / ".stip/state/alpha/steps").glob(f"*-{name}"))

    def builder_calls(self, lab: Lab) -> list[dict]:
        return [c for c in lab.calls() if c.get("role") == "builder"]

    def test_the_step_keeps_its_record(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["status"], "pr", st.get("history"))
        step = self.step(lab, "build-1")
        command = (step / "command.txt").read_text()
        self.assertIn("run dev/agent-dev --target", command)
        self.assertIn(str(step / "prompt.md"), command)
        output = (step / "output.txt").read_text()
        self.assertIn('"type": "done"', output)
        meta = json.loads((step / "meta.json").read_text())
        self.assertEqual((meta["role"], meta["kind"], meta["cost_usd"], meta["exit"]), ("builder", "build-1", 0.25, 0))
        self.assertEqual(meta["sandbox"]["recipe"], "dev/agent-dev")
        self.assertIsNone(meta["sandbox"]["error"])
        self.assertTrue(Path(meta["sandbox"]["patch"]).is_file())
        # the runs live in the spec's state, and the builder's process is marked as an agent
        call = self.burner_calls()[0]
        runs = Path(call["argv"][call["argv"].index("--runs-dir") + 1])
        self.assertEqual(runs.resolve(), (lab.root / ".stip/state/alpha/sandbox").resolve())
        self.assertEqual(call["agent"], "builder")
        self.assertEqual(st["decisions"][0]["decision"], "sandbox call 1")

    def test_the_prompt_of_a_sandboxed_builder_asks_for_no_commit(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.stip("run")
        prompt = (self.step(lab, "build-1") / "prompt.md").read_text()
        for asked in ("commit everything", "small commits"):  # burner forbids it: a builder parked on the contradiction
            self.assertNotIn(asked, prompt)
        self.assertIn("Stip takes them as a patch and commits them on branch bot/alpha", prompt)
        self.assertNotIn("{", prompt.split("End your reply")[0])

    def test_the_reviewer_stays_on_the_host(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.stip("run")
        self.assertEqual([c["role"] for c in lab.calls()], ["reviewer"])
        self.assertEqual(len(self.burner_calls()), 1)

    def test_no_reply_json_falls_back_on_the_summary(self):
        lab = self.lab("summary")
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertTrue(st["proven"])
        self.assertEqual(st.get("decisions", []), [])

    def test_a_missing_or_empty_patch_changes_nothing(self):
        lab = self.lab("nopatch,empty,right")
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["attempts"], 3)
        self.assertTrue(st["proven"])
        # neither is a sandbox failure: the attempt is red because the engine's tests say so
        for n in (2, 3):
            prompt = (self.step(lab, f"build-{n}") / "prompt.md").read_text()
            self.assertNotIn("Nothing of your last attempt reached the worktree", prompt)
            self.assertNotIn("the sandbox patch", prompt)
            self.assertIn("the engine ran the checks and they failed", prompt)
        self.assertIsNone(json.loads((self.step(lab, "build-1") / "meta.json").read_text())["sandbox"]["error"])

    def sandbox_of(self, lab: Lab, name: str) -> dict:
        return json.loads((self.step(lab, name) / "meta.json").read_text())["sandbox"]

    def check_missing(self, mode: str) -> None:
        lab = self.lab(f"{mode},right")
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["attempts"], 2)
        self.assertTrue(st["proven"])
        box = self.sandbox_of(lab, "build-1")
        self.assertEqual(box["error"], "the sandbox patch is missing: "
                         + str(Path(box["run_dir"]) / "workspace/evidence/artifacts/changes.patch"))
        self.assertIsNone(box["patch"])
        self.assertIn(box["error"], (self.step(lab, "build-2") / "prompt.md").read_text())
        # the reply beside a lost patch is not the step's reply: its decision is not recorded
        self.assertEqual([d["decision"] for d in st["decisions"]], ["sandbox call 2"])

    def test_a_patch_the_report_lists_and_that_is_missing_is_a_red_attempt(self):
        self.check_missing("lost")

    def test_a_patch_the_report_counts_and_that_is_missing_is_a_red_attempt(self):
        self.check_missing("counted")

    def test_the_old_artifacts_folder_is_not_read(self):
        lab = self.lab("old,right")
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["attempts"], 2)
        self.assertIn("the sandbox patch is missing:", self.sandbox_of(lab, "build-1")["error"])
        self.assertEqual([d["decision"] for d in st["decisions"]], ["sandbox call 2"])

    def test_a_linked_summary_beside_a_good_patch_applies_nothing(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        (outside / "summary.md").write_text("host-file-marker\n")
        lab = self.lab("linksum,right")
        lab.env["FAKE_OUTSIDE"] = str(outside)
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["attempts"], 2)
        box = self.sandbox_of(lab, "build-1")
        self.assertEqual(box["error"], "the sandbox left a link instead of a file: "
                         + str(Path(box["run_dir"]) / "workspace/evidence/artifacts/summary.md"))
        self.assertIsNone(box["patch"])
        self.assertEqual([d["decision"] for d in st["decisions"]], ["sandbox call 2"])
        self.assertNotIn("host-file-marker", json.dumps(st))

    def test_a_folder_in_place_of_the_patch_is_not_read(self):
        lab = self.lab("dirpatch,right")
        lab.spec("alpha")
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["attempts"], 2)
        self.assertIn("the sandbox left a link instead of a file:", self.sandbox_of(lab, "build-1")["error"])

    def test_a_patch_is_applied_when_the_report_cannot_be_read(self):
        lab = self.lab("badreport")
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["attempts"], 1)
        self.assertTrue(st["proven"])
        box_meta = json.loads((self.step(lab, "build-1") / "meta.json").read_text())
        self.assertEqual(box_meta["cost_usd"], 0)
        self.assertIsNone(box_meta["sandbox"]["error"])

    def test_no_done_event_is_a_red_attempt_with_its_reason(self):
        lab = self.lab("nodone,right")
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["attempts"], 2)
        self.assertTrue(st["proven"])
        prompt = (self.step(lab, "build-2") / "prompt.md").read_text()
        self.assertIn("the sandbox gave no report: burner gave no done event (exit 5)", prompt)
        self.assertIn("sbx: the sandbox died", prompt)
        meta = json.loads((self.step(lab, "build-1") / "meta.json").read_text())
        self.assertIn("the sandbox gave no report", meta["sandbox"]["error"])
        self.assertEqual(meta["cost_usd"], 0)
        self.assertEqual(self.builder_calls(lab), [])

    def test_the_public_machine_flags_are_passed(self):
        lab = self.lab()
        lab.spec("alpha")
        lab.stip("run")
        argv = self.burner_calls()[0]["argv"]
        self.assertIn("--yes", argv)
        self.assertIn("--json", argv)
        self.assertNotIn("--events", argv)
        self.assertNotIn("--events", (self.step(lab, "build-1") / "command.txt").read_text())

    def test_a_refused_build_step_parks_the_spec_at_once(self):
        lab = self.lab("refuse,right")
        lab.spec("alpha", max_attempts=4)
        lab.stip("run", check=False)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"]), ("parked", 1), st.get("history"))
        self.assertEqual(st["question"], "burner refused the run (exit 2): flag provided but not defined: -bogus")
        self.assertEqual(len(self.burner_calls()), 1)
        meta = json.loads((self.step(lab, "build-1") / "meta.json").read_text())
        self.assertEqual(meta["sandbox"]["error"], st["question"])
        self.assertIn("usage: burner run", (self.step(lab, "build-1") / "output.txt").read_text())

    def test_exit_2_without_a_usage_listing_parks_and_says_it_may_be_a_crash(self):
        lab = self.lab("crash2,right")
        lab.spec("alpha", max_attempts=4)
        lab.stip("run", check=False)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"]), ("parked", 1), st.get("history"))
        self.assertEqual(len(self.burner_calls()), 1)
        question = st["question"]
        self.assertTrue(question.startswith("burner refused the run (exit 2, no usage listing: burner may have "
                                            "crashed; see "), question)
        self.assertIn(f"{self.step(lab, 'build-1').name}/output.txt", question)
        # not only the last line, which may say nothing: the last lines, the panic among them
        self.assertIn("panic: runtime error: index out of range", question)
        self.assertIn("run.go:88", question)

    def test_exit_2_with_a_done_event_is_not_a_refusal(self):
        lab = self.lab("exit2")
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertTrue(st["proven"])
        self.assertEqual(st["attempts"], 1)

    def test_a_done_event_without_a_report_is_a_red_attempt(self):
        lab = self.lab("noreport,right")
        lab.spec("alpha")
        lab.stip("run")
        self.assertEqual(lab.state("alpha")["attempts"], 2)
        self.assertIn("the sandbox gave no report: burner ended without a report",
                      (self.step(lab, "build-2") / "prompt.md").read_text())

    def test_a_timeout_is_a_red_attempt_with_its_reason(self):
        lab = self.lab("hang,right", step_timeout_s=2)
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["attempts"], 2)
        self.assertTrue(st["proven"])
        self.assertIn("the sandbox gave no report: burner ran longer than the step timeout",
                      (self.step(lab, "build-2") / "prompt.md").read_text())

    def test_a_wrong_patch_is_applied_and_the_checks_decide(self):
        lab = self.lab("wrong")
        lab.spec("alpha", max_attempts=2)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["status"], "pr")
        self.assertFalse(st["proven"])
        self.assertEqual(st["attempts"], 2)
        self.assertGreaterEqual(st["cost_usd"], 0.5)
        self.assertIn("return 0", lab.git("show", f"{st['branch']}:src/alpha.py"))

    def test_a_park_from_the_sandbox_parks_the_spec(self):
        lab = self.lab("park")
        lab.spec("alpha")
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(st["status"], "parked")
        self.assertIn("42 or 43", st["question"])

    def test_the_review_fix_runs_in_the_sandbox_and_a_breaking_one_is_undone(self):
        lab = self.lab("right,break")
        lab.spec("alpha")
        lab.plan(**{"review:alpha": "changes"})
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual(len(self.burner_calls()), 2)
        self.assertEqual(self.builder_calls(lab), [])
        self.assertIn("A fresh reviewer read the diff", (self.step(lab, "fix") / "prompt.md").read_text())
        self.assertFalse(st["review"]["fixed"])
        self.assertTrue(st["proven"])
        self.assertIn("return 42", lab.git("show", f"{st['branch']}:src/alpha.py"))

    def test_a_review_fix_lost_in_the_sandbox_is_not_counted_as_fixed(self):
        lab = self.lab("right,nodone")
        lab.spec("alpha")
        lab.plan(**{"review:alpha": "changes"})
        lab.stip("run")
        st = lab.state("alpha")
        self.assertTrue(st["proven"])
        self.assertFalse(st["review"]["fixed"])
        self.assertIn("the sandbox gave no report", st["review"]["undone"])
        self.assertIn("the fix round was lost", st["review"]["note"])
        # the round is spent once: one build and one fix, no retry, and the green build is kept
        self.assertEqual(len(self.burner_calls()), 2)
        self.assertEqual(self.builder_calls(lab), [])
        self.assertEqual(st["attempts"], 1)
        events = [str(h) for h in st.get("history", [])]
        self.assertEqual(sum("review fix undone" in e for e in events), 1, events)
        self.assertFalse(any("review fix kept" in e for e in events), events)
        self.assertIn("return 42", lab.git("show", f"{st['branch']}:src/alpha.py"))

    def test_a_ci_fix_runs_in_the_sandbox_and_a_lost_one_tells_the_next(self):
        gh_dir = self.tmp / "gh"
        (gh_dir / "bin").mkdir(parents=True)
        (gh_dir / "bin" / "gh").write_text(CI_GH)
        (gh_dir / "bin" / "gh").chmod(0o755)
        subprocess.run(["git", "init", "-q", "--bare", str(gh_dir / "origin.git")], check=True)
        (gh_dir / "ci.json").write_text(json.dumps({"required": ["test"], "checks": [
            {"name": "test", "bucket": "marker", "link": "https://ci.example.invalid/build/1"}]}))
        lab = self.lab("right,nodone,cifix", ci_poll_s=0.1, ci_wait_s=20)
        lab.env.update(PATH=f"{gh_dir / 'bin'}{os.pathsep}{lab.env['PATH']}", CI_GH_DIR=str(gh_dir))
        lab.git("remote", "add", "origin", str(gh_dir / "origin.git"))
        lab.git("push", "-q", "origin", "dev")
        lab.spec("alpha", max_attempts=3)
        lab.stip("run")
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"], st["ci"]["state"], st["ci"]["fixes"]), ("pr", 3, "pass", 1),
                         st.get("history"))
        self.assertEqual(len(self.burner_calls()), 3)
        self.assertEqual(self.builder_calls(lab), [])
        self.assertIn("Your last CI fix was undone: the sandbox gave no report",
                      (self.step(lab, "ci-fix-3") / "prompt.md").read_text())
        on_origin = subprocess.run(["git", "--git-dir", str(gh_dir / "origin.git"), "show", "bot/alpha:src/alpha.py"],
                                   capture_output=True, text=True).stdout
        self.assertIn("# ci ok", on_origin)

    def test_a_refused_ci_fix_parks_the_spec_at_once(self):
        gh_dir = self.tmp / "gh"
        (gh_dir / "bin").mkdir(parents=True)
        (gh_dir / "bin" / "gh").write_text(CI_GH)
        (gh_dir / "bin" / "gh").chmod(0o755)
        subprocess.run(["git", "init", "-q", "--bare", str(gh_dir / "origin.git")], check=True)
        (gh_dir / "ci.json").write_text(json.dumps({"required": ["test"], "checks": [
            {"name": "test", "bucket": "marker", "link": "https://ci.example.invalid/build/1"}]}))
        lab = self.lab("right,refuse,cifix", ci_poll_s=0.1, ci_wait_s=20)
        lab.env.update(PATH=f"{gh_dir / 'bin'}{os.pathsep}{lab.env['PATH']}", CI_GH_DIR=str(gh_dir))
        lab.git("remote", "add", "origin", str(gh_dir / "origin.git"))
        lab.git("push", "-q", "origin", "dev")
        lab.spec("alpha", max_attempts=5)
        lab.stip("run", check=False)
        st = lab.state("alpha")
        self.assertEqual((st["status"], st["attempts"]), ("parked", 2), st.get("history"))
        self.assertTrue(st["question"].startswith("burner refused the run"), st["question"])
        self.assertIn("flag provided but not defined: -bogus", st["question"])
        self.assertTrue(st["ci"]["parked"])
        self.assertEqual(len(self.burner_calls()), 2)

    def test_a_draft_revision_is_not_a_builder_step(self):
        lab = self.lab()
        lab.spec("alpha", approve=False)
        lab.stip("comment", "alpha", "--line", "4", "say why")
        lab.stip("revise", "alpha")
        self.assertEqual(self.burner_calls(), [])
        self.assertEqual(len(self.builder_calls(lab)), 1)

    def test_a_value_that_is_not_a_recipe_is_refused(self):
        for bad in ("--help", ["dev/agent-dev"], 3):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as tmp:
                self.tmp = Path(tmp)
                lab = self.lab(builder_sandbox=bad)
                lab.spec("alpha")
                p = lab.stip("run", check=False)
                self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
                self.assertIn("builder_sandbox in .stip/config.json must be a burner recipe id", p.stderr)
                self.assertEqual(lab.calls() + self.burner_calls(), [])
                self.assertEqual(lab.git("branch", "--list", "bot/alpha"), "")

    def test_an_empty_value_runs_on_the_host(self):
        lab = self.lab(builder_sandbox="")
        lab.spec("alpha")
        lab.stip("run")
        self.assertEqual(self.burner_calls(), [])
        self.assertEqual(len(self.builder_calls(lab)), 1)
        self.assertIsNone(json.loads(lab.stip("status", "--json").stdout)["builder_sandbox"])
        prompt = (self.step(lab, "build-1") / "prompt.md").read_text()
        self.assertIn("Work only in this worktree, on branch bot/alpha. Do not push or merge.", prompt)
        self.assertIn("in small commits with conventional messages", prompt)
        self.assertIn("then commit everything.", prompt)

    def test_a_dry_run_needs_no_burner(self):
        lab = self.lab()
        lab.env["PATH"] = os.pathsep.join(d for d in lab.env["PATH"].split(os.pathsep)
                                          if d and not (Path(d) / "burner").exists())
        lab.spec("alpha")
        self.assertIn("alpha", lab.stip("run", "--dry-run").stdout)


if __name__ == "__main__":
    unittest.main()
