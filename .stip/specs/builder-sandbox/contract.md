# builder-sandbox: run the builders in a burner sandbox

## Why
The engine's builders run on the tech lead's machine with `--permission-mode auto`, and they run the code and the tests they write there. Deny rules stop them from deciding for the human, not from running a bad install script. Before bots start runs alone, the builders must run somewhere disposable (docs/design-cockpit-burner.fr.md, phase 6). sbx-burner now has `dev/agent-dev`: a coding agent that works on a read-only copy of a repository inside a sandbox and returns a patch, a summary and, when asked, its final JSON reply. If the engine sends each builder step there and applies the patch, nothing a builder runs touches the host, and the rest of the engine (checks, review, locked files, evidence) stays as it is.

## Scope
- `.stip/config.json` may carry `builder_sandbox`: a burner recipe id (for instance `"dev/agent-dev"`). Absent or empty: builders run as today.
- With `builder_sandbox` set, `run` refuses to start (exit 1, nothing built) when `burner` is not on PATH, with the reason `builder_sandbox is set but burner is not found`. Builders never fall back to the host.
- With `builder_sandbox` set, every step of the `builder` role (build attempts, review fixes, CI fixes) runs `burner run <recipe> --target <worktree> --prompt-file <the step's prompt.md> --runs-dir .stip/state/<id>/sandbox --events -` in place of `agents.builder`, with the same step timeout. The reviewer and the other roles do not change.
- After burner ends, the engine takes the last `done` event's `report` (report.md); the run dir is its folder. It applies `<run dir>/artifacts/changes.patch` to the worktree with `git apply` (a missing or empty patch changes nothing). The step's reply text is `artifacts/reply.json` when present, else `artifacts/summary.md`, else empty. The step's cost is report.json `metrics.cost_usd` when present, else 0. The step keeps its record as today (prompt.md, command.txt, output.txt with burner's events, meta.json).
- When the patch does not apply, or burner gives no report, the step's reply says so (`the sandbox patch did not apply: <git's message>` or `the sandbox gave no report: <reason>`), nothing is applied, and the attempt goes on as a red attempt, so the next attempt sees the reason.
- Everything after the step does not change: the engine commits leftovers, restores the locked contract, tests and project inputs, runs the checks and the review.
- `status --json` gives `builder_sandbox` at the top level (the recipe, or null).
- docs/stip3.md explains `builder_sandbox`: what runs where, the refusal without burner, the patch flow, what the sandbox needs (sbx-burner with `sbx login`, and the agent's credentials), and what it does not cover (the reviewer, the acceptance tests run by the engine on the host).

## Out of scope
- Running the reviewer, the define agent or the engine's own acceptance and check commands in a sandbox.
- Choosing the agent or the model inside the sandbox (burner's defaults apply).
- Cost and token tracking beyond `metrics.cost_usd`.

## Acceptance criteria (EARS)
- AC-1: When `builder_sandbox` is `dev/agent-dev` and a spec is built, the system shall run `burner run dev/agent-dev --target <worktree> --prompt-file <prompt.md> --runs-dir ... --events -` for each builder step, apply the returned patch, and never call `agents.builder`.
- AC-2: When the patch makes the spec green, the system shall open its PR as proven, with the decisions read from `artifacts/reply.json`.
- AC-3: If `builder_sandbox` is set and `burner` is not on PATH, then `run` shall exit 1 with the reason and build nothing.
- AC-4: If the patch does not apply, then the system shall apply nothing, count a red attempt, and give the next attempt's prompt the reason.
- AC-5: When `builder_sandbox` is absent, the system shall call `agents.builder` as today and never call burner for a build.
- AC-6: When a tool reads `status --json`, it shall carry `builder_sandbox` (the recipe or null).
- AC-7: When a reader opens docs/stip3.md, it shall explain `builder_sandbox`, the refusal without burner, the patch flow and what stays on the host.

## Builders' latitude
- Decide alone: internal names, how the step's record is kept, wording, unit tests under `tests/`.
- Park: any change to the reviewer, to the checks, to the locked files' restoration, to the PR body; any change to an acceptance test.

## Risks and rollback
- The acceptance tests and checks still run on the host, as the engine's own commands: stated in the docs; a later spec can move them.
- A sandboxed build is slower (sandbox start, copy): only projects that set `builder_sandbox` pay it.
- Rollback: remove `builder_sandbox` from the config, or revert the merge.
