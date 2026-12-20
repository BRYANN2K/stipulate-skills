# try-sandbox: Try a PR in a burner sandbox by default

## Why
Before merging, the tech lead tries each PR (`stip.py try <id> --run`, the `t` key of the cockpit). Today that runs the bot's code on the host, with the human's rights: a careless or hostile install script from a night build runs on Bryan's machine. The design (docs/design-cockpit-burner.fr.md, phase 3, decision 5) makes the sandbox the default when sbx-burner is installed: `burner preview` starts the PR's app in a disposable sandbox and publishes it on 127.0.0.1 only. Stip only has to call it and record the try. Without it, the safest step of the review is also the riskiest.

## Scope
- A spec's `try` in spec.json may carry `port` (the port the app listens on) and `health` (an HTTP path, default `/`). Specs without `port` are not web apps and keep today's local try.
- `stip.py try <id> --run`, when `burner` is on PATH, the try has a `command` and a `port`, and `--local` is not given: runs `burner preview <folder> --app-cmd <command> --app-port <port> [--app-health <health>] --runs-dir .stip/state/<id>/previews --json`, where `<folder>` is the spec's worktree (or the main checkout when the worktree is gone). It reads burner's JSON (`url`, `sandbox`, `stop`) and prints the URL, the scenarios and the stop command.
- burner's contract, as specified in sbx-burner's `preview` spec: exit 0 with `{"schema_version": "1", "sandbox", "url", "stop": [...], "run_dir"}` on stdout; exit 2 for refused options, 4 when the app did not start. Stip relies on nothing else.
- A sandboxed try that succeeds saves the history event `tried by the human` (the same event as a local try, so the cockpit's merge guard and promote keep working) and records `last_try: {"where": "sandbox", "url", "sandbox", "at"}` in the spec's state. A local try records `last_try: {"where": "local", "at"}`.
- If burner fails, `try` prints its stderr, saves no try event, records no `last_try`, and exits with burner's code.
- `--sandbox` requires the sandbox: if burner is missing or the try has no `port`, `try` exits 1 and says why. `--local` forces today's behaviour.
- When burner is missing and the try has a `port`, the local try prints one line first: `burner not found: running on this machine (install sbx-burner to try in a sandbox)`.
- Under STIP_AGENT, `try --run` never starts a sandbox and never saves a try event (as today for the event).
- `status --json` shows `last_try` in each spec's `try` (null when there is none); `schema_version` stays 1.
- skills/stip-define/SKILL.md tells the define agent to set `try.port` (and `try.health`) for web apps. docs/stip3.md explains the sandboxed try, `--local`, `--sandbox` and the fallback.
- The copies of the engine and of the skill are regenerated (`python3 scripts/build_skills.py`).

## Out of scope
- Stopping the preview automatically (the stop command is printed).
- The QA report in the PR (a later spec).
- Changes to the cockpit (it already runs `try <id> --run`).
- Non-web tries in a sandbox (CLIs, libraries).

## Acceptance criteria (EARS)
- AC-1: When the human runs `stip.py try <id> --run` with burner on PATH and a try that has a `port`, the system shall run `burner preview` on the spec's worktree with `--app-cmd`, `--app-port`, `--runs-dir` and `--json`, print the URL and the stop command, save `tried by the human`, record `last_try` with `where` "sandbox" and the URL, and exit 0.
- AC-2: When the try has a `health` path, the system shall pass it as `--app-health`.
- AC-3: If burner exits non-zero, then the system shall print its error, save no try event, record no `last_try`, and exit with burner's code.
- AC-4: If burner is not on PATH, then `try --run` shall run the command locally as today, print the "burner not found" line, save `tried by the human` and record `last_try` with `where` "local".
- AC-5: When the try has no `port`, or `--local` is given, the system shall run the command locally and never call burner.
- AC-6: If `--sandbox` is given and burner is missing or the try has no `port`, then the system shall exit 1 with the reason and run nothing.
- AC-7: While STIP_AGENT is set, `try --run` shall never call burner and never save a try event.
- AC-8: When a tool reads `status --json`, each spec's `try` shall hold `last_try` (null before any try), with `schema_version` still 1.
- AC-9: When a reader opens docs/stip3.md and skills/stip-define/SKILL.md, they shall explain `try.port`, the sandboxed try with burner, `--local` and `--sandbox`.

## Builders' latitude
- Decide alone: the output layout, how burner's JSON is read, where `last_try` is built, internal names, unit tests under `tests/`.
- Park: any change to the meaning of `tried by the human`, to the cockpit, to the HUMAN_ONLY commands, any new dependency, any change to an acceptance test.

## Risks and rollback
- A preview left running costs memory: the stop command is printed every time.
- burner's JSON changes: Stip reads only `url`, `sandbox` and `stop`, and the shape is versioned by burner's `schema_version`.
- Rollback: revert the merge; tries go back to local.
