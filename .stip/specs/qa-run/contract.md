# qa-run: run the spec's QA recipes in burner and keep their report

## Why
Every PR asks the tech lead to try it, scenario by scenario (try-checklist). For a web app, most scenarios are mechanical, and sbx-burner now has a recipe, `qa/scenarios`, that plays a spec's try scenarios in a real browser inside a sandbox and returns one verdict per scenario (docs/design-cockpit-burner.fr.md, phase 4). Nothing calls it yet. If the engine runs it on each UI spec before the PR, the tech lead gets a deterministic first pass in the spec's evidence, and only tries by hand what it could not settle. A failure that reproduces blocks the merge the way an untried scenario does; burner being absent never does.

## Scope
- spec.json may carry `"qa": ["qa/scenarios", ...]`, a list of burner recipe ids (`<category>/<name>`, lowercase letters, digits and dashes). Absent or empty means no QA. `approve` refuses (exit 1, with the reason) a `qa` that is not such a list, and a non-empty `qa` when the try has no `command` or no `port`.
- When a build is proven (green, reviewed, and its final evaluation green), and before its PR opens, the engine runs each QA recipe of the spec, in order. A spec that is not proven runs no QA.
- One QA run: the engine writes the spec's try block (`command`, `scenarios`) to `.stip/state/<id>/qa/try.json`, then runs `burner run <recipe> --target-app <worktree> --app-cmd <try.command> --app-port <try.port> [--app-health <try.health>] --prompt-file <that file> --runs-dir .stip/state/<id>/qa/runs --events -`. It reads burner's stdout as one JSON event per line and takes the last event whose `type` is `done`: its `report` is the path of report.md, and report.json sits next to it.
- From report.json, the failed count is `metrics.scenarios_failed` when present, else `counts.findings`; `passed` and `blocked` come from `metrics.scenarios_passed` and `metrics.scenarios_blocked` (0 when absent).
- A failure must reproduce: when a run has a failed count above 0, the engine runs the recipe once more, and the recipe's state is `failed` only when the second run fails too. Otherwise its state is `passed`, and when the first run failed its reason says `failed once, passed on the second run`.
- When `burner` is not on PATH, the state is `unavailable` with the reason `burner not found`. When burner gives no `done` event, a `done` event without a report, an unreadable report.json, or runs longer than `qa_timeout_minutes` (config, default 60), the state is `error` with the reason (the last lines of burner's stderr when there are some). Neither blocks the build: the PR opens as usual.
- The results are kept in the spec's state as `qa`, a list with one item per recipe: `{"recipe", "state", "passed", "failed", "blocked", "runs", "report", "reason"}` (`report` is the path of the last report.md, or null). Each recipe adds a history event `qa <recipe>: <state>`. `status --json` gives `qa` for every spec (`[]` without QA).
- The engine's notes (notes.md) gain a `## QA` section with one line per recipe: its state, the counts, the number of runs and the report path. The public PR body does not change.
- `stip.py qa <id>` runs the spec's QA again now, on its worktree, replaces its `qa` results, prints one line per recipe (`<recipe>: <state>, <p> passed, <f> failed, <b> blocked`), and exits 0 when every recipe passed, 1 otherwise. A spec without `qa`, or without a worktree, exits 1 with the reason.
- `accept` refuses (exit 1) a spec with a recipe in state `failed`, unless `--reason` is given; the message names the recipe, its counts, its report and `--reason`. A recipe in state `unavailable` or `error` does not block: `accept` prints one warning line for it on stderr.
- docs/stip3.md explains `qa` in spec.json, what the engine runs, what blocks (a failure that reproduces) and what only informs, `stip.py qa <id>`, and that a real run needs sbx-burner with `sbx login` done. skills/stip-define/SKILL.md tells the define agent to set `"qa": ["qa/scenarios"]` for a spec whose try is a web app with a `port`.

## Out of scope
- The cockpit showing the QA results (a later spec).
- QA at promotion (personas, design conformance, accessibility): a later spec.
- Sending a failed QA back to the builder for a fix round.
- Comparing scenarios one by one between the two runs.

## Acceptance criteria (EARS)
- AC-1: When a proven spec has `"qa": ["qa/scenarios"]` and a try with `command` and `port`, the system shall run `burner run qa/scenarios` with `--target-app <worktree>`, `--app-cmd`, `--app-port`, `--prompt-file`, `--runs-dir` and `--events -` before its PR opens, and record `qa` with state `passed` and the counts read from report.json.
- AC-2: When the first QA run fails and the second run fails too, the system shall record state `failed` with `runs` 2; when the second run passes, it shall record `passed` with the reason `failed once, passed on the second run`.
- AC-3: When `burner` is not on PATH, the system shall record state `unavailable` with the reason `burner not found` and still open the PR; when burner gives no report, it shall record state `error` and still open the PR.
- AC-4: If a spec has a recipe in state `failed`, then `accept` shall refuse with exit 1, naming the recipe and `--reason`; with `--reason` it shall merge.
- AC-5: When `approve` reads a `qa` that is not a list of recipe ids, or a non-empty `qa` without `try.port`, the system shall refuse with exit 1 and the reason.
- AC-6: When the human runs `stip.py qa <id>`, the system shall run the QA again, replace the results, print one line per recipe and exit 0 when all passed, 1 otherwise.
- AC-7: When a tool reads `status --json`, every spec shall carry `qa` (`[]` without QA), and notes.md shall hold a `## QA` section for a spec with QA, while the PR body shall not mention it.
- AC-8: When a reader opens docs/stip3.md and skills/stip-define/SKILL.md, they shall explain `qa`, what blocks and what only informs, and `stip.py qa`.

## Builders' latitude
- Decide alone: internal names, how the events are parsed, the wording of messages and docs, unit tests under `tests/`.
- Park: a change to the PR body, to `try` or to the try checklist, a new spec.json field other than `qa`, a new config key other than `qa_timeout_minutes`, any change to an acceptance test.

## Risks and rollback
- A browser agent can misread a free-text scenario: a failure blocks only when it reproduces, and `--reason` overrides with a trace.
- QA lengthens each UI build by one or two burner runs: only specs that list `qa` pay it.
- burner's event and report formats are another repository's contract: the engine reads only `type`, `report`, `metrics` and `counts`, and records an `error` rather than failing the build when they change.
- Rollback: revert the merge; specs without `qa` behave exactly as before.
