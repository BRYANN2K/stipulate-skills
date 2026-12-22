# checks-sandbox: run the tests and checks in the sandbox with the builders

## Why
With `builder_sandbox`, a builder never runs on the host: it works in a burner sandbox and returns a patch. But the engine then runs the acceptance tests and the repository checks on the host, on the code the builder wrote (docs/stip3.md, "what stays on the host"). A test file, a postinstall script or a poisoned dependency still runs with the tech lead's keys, disk and sessions. Before bots start runs alone, nothing a builder wrote should run on the host. sbx-burner now has `burner exec APP --cmd CMD --json`: it copies the folder into a fresh sandbox, installs its dependencies, runs the command with no network, removes the sandbox and prints `{"exit_code", "output_tail", "timed_out", ...}`.

## Scope
- When `builder_sandbox` is set, the engine's evaluation of an attempt runs the acceptance command and the `check` command each through `burner exec <worktree> --cmd <command> --runs-dir .stip/state/<id>/checks --json`, instead of on the host. Their paths stay relative to the worktree, as today.
- The evidence keeps its shape: `cmd`, `code` (the command's `exit_code`), `tail` (its `output_tail`), plus `"where": "sandbox"`. Without `builder_sandbox`, nothing changes and the evidence says `"where": "host"`.
- If burner cannot run the command (burner exits non-zero, or prints no JSON), the spec parks with a reason that starts with `the sandbox could not run the checks` and quotes burner's error line. It does not count the attempt as a normal red one: retrying would fail the same way.
- `stip.py check <id>` uses the same path, so a re-check of a sandboxed spec also runs in the sandbox.
- docs/stip3.md, in the builder_sandbox section: the checks run in the sandbox too; what still runs on the host (the reviewer, the define agent, `git apply`, the QA and try commands that burner already sandboxes).

## Out of scope
- The reviewer and the define agent (they read code; they do not run it).
- QA, promote and try: they already go through burner.
- Running checks in the sandbox without `builder_sandbox` (one switch for now).

## Acceptance criteria (EARS)
- AC-1: While `builder_sandbox` is set, when the engine evaluates an attempt, it shall run the acceptance command and the check command through `burner exec <worktree> --cmd <command> ... --json`, use their `exit_code` and `output_tail` as the evidence, and mark the evidence `"where": "sandbox"`.
- AC-2: While `builder_sandbox` is set, if a command fails in the sandbox, then the attempt shall be red with that command's exit code and output in the evidence and in the next builder prompt, as on the host.
- AC-3: If burner cannot run the checks (non-zero exit or no JSON), then the spec shall park with a reason that starts with `the sandbox could not run the checks` and quotes burner's error line, and no further attempt shall start.
- AC-4: While `builder_sandbox` is not set, the engine shall run the checks on the host, call no `burner exec`, and mark the evidence `"where": "host"`.
- AC-5: When a reader opens docs/stip3.md, the builder_sandbox section shall say that the acceptance tests and checks run in the sandbox with `burner exec`, and list what still runs on the host.

## How it is tested
A fake `burner` handles `run dev/agent-dev` (returns the right patch, like builder-sandbox's fake) and `exec` (copies APP to a temp folder, refuses a command that names the host worktree path, runs it there with `sh -c`, prints the JSON). It logs every call.
- AC-1: a sandboxed spec goes green
  1. Set `builder_sandbox` and a `check` command; approve a spec; run.
  → The spec reaches `pr`, proven; the log has one `exec` call with the acceptance command and one with the check command, both with `--json`; the evidence has `"where": "sandbox"`.
- AC-2: a failing check is red
  1. Same, with a check command that exits 1 and prints `check-broke`.
  → The attempts are red, the evidence's check has code 1 and `check-broke` in its tail, and the 2nd builder prompt quotes `check-broke`.
- AC-3: burner cannot run it
  1. The fake's `exec` prints `sbx: not logged in` on stderr and exits 3.
  → The spec is parked after one attempt; its reason starts with `the sandbox could not run the checks` and contains `sbx: not logged in`.
- AC-4: no sandbox
  1. No `builder_sandbox`; the fake agent builds; run.
  → No `exec` call in the log; the evidence has `"where": "host"`.
- AC-5: the docs
  → docs/stip3.md has `burner exec` in the builder_sandbox section and no longer says the acceptance tests run on the host.

## Builders' latitude
- Decide alone: one helper for host and sandbox runs, the runs-dir layout under `.stip/state/<id>/checks`, the timeouts (reuse `test_timeout_s`).
- Park: running anything else in the sandbox, or a new config key.

## Risks and rollback
- A sandbox per command makes each attempt slower (create, install, run, remove). Accepted: it runs only with `builder_sandbox`.
- Tests that need the network fail in the sandbox (deny-all); the docs say so.
- Rollback: unset `builder_sandbox`, or revert the merge commit.
