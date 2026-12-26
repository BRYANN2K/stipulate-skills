# Stip 3 (preview)

Stip 3 turns the developer into a tech lead with a team of agents. You discuss an idea until it holds, approve an executable contract, and the engine builds it unattended (overnight if you like). In the morning you get draft pull requests carrying their own evidence. You read the diff, try it locally, and merge.

It is two skills, `stip-define` and `stip-build`, and one engine they share, `scripts/stip.py` (Python 3.10+, standard library only).

## Quick start

1. **Install the skills** in your project. Pick one of these commands ([all the options](installation.md)):

   ```sh
   npx github:BRYANN2K/stip                                    # for Claude Code
   npx github:BRYANN2K/stip --agent codex opencode             # for other clients
   python3 scripts/install.py --destination <skills folder>    # from a clone, no Node.js
   ```

2. **Bring an idea** in your coding client: `/stip-define I want to export my links as CSV. Challenge me.` On first use, the skill runs `stip.py init`, which:
   - copies the engine to `.stip/stip.py`;
   - writes `.stip/config.json`, with the base branch, the acceptance runner and the repository checks it detected;
   - adds the `.gitignore` lines;
   - writes Claude Code deny rules in `.claude/settings.json`.

   Commit those files.
3. **Argue it out**, then say "go spec". The agent writes the drafts under `.stip/drafts/<id>/` and runs their tests with `python3 .stip/stip.py draft-test <id>`. They must fail.
4. **Approve** each spec you accept: `python3 .stip/stip.py approve <id>`, or say so in the chat ("I approve events-log") and the agent runs it for you.
5. **Build**: `/stip-build`, or `python3 .stip/stip.py run` in a terminal, a cron job or a CI job. `run --dry-run` shows what would start and why the rest waits; `run --only <id>` builds the specs you name and leaves the others alone.
6. **Watch it** if you like: `python3 .stip/stip.py cockpit` opens [the cockpit](#the-cockpit), or [the monitor](#the-monitor) where it is not installed.
7. **Review in the morning**:
   - `python3 .stip/stip.py status`;
   - read the draft PRs;
   - the QA lines of the engine's notes, for a web app whose spec lists `qa` (see [QA in burner](#qa-in-burner));
   - `try <id> --run` (in a sandbox when the spec is a web app and sbx-burner is installed: see [Trying a PR](#trying-a-pr));
   - tick each scenario you checked: `try <id> --ok <n>`, or `try <id> --failed <n> --note "..."`;
   - then `accept <id>` (every scenario ok and no failed QA, or `--reason "..."`), `answer <id> "..."` or `reject <id> "..."`.

The base branch should exist before the first run. Specs start from it, and their PRs target it. `init` picks `dev` when it exists, otherwise the current branch.

## The monitor

`python3 .stip/stip.py cockpit` opens [the cockpit](#the-cockpit) when `stip-cockpit` is on the `PATH`. Where it is not, or does not start, this simpler monitor opens instead, and says how to install the cockpit when you leave it. `cockpit --simple` always opens the monitor; `tui` is the first name of the same command.

The monitor is a full-screen live view of the project in the terminal, using Python's own `curses`, with no dependency. `cockpit --once` prints a single snapshot instead, and so does any terminal without `curses` (Windows outside WSL). It only reads the engine's files, so it can run in any terminal while a run is going, or the next morning.

- **Header**: the run's state from its heartbeat (active, ended, or interrupted when the heartbeat stops), its duration and the total cost.
- **Project bar**: criteria merged (█), criteria proven and waiting for your review (▓), criteria still to build (░). Specs that share a `group` in `spec.json` (one idea split into several specs) get their own bar.
- **Specs**: every spec with its status (build, review, PR, parked, waiting, blocked, merged, error) and attempt count. Each row also shows the criteria passing on its latest evidence, its cost and its duration. The last column holds what matters for that spec: the live activity of the agent working on it, the PR, the parked question, or why it waits.
- **Detail** of the selected spec: its stage (approved → build → review → PR → merged), each criterion passed (✓), failed (✗) or not yet run (·), the agent's current action, the last decision, the review's findings by severity, and the PR.
- **Events**: the latest state changes across all specs.

| Key | Action |
|---|---|
| `↑` `↓` (or `k` `j`) | Select a spec. |
| `d` | The spec's diff, in your pager. |
| `l` | The log of the spec's latest step: the agent's messages and tool calls. |
| `o` | Open the PR in the browser. |
| `t` | The try kit. |
| `q` | Quit. |

The engine reads per-criterion results from the runner's output when tests are named after their criterion. It understands TAP (`node --test`), `pytest -v` and `go test -v`. Otherwise, a passing suite proves every criterion and a failing one proves none. The agent's live activity needs a streaming agent: the default Claude command uses `--output-format stream-json`.

## The cockpit

`stip-cockpit` is an optional terminal app for the decisions only you take. It is built like sbx-burner's TUI, on the same stack (Go, Bubble Tea, Lip Gloss, an embedded terminal on a pty), with the same look: greys on `#141414`, rounded boxes, joined columns, a key bar, and no emoji. Install it with `go install github.com/BRYANN2K/stip/packages/cockpit/cmd/stip-cockpit@latest`, then run `stip-cockpit` in the project, or `python3 .stip/stip.py cockpit`. `--engine <path>` picks another `stip.py`; `--once` prints the home screen.

| Screen | For | Keys |
|---|---|---|
| **Home** | Stip's octopus and the project (run, cost, tokens, what needs you, progress), then every spec in one list, by group (`NEEDS YOU`, `BUILDING`, `WAITING`, `DRAFTS`, `MERGED`), and the selected one in detail | `↑↓`, `enter` opens it where it is settled, `c` `p` `l` its contract, its PR, its log |
| **Contract** | Approval: the contract beside how it is tested, your comments, and what a revision changed | `↑↓ G`, `tab`, `c` comment, `s` send to the LLM, `a` approve, `e` edit |
| **PR** | Merge or send back: the evidence per criterion, the QA, the CI, the review, the decisions, the history, and a checklist to try it | `enter` run the try, `space` ok, `x` failed, `m` merge, `r` send back, `d` diff, `o` PR |
| **Live** | A spec's steps and the log of the one selected: the agent's words in markdown, its tools, the result | `↑↓`, `tab`, `f` follow, `w` wrap |

It has no logic of its own. It reads `status --json` again whenever a file under `.stip/state` or `.stip/drafts` changes. Every action is a `stip.py` command (or `git diff`, the try kit, your editor), run from the project's root. A decision (approve, answer, reject, merge) shows a wait screen that says what the engine is doing, such as running the draft's tests, which must fail. Home comes back by itself when it succeeds, with the engine's own words in the status line; a refusal stays on screen with its reasons. `esc` leaves the wait screen at once, and the decision keeps running. The diff, the try kit and your editor open in an embedded terminal, as sbx-burner does, so the cockpit never leaves the screen. Two guards slow the reflex approval:

- `a` approves only once the contract and its tests have been scrolled to the end.
- `m` merges at once only when every try scenario is ticked ok and no QA recipe failed. Otherwise it asks why, and `accept <id> --reason "<why>"` keeps the answer in the spec's history. The engine enforces it: see [the checklist](#trying-a-pr).

The home's detail shows the CI of the selected spec's PR in a `CI` row, under the `PR` row, as the engine follows it (`ci` in `status --json`):

| CI | The `CI` row | Reads as |
|---|---|---|
| green | `✓ 2/2` | Two required checks out of two pass. A failing optional check is named and marked: `failed: GitGuardian Security Checks (optional)` |
| pending | `pending 1/2` | One required check out of two is done |
| red | `✗ commitlint  ·  rerun 1  ·  fix 1` | The required checks that failed, and the reruns and fixes the engine spent so far |

When the base branch requires no check, every check counts. A long list keeps its first four names, then `+N more`. A green or pending row adds `rerun N` and `fix N` when the engine spent some. A PR without CI, or an engine that prints no `ci`, gets no row.

A red CI the engine could not fix waits for you: the header's "needs you" line counts it (`1 red CI ✗`, `2 red CIs ✗`), and the `NEEDS YOU` group lists the spec with `✗` and `CI red`. The cockpit has no key for it. Fix it on the PR's branch or send the spec back with `r`; while the spec has budget left, the next run reruns or fixes it.

The curses monitor (`tui`) stays, with no dependency, for machines without the cockpit.

## For tools and bots

- `python3 .stip/stip.py status --json` prints the whole model the monitor draws, as JSON with a `schema_version` (1 today). It holds the run, the project's progress, every spec (status, criteria, evidence, review, cited inputs, contract and test paths, try kit, recent history), the drafts waiting for approval, and `needs_you`: what waits for the tech lead, most urgent first (`question`, `ci`, `review`, `unproven`, `changed`, `approve`, `error`, `warning`), each with the commands that settle it. An `error` is a spec that failed, or one whose agent could not start (see [When an agent could not start](#when-an-agent-could-not-start)). Every spec also carries `ci`, the CI of its PR (see [CI on the PR](#ci-on-the-pr)), and `qa`, the results of its QA recipes, `[]` without QA (see [QA in burner](#qa-in-burner)), and `criteria_check`, the verdicts on its criteria, `null` without a check (see [Checking the criteria](#checking-the-criteria)), and `previous_builds`, its rejected builds that were set aside, `[]` without one (see [After a rejection](#after-a-rejection)). At the top level, `builder_sandbox` is the burner recipe the builders run in, or `null` (see [Builders in a sandbox](#builders-in-a-sandbox)), and `budget` is the daily budget with today's spend, `{"daily_usd": 25, "spent_today_usd": 3.2}`, or `null` without `daily_budget_usd` (see [The daily budget](#the-daily-budget)). A field only changes meaning or goes away with a new `schema_version`.
- `status --json` gives `tokens` next to `cost`, on every spec and at the top level: what the agent steps used, as three integers. The engine reads them from the `usage` of each agent's result (Claude Code's `--output-format json` or `stream-json`):

  | Key | Counts | From `usage` |
  |---|---|---|
  | `in` | What the model read afresh: the new input, and the input written to the cache. | `input_tokens` + `cache_creation_input_tokens` |
  | `out` | What the model wrote. | `output_tokens` |
  | `cache` | What the model read back from the cache, billed far below fresh input: the larger it is next to `in`, the more the cache saves. | `cache_read_input_tokens` |

  A spec's `tokens` is the sum of its steps (builds, reviews, fixes, CI fixes), and the top-level `tokens` is the sum of every spec's. Each step's own numbers are in its `meta.json`. An agent whose result has no `usage`, a number that is missing or unreadable, and a spec built before the engine recorded tokens all count as zero. The budget stays in dollars (`max_cost_usd`). The text `status` ends with the total: `Total cost: $8.94 · tokens 2.41M in · 186k out · 1.1M cache` (the plain number under 1,000, rounded thousands as `186k` under a million, then millions with up to two decimals).
- `status --json` gives every started spec `time`, two durations in seconds; a spec that has not started has `time` null:

  | Key | Holds |
  |---|---|
  | `time.agents` | The agents' own time: the sum of the `seconds` of every agent step of the spec (builds, reviews, fixes, CI fixes and their reviews), as each step's `meta.json` records them. It leaves out the tests and checks the engine runs between attempts, and the time a parked spec waits for an answer. |
  | `time.total` | The time from the spec's `started_at` until it was ready for you: the time the engine saw its CI pass (`ci.at`) when its CI passed, the draft PR's time when the PR has no CI. While the spec builds, is parked, has an error, waits for its CI or fixes it, it runs until now. |

  A step without `seconds` counts as zero, so a spec built before the steps recorded them shows a smaller `time.agents`. A draft's revisions are not counted: a revision keeps its own `seconds`. The cockpit's home shows both in the `COST` row (`$2.56 · try 1/6 · agents 21 min · total 38 min`); with an engine that gives no `time`, it shows the older single duration (`28 min`, the spec's `elapsed`). The budget stays in dollars.
- `status --json` says how each criterion is tested, on every spec and on every draft. Each item of `criteria` carries, next to `id` and `text`:

  | Key | Holds | From |
  |---|---|---|
  | `title` | A short title of the criterion, `""` when unwritten. | The text after `AC-n:` in the contract's `## How it is tested` section. |
  | `steps` | The steps of its test, in order, in plain words; `[]` when unwritten. | The numbered lines of the entry, without their numbers. |
  | `expect` | The results the test expects, in order; `[]` when unwritten. | The `→` lines of the entry, without the arrow. |
  | `tests` | The names of the acceptance tests of the criterion; `[]` when none is named after it. | The spec's tests folder: `test_ac13_...`, `TestAC13...`, or a test whose name starts with `AC-13`. |

  The section is written by `stip-define`, one entry per criterion (`stip.py new` puts an example in the template):

  ```
  ## How it is tested
  - AC-1: The answer is 42
    1. Import the module.
    2. Call answer() with no argument.
    → It returns 42.
  ```

  A step or a result that goes on over indented lines is one string. A criterion without an entry, a contract without the section and a section the engine cannot read give empty fields, never an error; an entry never adds a criterion that the acceptance criteria do not list. A fenced code block in a contract is an example: its lines are never a heading, a criterion or an entry (a fence that never closes is plain text and hides nothing). `draft-test <id>` prints one line for each criterion without an entry (`AC-2 has no entry in How it is tested`; the template's `<...>` example counts as no entry) and one for each entry with a title only (`AC-2 has no steps or results in How it is tested`); approval does not require the entries. Nothing checks that the steps match the code of the tests: `tests` only goes by the names of the functions, methods and classes the tests folder defines and of its titled tests (`test("AC-13 ...")`), never by a call, a comment or a string. It reads the files as UTF-8 and skips hidden, vendored and built folders (`node_modules`, `vendor`, `venv`, `env`, `dist`, `build`, `target`) and files over 512 kB.
- `status --json` shows the tech lead's `comments` on a draft and the LLM's last `revision` of it, with the contract's diff, on every draft and on every spec that has not started: see [Revising a draft](#revising-a-draft).
- `python3 .stip/stip.py log <id> [--step N]` prints a spec's latest step (or step N), readable: the agent's messages and tool calls.
- `.stip/state/events.ndjson` is the engine's event stream: one JSON line per state change, appended by the engine, so a tool follows a run without polling `status --json` and comparing. `python3 .stip/stip.py events` prints it, oldest first.

The cockpit and the team's bots read these, and act through the same commands as you.

### The event stream

Every line of `events.ndjson` is one JSON object in the same envelope as sbx-burner's event stream:

| Field | Meaning |
|---|---|
| `schema_version` | The string `"1"` today. A field only changes meaning or goes away with a new `schema_version`. It is separate from the `schema_version` of `status --json`. |
| `type` | `spec`, `run` or `promotion`. Skip a type you do not know. |
| `seq` | An integer: 0 for the first line of the file, then +1 per line. Use it as a cursor. |
| `ts` | When the line was written, RFC 3339 with an offset, such as `2026-12-19T21:04:05+01:00`. |
| `run_id` | The id of the `stip.py run` that wrote the line, or `null` for a line written by another command (`approve`, `answer`, `reject`, `accept`, `try --run`, `promote`). |

Each type adds its own fields:

- **`spec`**: the engine saved a spec's state. `id` is the spec, `event` is the text of the history entry that save added (`approved`, `started on dev`, `attempt 1: green`, `parked`, `draft pr`, `merged by the human`…), and `status` is the spec's status after the save. A spec's lines match its history in `.stip/state/<id>.json`, entry for entry and in order.
- **`run`**: `status` is `start` when a `stip.py run` starts and `end` when it ends, also when it ends on an error. The spec lines in between carry the same `run_id`. `run --dry-run` writes nothing. A run that was killed leaves a `start` without an `end`; the heartbeat in `status --json` tells you it stopped.
- **`promotion`**: `stip.py promote` opened or updated a promotion pull request. `url` is the PR, `source` and `target` are its head and base branches, and `run_id` is `null`. `promote --dry-run` writes nothing. See [Promotion](#promotion).

```json
{"schema_version": "1", "type": "run", "seq": 1, "ts": "2026-12-19T21:04:05+01:00", "run_id": "20261219T210405-9f3a1c", "status": "start"}
{"schema_version": "1", "type": "spec", "seq": 2, "ts": "2026-12-19T21:04:06+01:00", "run_id": "20261219T210405-9f3a1c", "id": "csv-export", "event": "started on dev", "status": "building"}
```

`python3 .stip/stip.py events` takes three options, which combine:

| Option | Effect |
|---|---|
| `--id <spec>` | Only that spec's lines. The `run` lines are dropped. |
| `--since <seq>` | Only the lines whose `seq` is greater. |
| `--follow` | Print the selected lines, then wait and print each new line as it is appended, until interrupted (Ctrl-C). |

To use `seq` as a cursor, remember the `seq` of the last line you handled and come back with `events --since <seq>`, or keep `events --follow` open and read its output line by line. With no events file yet, `events` prints nothing and exits 0.

Appends take a lock on the file and each line is written at once, so `seq` stays consecutive and lines never interleave when specs build in parallel or two `stip.py` processes write together. A line cut short by a crash stays in the file: the next event starts on a new line and its `seq` follows the last whole line, and `events` skips anything that is not a JSON object. If you read the file yourself, do the same. The file is never rotated or truncated yet; it only grows.

## CI and branch rules

The engine proves a spec once, on its bot branch, on your machine. The gate proves it again on GitHub, on every pull request: each merged spec's acceptance tests, plus the repository checks, with branch rules that require the result. It has three parts.

**1. `stip.py verify` runs every merged spec's acceptance tests.**

```sh
python3 .stip/stip.py verify            # every spec under .stip/specs/, then the check
python3 .stip/stip.py verify csv-export # only these specs, then the check
python3 .stip/stip.py verify --json     # the same result, for a tool
```

- It runs in the checkout it is called from (a worktree counts as its own checkout), and reads only committed files: `.stip/config.json`, `.stip/specs/<id>/spec.json` and `tests/acceptance/<id>/`. It needs neither `.stip/state` nor an agent, so it works in a fresh clone.
- Each spec runs its own `acceptance` command from `spec.json`, else the config's, with `{tests}` and `{dir}` expanded as in a build, from the checkout's root. The configured `check` then runs once, if one is set.
- It prints `PASS <id>` or `FAIL <id>` per spec, then `PASS check` or `FAIL check` when a check is set, then a summary line. A failure is followed by the command and the tail of its output. Every spec runs, even after a failure.
- It exits 0 when everything passed and 1 otherwise. With no spec under `.stip/specs/`, it says there is nothing to verify and exits 0. An id that is not under `.stip/specs/` is an error, and nothing runs. A spec whose `tests/acceptance/<id>/` folder is missing fails.
- `verify --json` prints `{"schema_version": 1, "ok": bool, "results": [{"id", "ok", "command", "seconds"}], "check": {"ok", "command", "seconds"} or null}` on stdout, with the same exit code. The tail of a failure goes to stderr, so stdout stays parseable.

**2. `stip.py init --ci github` writes the workflow.**

```sh
python3 .stip/stip.py init --ci github
```

It writes `.github/workflows/stip.yml`, next to everything `init` already does. The workflow has one job, `stip-verify`, which checks out the code, sets up Python 3 and runs `python3 .stip/stip.py verify`. It runs on pull requests to the base and to each `promotion` branch, and on pushes to the base. Commit the file.

- The file is yours: add the setup steps your tests and checks need (Node, Go, a package install). If it already exists, `init` leaves it unchanged and says so. To regenerate it, delete it first.
- Keep the job id `stip-verify`: it is the name of the status check the branch rules require.
- Without `--ci`, `init` writes no workflow. `github` is the only provider today.

**3. `stip.py protect` sets the branch rules.**

```sh
python3 .stip/stip.py protect           # print the commands, change nothing
python3 .stip/stip.py protect --apply   # run them with gh
```

For the base and each `promotion` branch, `protect` prints one `gh api --method PUT repos/{owner}/{repo}/branches/<branch>/protection --input -` command with its JSON body (`gh` fills in `{owner}` and `{repo}` from the repository). The rules are:

- the `stip-verify` status check must pass (the branch does not have to be up to date);
- changes arrive through a pull request, with 0 approving reviews required;
- admins are included, so your own merges need a green check too;
- no force pushes and no deletions.

`protect --apply` runs those commands, and no other `gh` write, with the body on stdin. It prints the result per branch and exits 1 if one failed. It needs `gh`, logged in with admin rights on the repository, and a branch must exist on GitHub before it can be protected: a missing branch fails with a hint, the other branches are still protected, and the run exits 1. The default `promotion` is `["staging", "main"]`, so in a repository that has only the base, set `"promotion": []` before `protect --apply` (or push the missing branches). Push the workflow first: a required check that never runs blocks every PR.

`protect` is a human command, like `approve` and `accept`: it refuses to run for an agent started by Stip, and `init` writes a Claude Code deny rule for it (unlike `approve` and `reject`, it cannot be asked for in the chat). To lift a rule in an emergency, use the branch settings on GitHub, or `gh api --method DELETE repos/{owner}/{repo}/branches/<branch>/protection`.

**The `promotion` key** in `.stip/config.json` lists the branches above the base, in promotion order. Its default is `["staging", "main"]`, so with the base `dev` the workflow and the rules cover `dev`, `staging` and `main`. Set it to `[]` when the base is your only long-lived branch. A branch listed twice, or equal to the base, counts once.

## The PR

The engine opens each spec's PR in the format a reviewer who does not use Stip expects, and keeps its own notes out of it.

**The title** is `<type>(<scope>): <title>`, after Conventional Commits. It is built from three fields of `spec.json`, which `new` writes:

| Field | Value | When absent or empty |
|---|---|---|
| `type` | One of `feat`, `fix`, `perf`, `refactor`, `docs`, `test`, `build`, `ci`, `chore`, `revert`. | `feat` |
| `scope` | The part of the project the spec changes: lowercase letters, digits and dashes. | The spec id |
| `breaking` | What breaks for callers and how to migrate, in a sentence or two. | No breaking change |

```json
{"id": "answer-api", "title": "return 42 from answer", "type": "fix", "scope": "api", "breaking": ""}
```

This spec's PR is titled `fix(api): return 42 from answer`. With a `breaking` text the title is `fix(api)!: return 42 from answer` and the body gains a `## Breaking change` section holding that text. Write `title` short and imperative. `approve` exits 1 and approves nothing when `type` is not in the list, when `scope` holds anything but lowercase letters, digits and dashes, or when the whole PR title is over 72 characters; it names the problem. A spec approved before these fields existed is not checked again: it builds as `feat(<id>): <title>`, even when that is over 72 characters.

**The body**, also written to `.stip/state/<id>/PR.md`, comes from the contract and the spec:

| Section | Taken from |
|---|---|
| `## Why` | The contract's `## Why`. |
| `## What changes` | The contract's `## Scope`. |
| `## Breaking change` | `breaking` in `spec.json`; left out when it is empty. |
| `## How to test` | The try kit's command and its numbered scenarios, then the acceptance command. |
| `## Acceptance criteria` | The verdict on each criterion, with `agents.checker` only: see [Checking the criteria](#checking-the-criteria). |
| `## Risk` | `risk` in `spec.json`, then the contract's `## Risks and rollback`. |
| Footer | `Spec: .stip/specs/<id>/contract.md`, and `Stacked on #<n>` when the PR is based on the branch of another spec's PR (the branch's name when that PR is local). |

A section the contract does not have is left out. A spec that is not proven keeps its title, and its body starts with `> **NOT PROVEN**:` and the reason; A diff over `max_diff_lines` is an engine note, not part of the public body: `> **Large diff**:` is written in the spec's `notes.md` only. The body is written once, when the PR opens, and once more when the criteria are checked after a CI fix.

**The engine's notes** are private: they go to `.stip/state/<id>/notes.md`, which git ignores. They hold what the PR body used to: the evidence (commit, acceptance command, repository check, docs, the end of the acceptance output), the decisions the builders made without you with their why, the fresh review and its findings, the try kit, the cost, and the contract. They are written when the PR opens and again after each CI fix, pushed or undone, with what the fix's own review found. The notes are a record, never a gate: when they cannot be written, the spec goes on, and the reason is kept in the spec's state as `notes_error` and in its history. `status --json` gives, on each spec:

- `notes_path`: the path of `notes.md`, or `null` before the spec has one;
- `evidence`: the engine's last measurement, or `null` before the first one:

  ```json
  {"head": "<commit>", "acceptance": {"cmd": "...", "code": 0},
   "check": {"cmd": "...", "code": 0}, "docs": [{"path": "docs/answer.md", "ok": true}]}
  ```

  `check` is `null` when the project has no repository check. `docs` lists the spec's docs and whether each one changed; for evidence recorded before this list existed, it holds only the docs that were missing.

**The merge subject** is conventional too, so the history of the base reads like the PRs. On GitHub with the `merge` or `squash` method, `accept` calls `gh pr merge` with `--subject "<PR title> (#<n>)"` and `--body` the contract's Why. With `rebase` it passes neither: the branch's own commits land as they are. For a local PR, the merge commit's subject is the PR title and its body is the contract's Why.

PRs written by hand get the same sections from `.github/pull_request_template.md`. The promotion PR of `promote` keeps its own title and body (see [Promotion](#promotion)).

## CI on the PR

The engine proves a spec on your machine, then opens a draft PR. On GitHub the PR's CI runs next, and it can be red where the build was green: a linter the repository checks never ran, a commit message rule, another operating system. The engine owns that CI the way it owns the acceptance tests. Nothing here needs a command from you: it is part of `run`.

**It follows the CI.** After opening the draft PR, the spec's worker stays on it. It reads the PR's checks with `gh pr checks <pr> --json name,state,bucket,link,workflow` every `ci_poll_s` seconds (60 by default), until no counted check is pending or `ci_wait_s` seconds have passed (1800 by default). The other specs keep building meanwhile; the spec keeps its place among the `max_parallel` while it waits. When `ci_wait_s` runs out first, the CI stays `pending` and the next run reads it again. That time starts again after each rerun and each fix the engine makes, so a run can stay longer than `ci_wait_s` on one PR.

While a run waits for a CI, it looks every `ci_poll_s` (at least one second apart) for specs that can start now: one you approved or answered meanwhile, or one the daily budget held back until the day changed. A spec it could not start (its draft had changed, another spec was built on its rejected build) is tried again once you approved it again, or once another spec moved.

**Only the required checks count.** The checks that count are the ones the base branch's rules require, read with `gh pr checks <pr> --required`. When gh reports no required check, every check counts. A check that does not count is recorded and shown with `required: false`, and never triggers a rerun or a fix. When the same check name appears twice (a job run for a push and for a pull request), the worst result wins.

**A red check is rerun once, for free.** When a counted check fails, the engine first reruns its GitHub Actions run with `gh run rerun <run-id> --failed`, taking the run id from the check's link (`/actions/runs/<run-id>/`), then waits again. This happens once per pushed commit, so a flaky job never costs a builder. After the engine pushes a fix, GitHub can still list the previous commit's red result for a moment: the engine asks which commit each red run tested (`gh run view <run-id> --json headSha`) and spends neither the rerun nor a fix on a run of the commit before the fix. It reads again every `ci_poll_s`; when the new commit's checks are still not listed after `ci_wait_s`, the CI stays `pending` and a later run reads it again. A check without such a link (an external service) cannot be rerun.

**A job GitHub never started is not a red check.** When GitHub has no machine for a job, it ends the job after about 15 minutes as `cancelled`, with no runner and no step, and the note "The job was not acquired by Runner of type hosted even after multiple attempts". No change to the code answers that, so the engine does not take it for a failure. For each counted red check whose link names a job (`/actions/runs/<run-id>/job/<job-id>`), it reads the job with `gh api repos/<owner>/<repo>/actions/jobs/<job-id>`, taking the owner, the repository and the job from the link. A completed job with no runner name and no step never started: the check has no verdict, its `bucket` is recorded as `pending`, and `ci.no_machine` names it. The engine does not read the job's conclusion: any completed job without a runner name and without a step counts, whatever reason GitHub had not to start it.

When no counted check is really red, the CI is `pending` and the engine asks GitHub again: `gh run rerun <run-id> --failed`, once per run that holds such a job and is over, then it keeps waiting. The run says `<id>: GitHub had no machine for <names>: rerun <n>`. This spends neither the commit's free rerun, nor an attempt, nor money: a job that then runs and fails still gets its free rerun.

It asks at most `ci_no_machine_reruns` times per spec in one `run` (8 by default; a round lasts about 15 minutes while GitHub has no machine, so one run can stay about two hours on such a PR, whatever `ci_wait_s` says). After that no builder starts either: the run says `<id>: GitHub still has no machine for <names>`, the spec keeps its open PR with a `pending` CI, and the next `run` tries again with a new count. When runs keep saying so, open the check's link: GitHub's note on the job says why it never started, and a rerun does not answer every reason. A rerun GitHub refuses is not counted: the engine asks again every `ci_poll_s`, and after `ci_wait_s` it leaves the CI `pending` for a later run.

When another counted check is really red, the engine treats that one as any red check (the free rerun, then a builder), and the builder's prompt names only that one. When the job cannot be read (gh fails, the answer is not the job, or the link names no job), the check stays red.

**Then a builder fixes it, within the spec's budget.** When a counted check is still red after the rerun, and the spec is proven and has attempts and cost left, the engine starts a builder in the spec's worktree. Its prompt names the failed checks and holds the end of their failed logs (`gh run view <run-id> --log-failed`). There is no separate budget: the attempt counts in the spec's `max_attempts` and `max_cost_usd`. After the builder, the engine:

- restores the contract, the acceptance tests and the project inputs, and undoes every change outside the spec's `files` and `docs`, so `.github/`, linter settings and other specs' files stay as they were (the fix is then rewritten as one commit, and the undone change never reaches the PR). A spec that lists no files claims the whole repository, so only the locked files are restored;
- runs the acceptance tests and the repository checks itself, as for any attempt;
- has a fresh reviewer read the diff of the fix alone, not the whole PR.

A fix that is green with no high or medium finding is pushed to the PR's branch, and the engine follows the CI again. A fix that is red, draws a high or medium finding, changes a locked file, or changes nothing in the spec's files is undone: it counts as a used attempt, and the next attempt is told why.

**It stops with an explanation.** When the builder judges that no change to the spec's files can fix the failure (a commit message, a missing secret, a broken runner), it parks with its question, as in a build: the spec becomes `parked`, the PR stays as it was pushed, and the question shows in `needs_you`. `answer <id> "<answer>"` sends the next run back to the CI fix, on the same PR. Your answer goes to every fix until the CI passes, even when a run stops before the first one.

**Out of budget, it is yours.** When the CI is still red and the spec's budget (`max_attempts`, `max_cost_usd`) is spent, the spec stays `pr` with `ci.state` `fail`, and `needs_you` gets an item of kind `ci` that names the failed checks. Fix it on the PR's branch or reject the spec. The next run reads that CI again, so a CI you turned green by hand is seen. An unproven PR is followed and rerun, and never fixed. A fix that [the daily budget](#the-daily-budget) stopped before its review is not out of budget, even on the last attempt: its attempt is already counted, and the next run with daily budget left finishes it.

**Dependents wait for a green CI.** On a repository with CI, a dependency is ready when its PR is proven, its `ci.state` is `pass` and the run's worker has finished with it, or when it is merged. `run --dry-run` says so: `waits for the CI of <id> (pending)`, `waits for the CI of <id> (fail)` when a run can still fix it, or `blocked by the CI of <id> (fail, budget spent)` when no run will move it.

**You can work on the PR meanwhile.** A scenario you tick, a try you start, a QA you run again, or an answer you give while a run follows the CI stays in the spec's state. A spec you accept or reject is let go at once (see [After a rejection](#after-a-rejection)).

A CI fix never touches your work: while [someone works in the spec's worktree](#working-in-a-specs-worktree), the fix waits. The run says `<id>: CI red (<check>), its fix waits: 2 uncommitted change(s) there (<path>)`, `status` says so too, and the history says `ci fix waits: someone works in its worktree`, once. Commit or undo your changes on `bot/<id>`, and a later run goes on.

**The PR gets the commit that was checked and reviewed, and no other.** A commit you make on `bot/<id>` while the engine fixes that CI stays on your machine: push it yourself, or leave it there and the next CI fix, if there is one, starts from it. When the fix is undone, your commit leaves the branch with it, [kept and told](#working-in-a-specs-worktree). When you check out another branch in the worktree while the builder is at work, the fix is undone and your branch is left alone.

**A later run picks it up.** A run starts by reading the CI of every open PR whose `ci.state` is `pending` or `fail`, and acts on it as above, while it builds new specs. With `--only`, it does so for the named specs.

**What is recorded.** The spec's state keeps `ci`, and `status --json` shows it on every spec:

| Field | Meaning |
|---|---|
| `state` | `pending`, `pass`, `fail`, or `none` when there is no CI to follow. |
| `checks` | Each check with its `name`, its `bucket` as gh gives it (`pass`, `fail`, `pending`, `skipping`, `cancel`), `required` and `link`. A check named in `no_machine` has the bucket `pending`. |
| `counted` | `required` when the base branch requires checks, `all` when every check counts. |
| `failed` | The names of the counted checks that are red. |
| `no_machine` | The names of the counted checks waiting for a machine: GitHub ended their job before it started. An empty list when there are none. |
| `reruns`, `fixes` | The runs rerun and the fixes pushed so far. |
| `at` | When the checks were last read. Once the CI passed, it stays the time the engine first saw it pass, even when a later run reads it again. |
| `budget_left` | Whether the spec still has attempts and cost for a fix, or a fix already paid for that waits for its review or its push (see [The daily budget](#the-daily-budget)). It says nothing about the daily budget. |
| `error` | What gh said when the checks could not be read, or why a fix was not pushed. |
| `waits` | Why the fix of a red CI did not start in the last run: `someone works in its worktree: ...`. Absent otherwise. |

`ci.state` is `none` when the repository is not on GitHub, and when the PR shows no check at all two minutes after it was opened (a repository without CI, or a stacked PR whose base no workflow listens to): such a spec never waits and blocks no dependent. When gh cannot list the checks at all (a gh too old for `gh pr checks --json`, or logged out), the engine gives up after those two minutes, keeps `ci.state` `pending` with the reason in `ci.error`, and the next run tries again.

For the CI, the engine uses `gh pr checks`, `gh run rerun`, `gh run view` and `gh api repos/<owner>/<repo>/actions/jobs/<job-id>` (a read), and no other `gh` command. It never merges a PR and never marks it ready for review. Other CI providers are not followed.

## Promotion

A spec ends merged on the base. From there the code climbs a chain of branches, one pull request per step: base → `staging` → `main` (the base, then the `promotion` branches of `.stip/config.json`, in order). `stip.py promote` writes that pull request for you, so a promotion is one informed decision instead of an inventory.

```sh
python3 .stip/stip.py promote staging --dry-run   # print the title and the body, call no gh
python3 .stip/stip.py promote staging             # open the PR base → staging, or update the open one
python3 .stip/stip.py promote main                # the same, staging → main
python3 .stip/stip.py promote staging --json      # the result, for a tool
python3 .stip/stip.py promote staging --qa        # run the promotion QA first, and report it in the body
```

- **The target picks the source.** `<target>` is one of the `promotion` branches; the source is the branch just below it in the chain: the base for the first one, the previous promotion branch otherwise. Any other target is refused, with the valid ones named.
- **What is compared.** With an `origin` remote, `promote` fetches it and compares `origin/<source>` with `origin/<target>`, so what you pushed is what counts, not your local branches. Without a remote it compares the local branches, which only `--dry-run` allows. Both branches must already exist: `promote` never creates one.
- **The specs carried** are the ids under `.stip/specs/` in the source that the target lacks, in the order they were merged on the source. Specs that reached the source in one merge commit (a promotion merged with a merge commit, for instance) are listed in alphabetical order. A spec whose folder was removed from the source does not appear: removal is not a Stip 3 flow.
- **The body** has one table row per spec: its id, its title (from its `spec.json`), its number of criteria, and its try record, read from `.stip/state` on your machine:
  - `tried by the human`: you ran `try <id> --run`;
  - `merged without a try: <reason>`: you accepted it with `accept <id> --untried "<reason>"`;
  - `merged with <k> try checks not ok: <reason>`: you accepted it with `accept <id> --reason "<reason>"` while k try scenarios were not ticked ok (k is 0 when a reason came with every scenario ok);
  - `merged with an unreadable try kit: <reason>`: you accepted it with a reason while its try kit could not be read;
  - `no try record`: neither, or this machine has no state for the spec (another clone, a spec merged by hand).

  When a spec has both, the later one is shown. The body also gives the number of commits (the count, not the list) and a short "Before you merge" checklist, which names the `stip-verify` check (see [CI and branch rules](#ci-and-branch-rules)).
- **`--dry-run`** prints the title, `promote: <source> → <target>`, and the body. It calls no `gh`, writes no event and needs no remote.
- **Without `--dry-run`**, `promote` needs an `origin` remote and `gh`, logged in. It looks for an open pull request from the source to the target. If there is one it rewrites its body, so run `promote` again after more specs land; otherwise it creates one. It prints the PR's URL and appends a `promotion` line to [the event stream](#the-event-stream). The source must be pushed: the PR is made of what is on GitHub.
- **Nothing to promote.** When the target already has every commit of the source, `promote` says so, exits 0 and calls no `gh`.
- **`--json`** prints `{"schema_version": 1, "source", "target", "commits", "specs": [{"id", "title", "criteria", "try"}], "pr": url or null, "qa": [...], "qa_commit": sha or null}`. It combines with `--dry-run`, where `pr` is `null`; with nothing to promote, `commits` is 0, `specs` is empty and the message goes to stderr. `qa` and `qa_commit` are `[]` and `null` without `--qa` (see [QA at promotion](#qa-at-promotion)).
- **Errors** exit 1 and call no `gh` write: a target that is not a promotion branch, a source or target branch that does not exist, no `origin` remote without `--dry-run`, a failed fetch, a failed `gh` command, or `--qa` without a usable `qa_promote`.

**Merging is the human's.** `promote` never merges, never pushes and never creates a branch. It opens and updates a pull request; merging it on GitHub is your act, once the `stip-verify` check is green. Unlike `accept`, `promote` is not refused to an agent or a bot: preparing the PR decides nothing.

### QA at promotion

Promoting to staging is the moment for the costly QA: personas walking the journeys, conformance to `DESIGN.md`, accessibility. sbx-burner has recipes for these (`ux/persona-walkthrough`, `ux/design-conformance`, `qa/a11y`). `promote <target> --qa` runs the ones you list on the exact commit being promoted and puts the results in the promotion pull request, where you decide.

**Setting it up.** `.stip/config.json` carries `qa_promote`:

```json
"qa_promote": {"recipes": ["qa/scenarios", "qa/a11y", "ux/design-conformance", "ux/persona-walkthrough"],
               "command": "npm run dev -- --port 3000", "port": 3000, "health": "/", "pages": ["/", "/stats"]}
```

`recipes` are burner recipe ids, by the rule of a spec's `qa` (`<category>/<name>`, in lowercase letters, digits and dashes); a recipe listed twice runs once. `command` starts the app in the foreground on `port`. `health` is optional: the HTTP path burner probes to know the app is up. `pages` is optional too: the pages handed to the `qa/` recipes, a list of paths starting with `/`, by the rule of a spec's `try.pages`. The personas are the `### Persona: <name>` entries under `## Users` of `PRODUCT.md` (the template of `stip-define` has one to copy).

**Running it.**

```sh
python3 .stip/stip.py promote staging --qa --dry-run   # run the QA and print the body, call no gh
python3 .stip/stip.py promote staging --qa             # run the QA, then open or update the pull request
```

- **The frozen commit.** The QA runs on the source branch's commit, the one `promote` compares (`origin/<source>` after the fetch, or the local branch without a remote), not on your checkout. The engine checks it out in a detached worktree, `.stip/worktrees/promote-<target>`, and removes that worktree when the QA ends, also when it fails. A worktree left there by a stopped promotion is replaced.
- **What runs.** For each recipe, in order, the same QA run as [QA in burner](#qa-in-burner): a failure counts only when it reproduces on a second run, a missing `burner` gives `unavailable`, a run without a readable report gives `error`, so does a report that checked nothing (`no scenario was played`, `burner reports nothing checked`), and each run is limited by `qa_timeout_minutes`:

  ```sh
  burner run <recipe> --target-app .stip/worktrees/promote-<target> --app-cmd <command> --app-port <port> [--app-health <health>] [--prompt-file <worktree>/PRODUCT.md] [--prompt-file <worktree>/DESIGN.md] [--prompt-file .stip/state/promotions/<target>/try.json] --runs-dir .stip/state/promotions/<target>/runs --yes --json
  ```

  `PRODUCT.md` and `DESIGN.md` are each given when they exist at that commit, as that commit has them. The reports stay under `.stip/state/promotions/<target>/runs` after the worktree is gone. The progress is printed on stderr.
- **What it plays.** The promotion QA plays what it promotes. The engine writes `.stip/state/promotions/<target>/try.json` and gives it to each recipe of the `qa` category, after `PRODUCT.md` and `DESIGN.md`:

  ```json
  {"command": "npm run dev -- --port 3000",
   "scenarios": ["answer-page: Open / and read hi.", "answer-page: Failure path: an empty name is refused.", "stats: Open /stats and read the total."],
   "pages": ["/", "/stats"]}
  ```

  `scenarios` are the try scenarios of every promoted spec that is a web app (its `try` has a `port`), read from its `spec.json` at the promoted commit, in the order of the table, each one starting with its spec id. `pages` is `qa_promote.pages` when it is set and not empty; else the `try.pages` of those specs, each page once; else `["/"]`. With no scenario and no page set anywhere (no promoted web app, no `qa_promote.pages`), the file is not written and the recipes get `PRODUCT.md` and `DESIGN.md` alone: `qa/scenarios` then has nothing to play, and a report that counts no scenario played ends in `error`, `no scenario was played`. A `ux/` recipe never gets the file: it walks the product as its personas, not a checklist. More scenarios make a longer and dearer run.
- **In the body.** The pull request gains a `## QA at promotion` section before the checklist: the short commit, the rule, and one row per recipe:

  ```
  | Recipe | Result | Counts | Effect |
  |---|---|---|---|
  | qa/a11y | failed | 12 passed, 2 failed, 0 blocked | can block |
  | ux/persona-walkthrough | passed | 0 passed, 0 failed, 0 blocked | informs |
  ```

  Under the table, one line per recipe gives its reason (why it is `unavailable` or in `error`, for instance) and its report. The checklist gains `No QA recipe that can block has failed, or you know why it may.`
- **What stays on your machine.** A pull request can be public, so the QA section holds only the engine's own words, the counts and the reports' paths. A reason stops where burner's or the system's words begin: `burner gave no done event (exit 5)`, `unreadable report.json`, `the commit could not be checked out`. What follows (the last lines of burner's stderr, a path, the system's error, the names burner gives its numbers) can name your folders or your account. It goes to stderr, on the `stip: promotion QA <recipe>: …` line, and to `--json`, never to the body. A report's path is given from the repository, `.stip/state/promotions/<target>/runs/<run>/report.md`; a report that is not a file of the repository is left out.
- **What informs and what can block.** A recipe of the `ux` category `informs`: a persona's frictions and a conformance review are a model's opinion, to read, and they never fail a promotion. Any other recipe `can block`: a `failed` there is a reason not to merge. Stip only labels the rows. It blocks nothing, writes the pull request whatever the results, and leaves the merge to you.
- **`--json`** gives `qa`, one item per recipe with the fields of a spec's `qa` (`recipe`, `state`, `passed`, `failed`, `blocked`, `runs`, `report`, `reason`) plus `effect` (`informs` or `can block`), and `qa_commit`, the full commit the QA ran on. `report` is there as burner gave it, with its full path, and `reason` is whole: read it before you paste it somewhere public.
- **Refused.** `--qa` without `qa_promote`, or with one that has no recipe, no `command` or no `port` (or a malformed recipe id, port or `health`, or a `pages` that is not a list of paths starting with `/`), exits 1 with the reason before anything is fetched, run or opened.
- **Nothing to promote** runs no QA. Without `--qa`, `promote` calls no burner and its body is the one described above.
- **Cost.** Each recipe is one or two sandboxed agent runs, so the promotion QA is long. It runs only when you ask with `--qa`, never by itself or on a schedule. You start it, so it runs whatever the [daily budget](#the-daily-budget) says, and its cost counts in the day's spend. The pull request shows the QA of the commit it had when `--qa` last ran: after more specs land, run `promote <target> --qa` again, since a `promote` without `--qa` rewrites the body without the section.

## Your project's files

```text
.stip/
  stip.py          # the engine, copied by init (commit it)
  stip_tui.py      # the monitor, copied by init (commit it)
  config.json      # base branch, runners, budgets, agent commands (commit it)
  specs/<id>/      # the approved contract, committed on the spec's branch
  drafts/<id>/     # contracts being written (ignored by git)
  state/<id>.json  # status, attempts, cost, tokens, evidence, decisions, previous_builds (ignored)
  state/<id>/      # PR.md (the PR's description), notes.md (the engine's notes), live.json (the agent's current action), one record per step (ignored)
  state/run.beat   # the running engine's heartbeat (ignored)
  state/events.ndjson  # the event stream, one line per state change (ignored)
  state/qa-costs.ndjson  # what each QA run in burner cost, for the daily budget (ignored)
  worktrees/<id>/  # one worktree per spec under construction (ignored)
tests/acceptance/<id>/   # the approved acceptance tests, on the spec's branch
```

## The cycle

1. **Define** (`stip-define`). The agent challenges the idea for at least three rounds: the strongest counter-argument, a pre-mortem, an alternative, and numbered questions with recommended answers. When you declare agreement, it splits the idea into specs, each with:
   - EARS acceptance criteria;
   - acceptance tests that fail today;
   - what builders may decide alone;
   - the files and docs the spec owns;
   - its dependencies and a try kit.
2. **Approve** (you). `python3 .stip/stip.py approve <id>` (or several ids at once) locks the contract and its tests under one hash. The draft's tests must fail first: when `draft-test`, or an earlier approval, already saw them fail and nothing they judge changed since (the tests, their command, the files the spec owns), they are not run again; `--retest` runs them. What stays open after the approval is in [Settings you can still correct](#settings-you-can-still-correct). Approval is refused while questions are open, while the template is still there, when the tests already pass, or when the PR title would not be conventional (see [The PR](#the-pr)). You can also approve in the chat: name the spec ("I approve events-log", "je valide events-log") and the agent runs `approve <id> --said "<your words>"`. The engine keeps your words under `said` in the `approved` entry of the spec's history, shown by `status --json`. The agent only does this on your explicit word naming the spec. To change a draft first, comment its lines and have the LLM revise it: see [Revising a draft](#revising-a-draft).
3. **Build** (`stip-build`, or `python3 .stip/stip.py run`, run directly or from a schedule). For each ready spec, the engine:
   - creates a branch `bot/<id>` and a worktree with the approved contract committed;
   - starts one fresh builder process per attempt;
   - after each attempt, restores the contract and the project inputs if they changed, commits leftovers, and runs the acceptance tests and the repository checks itself, then notes the listed docs that did not change;
   - when a check fails, sends the output into the next attempt, until green or out of budget (attempts or cost);
   - has a fresh reviewer, on another model, read the engine-computed diff, then gives its high and medium findings one fix round, whatever verdict it gave (a round that breaks the tests or changes a locked file is undone);
   - runs the same checks once more when the branch moved to another commit since (the review's fix, or a commit of yours); when it did not, the last attempt's results are already those of the final commit, and they are not run again;
   - with `agents.checker` set, has a second agent use the product, and opens no PR before every criterion is held (see [Checking the criteria](#checking-the-criteria));
   - opens a draft PR with a conventional title and a public description, or writes `.stip/state/<id>/PR.md` when the repository is not on GitHub, and keeps its own notes in `.stip/state/<id>/notes.md` (see [The PR](#the-pr));
   - on GitHub, follows the PR's CI: it reruns a red required check once, then has a builder fix it within the spec's budget, and reruns a job GitHub never gave a machine without a builder (see [CI on the PR](#ci-on-the-pr));
   - with `daily_budget_usd` set, stops before the next agent step once the day's budget is spent, and continues from there on a later run (see [The daily budget](#the-daily-budget)).
4. **Morning review** (you). Use `status`, `try <id> [--run]`, `try <id> --ok <n>` or `--failed <n> --note "<what you saw>"` for each scenario, then `accept <id>` to merge (every scenario ok and no QA recipe in state `failed`, or `--reason "<why>"`; `qa <id>` runs a spec's [QA](#qa-in-burner) again), `reject <id> "<why>"` to send the spec back, or `answer <id> "<answer>"` for a parked question. Sending a spec back also works in the chat: the agent runs `reject <id> "<why>" --said "<your words>"`, and your words are kept in the `rejected` history entry. `answer` and `accept` stay yours to type (or to press in the cockpit). The next run resumes a spec once its question is answered. A rejected spec that you approve again is built again from the base branch, and its old build is kept as `rejected/<id>-<n>` (see [After a rejection](#after-a-rejection)).

## Settings you can still correct

An approval is about what the spec must do: its contract, its tests, its acceptance command, its title, its try kit. Seven fields of `spec.json` only say how the work is organised: `depends_on`, `docs`, `files`, `group`, `max_attempts`, `max_cost_usd` and `risk`. Correct them in the draft at any time. The approval holds, and nothing is built again:

- **A spec that has not started** starts with the corrected settings.
- **A parked or paused spec** takes them when it goes on, with the code it already has: more attempts, a doc that was listed by mistake. They are committed on its branch. Its base is already chosen, so a new `depends_on` comes too late for it. With new `files` that another spec is working on, it waits until that one is built. When you left a merge open in its worktree, the run cannot commit them: it says so and leaves the spec as it is, until you finish or abort that merge.
- **A spec whose pull request is open** keeps the settings it was built with.

The history says `settings taken from the draft: docs, max_attempts`, and the notes of the pull request name them too. They are yours to correct, or your own agent's when you ask for it. An agent the engine starts may not edit them: see [the deny rules](#what-the-engine-guarantees). Anything else you change in the draft needs a new approval, and so does a setting that an approval would refuse: an unknown dependency, a project input in `files` or `docs`, a value that cannot be read. A spec approved by an engine from before this rule needs a new approval for any change, once.

## Revising a draft

Before a spec starts, you change its contract without rereading all of it: comment the lines, let the LLM revise the draft, read what changed as a diff, then approve that version, comment again, or undo.

```sh
python3 .stip/stip.py comment <id> --line 12 "say it is an int"   # a comment on line 12 of the draft's contract.md
python3 .stip/stip.py comment <id> --delete c2                     # remove an open comment
python3 .stip/stip.py revise <id>                                  # the LLM revises the draft from the open comments
python3 .stip/stip.py revise <id> --undo                           # put the draft back as it was before that revision
```

- **`comment`** stores a comment on one line of `.stip/drafts/<id>/contract.md`, numbered from 1. It gets the next id (`c1`, `c2`…; a deleted id is never used again) and keeps the line's text and the `##` heading above it, so the comment stays readable after the line moves. A line the contract does not have exits 1 and stores nothing. Comments are on the contract's lines only: to change a test or `spec.json`, comment the criterion or the line that it follows from.
- **`revise`** starts the define agent once, from the project root, with the contract, `spec.json`, the tests and every open comment (its id, line and quoted text). The agent edits the draft and ends its reply with `{"comments": [{"id", "applied", "outcome"}]}`. Each comment then becomes `applied` or `not_applied` with the agent's `outcome`: what it changed, or why it changed nothing. A comment it gave no answer for is `not_applied`. The command prints each comment's fate, the cost and the tokens.
- **The define agent** is `agents.define` in `.stip/config.json`; without it, `agents.builder`. It receives the same environment and deny rules as every agent the engine starts, and its step is recorded like a build step, in `.stip/state/<id>/steps/NN-revise/`.
- **`revise --undo`** restores the contract, `spec.json` and the tests as they were before the last revision, opens that revision's comments again and drops the revision. It goes back one revision: a second `revise` replaces the copy the first one kept. With no revision, it exits 1 and changes nothing. Edits you made by hand after the revision go with it.
- **An approved spec needs a new approval.** A revision that changes an approved draft makes the spec `changed`, like any edit after approval: `run` does not build it until you `approve` it again. Undoing the revision brings back the approved files, and the approval holds again, unless a `run` met the revised draft in between and recorded the spec as `changed`.
- **A failed revision changes nothing.** With no open comment, `revise` exits 1 and starts no agent. When the agent exits with an error, times out, ends without the JSON object, or leaves the draft without a readable `contract.md` and `spec.json`, `revise` exits 1 with the reason, puts the draft back, keeps the comments open and records no revision (the one before it, if any, stays). The agent's cost is still spent: the message says how much.
- **Outside the draft, the agent's changes are undone.** The agent works in your checkout. After it ends, every file outside `.stip/drafts/<id>/` that git saw as clean before (unchanged, or absent) and now sees as changed or new is restored or removed, and named in the output, whether the revision succeeded or not. The engine cannot tell the agent's change from one you made in a clean file while the agent worked, so it first copies what it removes or overwrites to `.stip/state/<id>/steps/NN-revise/outside/<path>` and prints that path: take your file back from there. A file that already held your own changes before the revision is never touched; if the agent changed it too, the output names it for you to check. Two things are named or missed rather than undone: a commit the agent made (the engine does not rewrite your history), and files git ignores, such as another spec's draft.
- **Who may run them.** `comment` and `revise` are the tech lead's, like `approve`: you type them, press them in the cockpit, or ask your own agent in the chat. An agent the engine starts cannot run them (see [What the engine guarantees](#what-the-engine-guarantees)). Both are refused, with exit 1, once the spec has started (`building`, `parked`, `resume`, `error`, `pr`, `merged`): its contract is locked. Send it back with `reject` first. `revise` also waits while a `run` is active, since the run reads the drafts.
- **One revision of a draft at a time.** While a `revise <id>` runs, a second `revise <id>`, `revise <id> --undo` and `comment <id> --delete` exit 1 and say a revision is running. `comment <id> --line` still works: the new comment stays `open` for the next revision, and its line number is the contract's as the file is at that moment. The engine takes file locks for this (`revise.lock` and `review.lock` in the draft), which the system drops when the process ends, so a killed revision blocks nothing. On a system without `fcntl` (Windows) nothing is locked.
- **A revision has no budget.** One command is one agent step, limited by `step_timeout_s`; its cost shows on the draft and is not counted in the spec's build budget. You start it, so the [daily budget](#the-daily-budget) never holds it back; its cost counts in the day's spend.

`status --json` shows two fields on every draft, and on every spec that has not started (`approved`, `changed`, `rejected`); on a started spec they are `[]` and `null`:

- `comments`: every comment, in order, each with `id`, `line`, `section` (the `##` heading above the line, `""` above the first one), `quote` (the line's text when it was commented), `text`, `state` (`open`, `applied` or `not_applied`), `outcome` (the agent's words, `""` while open), `at`, and `revision` (the number of the revision that handled it) once it is no longer open.
- `revision`: the last revision, or `null`. It holds `n` (1 for the first; an undone revision gives its number back), `at`, `cost_usd`, `seconds`, `tokens` (`in`, `out`, `cache`, as in [For tools and bots](#for-tools-and-bots)), `comments` (the ids it handled), `agent` (`define` or `builder`), `files` (the draft's files that differ from the copy, such as `contract.md` and `tests/int_test.py`), `changes` (the number of changed blocks in the contract) and `diff`: every line of the contract before and after, in order, each as `{"op": " " | "-" | "+", "text"}`. The diff compares the copy kept before the revision with the draft as it is now, so a hand edit made after the revision shows in it too. A revision that changed nothing has `changes` 0 and an empty `files`.

A draft with a revision shows in `needs_you` as `revised by the LLM · N change(s) · read the diff, then approve`.

The comments and the revision live in `.stip/drafts/<id>/review.json`, and the copy in `.stip/drafts/<id>/before/`, beside the two lock files. None of them is part of the approval hash, and none is copied to the spec's branch. Not observed yet: a revision by the real Claude Code agent, and these fields in the cockpit (its screens are a separate spec).

## Trying a PR

`python3 .stip/stip.py try <id>` prints the try kit: the folder, the command and the scenarios. `try <id> --run` runs it, and so does the `t` key of the cockpit.

A spec's `try` in `spec.json` holds:

| Field | Meaning |
|---|---|
| `try.command` | The command that starts the feature. |
| `try.scenarios` | What to check by hand, one of them a failure case. |
| `try.port` | For a web app: the port the app listens on. A try without a port is not a web app and always runs on your machine. |
| `try.health` | Optional, for a web app: the HTTP path that answers when the app is up. burner checks `/` when it is absent. |
| `try.pages` | Optional, for a web app: the pages handed to a QA recipe that looks at pages, such as `qa/a11y`. A list of paths starting with `/`, such as `["/", "/stats"]`. See [QA in burner](#qa-in-burner). |

**The sandboxed try.** A PR is code written by a bot overnight, and a try on your machine runs it with your rights. So when `burner` (from sbx-burner, v0.2.0 or later) is on `PATH` and the try has a `command` and a `port`, `try <id> --run` does not run the command on your machine. It runs:

```sh
burner preview <folder> --app-cmd <try.command> --app-port <try.port> [--app-health <try.health>] --runs-dir .stip/state/<id>/previews --json
```

`<folder>` is the spec's worktree, or the main checkout once the worktree is gone. `burner preview` starts the app in a disposable sandbox and publishes it on 127.0.0.1 only. Stip prints the scenarios, then the URL and the command that stops the sandbox (not the command line: it does not run on your machine). The preview keeps running, and keeps its memory, until you run that stop command. The stop command is printed before the try is recorded, so it is shown even when the state cannot be written (exit 1, no try recorded). If burner exits 0 with an answer Stip cannot read, Stip exits 1, records no try, warns that a sandbox may still be running and prints what it could read: the sandbox name and the stop command, or else the `previews` folder to look in.

- **`--local`** runs the command on your machine, as for a try without a port, and never calls burner.
- **`--sandbox`** requires the sandbox: when burner is missing or the try has no `port`, `try` exits 1, says why, and runs nothing.
- **The fallback.** When burner is not installed and the try has a `port`, the try runs on your machine after one line: `burner not found: running on this machine (install sbx-burner to try in a sandbox)`.
- **A failed preview.** When burner fails (exit 2 for refused options, 4 when the app did not start), `try` shows burner's error, records no try, and exits with burner's code.
- **An agent** (`STIP_AGENT` set) never starts a sandbox and never records a try.

A try that ran saves `tried by the human` in the spec's history, wherever it ran, so the cockpit's merge guard and `promote` treat both the same. It also records `last_try` in the spec's state: `{"where": "sandbox", "url", "sandbox", "at"}` or `{"where": "local", "at"}`. `status --json` shows it as `try.last_try` on each spec, `null` before any try.

**The checklist.** Running the try says that you started it, not what you saw. So you tick each scenario of a PR, by its number as `try <id>` prints it:

```sh
python3 .stip/stip.py try <id> --ok 1
python3 .stip/stip.py try <id> --failed 2 --note "the next event was lost"
```

- **`--ok <n>`** marks scenario n ok. **`--failed <n> --note "<text>"`** marks it failed with what you saw. A new mark replaces the one before.
- **Refused, exit 1, nothing recorded:** `--failed` without a note, a number that is not a scenario's, `--ok` and `--failed` together, a mark combined with `--run`, a spec that is not a PR, and an agent (`STIP_AGENT` set): the marks are yours.
- **`try <id>`** shows each scenario with its mark: `✓` ok, `✗` failed with its note, `·` untried.

```
✓ 1. answer() returns 42
✗ 2. the docs say how to call it — the docs are silent
· 3. Failure case: a wrong import is explained
```

`status --json` shows the checklist as `try.checks` on each spec, one item per scenario, in order:

| Field | Meaning |
|---|---|
| `n` | The scenario's number, from 1. |
| `scenario` | Its text, as in `try.scenarios`. |
| `state` | `ok`, `failed` or `untried`. |
| `note` | What you saw, for a failed scenario; `""` otherwise. |
| `at` | When it was marked; `null` when untried. |

The marks live in the spec's state (`try_checks`), and each one adds a history entry (`try check 2 failed: <note>`). A mark belongs to the text of its scenario: when the scenario changes, it is untried again.

**The checklist and the merge.** `accept <id>` merges only when every scenario is ok. Otherwise it exits 1, merges nothing, and names each failed scenario with its note and each untried one. To merge anyway, give the reason: `accept <id> --reason "<why>"` merges and keeps `merged with <k> try checks not ok: <why>` in the history, where k counts the scenarios that are not ok. `--untried "<why>"` is the same option under its former name. A reason given while every scenario is ok is kept the same way, with k at 0. A spec whose try kit has no scenario merges as before; with a reason, its history keeps `merged without a try: <why>`. A try kit that cannot be read (a `spec.json` that is missing, is not JSON, or whose `try` or `scenarios` has the wrong shape) is not an empty checklist: `accept <id>` exits 1 and merges nothing until the file is repaired, or `--reason "<why>"` merges and keeps `merged with an unreadable try kit: <why>`.

`reject <id> "<why>"` adds each failed scenario and its note to the rejection it records, under your reason, then clears the marks: the next build is other code, so its scenarios are untried again.

## Working in a spec's worktree

A spec is built in `.stip/worktrees/<id>/`, on the branch `bot/<id>`. You can work there too, best while no run is at work on the spec: once its PR is open, or while it is paused or parked.

**Commit on `bot/<id>` what you want in the PR.** The engine runs its checks on your commit as on a builder's. A commit made while a run checks the spec, reviews it or plays its QA is checked before the PR opens, and a red result makes that PR `NOT PROVEN`. The [check of the criteria](#checking-the-criteria) is the exception: commit nothing during it. What nobody committed is not part of the PR, with one exception: a build attempt starts from what it finds in the worktree, and commits it.

**Once the PR is open, push what you commit:** `git push origin bot/<id>`. The engine never pushes your commit alone: it only goes with a CI fix that starts from it. `accept` loses none of them: while `bot/<id>` has commits its pull request does not have, it exits 1, merges nothing, and gives the command that puts them in the pull request and the one that drops them.

**With another branch checked out there, the spec waits.** The same goes for a rebase under way. `status`, `run --dry-run` and the monitor say `someone works in its worktree: <branch> is checked out there (<path>)`. Switch back to `bot/<id>`, and the next run goes on. Your branch is left alone:

- When you switch while a run is at work on the spec, the run stops before its next step, and its history says `paused: someone works in its worktree: <branch> is checked out there`. The build attempt or the review fix under way then is made again (the attempt counts as used).
- `accept` merges the spec and leaves the worktree in place, with a warning. Remove it once you are done there: `git worktree remove <path>`.

**While you work there, the engine waits.** It takes these for your work, when nobody committed them:

- a change to a file git tracks;
- a new file among the spec's `files` and `docs`.

A paused spec then stays paused, and a red CI gets no fix, until you commit or undo them. Any other new file, such as the log of an app you tried or a report of `check`, holds nothing back.

**Nothing is destroyed.** The engine brings the worktree back to a clean commit after its checks, a review, a QA recipe or an undone fix, before a CI fix and after a pause, and `accept` removes it. When it finds uncommitted changes then, or takes commits off `bot/<id>`, it first commits the worktree as it is on the ref `refs/stip/swept/<id>` of your repository, and says so: `<id>: 2 uncommitted change(s) swept out of its worktree after its review, kept on refs/stip/swept/<id>`. `accept` adds a warning, since the merge goes without them.

| To | Run |
|---|---|
| See the uncommitted changes of the last sweep | `git diff refs/stip/swept/<id>^ refs/stip/swept/<id>` |
| See the fix it undid, after an undone fix | `git show refs/stip/swept/<id>^` |
| Read one file as it was | `git show refs/stip/swept/<id>:<path>` |
| See the sweep before it | the same with `refs/stip/swept/<id>^2`: each sweep keeps the one before as its second parent |
| Forget them all | `git update-ref -d refs/stip/swept/<id>` |

The ref is never pushed, and the engine never deletes it. Two things are not on it, and stay in the worktree until `accept` removes it: the files git ignores, and the files of a git repository inside the worktree. No commit of the engine holds such a repository, so the PR does not have its files. The run says so: `<id>: a git repository in its worktree is in no commit: <folder>/`.

When every step sweeps the same file, your `check` or your tests write it: add it to `.gitignore`. Until then each new version of it is stored in your repository, so a large one makes the repository grow.

## After a rejection

`reject <id> "<why>"` sends a spec back to its contract. Correct the draft (or leave it as it is), `approve <id>` again, and the next run builds the spec again, from the base branch, on a new `bot/<id>` with a new pull request. It does not continue the rejected build.

**The rejected build is kept, then set aside.** Before the new build starts, the engine:

1. commits the uncommitted work of the old worktree on the old branch (`chore(<id>): uncommitted work from the rejected build`);
2. renames the old branch to the local branch `rejected/<id>-<n>`, where n is the first free number from 1, and removes its worktree;
3. on GitHub, closes the old pull request with a comment that gives your reason, then deletes the remote `bot/<id>`, only if it is still at the commit the engine read.

Nothing is lost: `rejected/<id>-<n>` holds every commit of the build. When the remote branch has commits the local one does not have (someone pushed to the PR's branch), the engine fetches them into the kept branch first. A CI fix the daily budget held back is on no branch, so it is not kept: approving the spec again drops it. The kept branch is local only: it has no upstream and is never pushed. The commit of step 1 skips the repository's `pre-commit` and `commit-msg` hooks. Files that git ignores are not kept: they go with the worktree. The build's step records, `PR.md` and `notes.md` move to `.stip/state/<id>/previous/<k>/`.

**When it changes nothing.** Every check comes before the first change. The spec stays `approved`, no branch moves, nothing is closed, and the run says why, when:

| The run says | What to do |
|---|---|
| `... have diverged` | The local and the remote `bot/<id>` each have commits the other lacks. Keep the remote's commits under a name of your own (`git fetch origin bot/<id> && git branch <name> FETCH_HEAD`), delete the remote branch, then run again. |
| `its pull request <url> was merged` | A merged build cannot be rejected. Write a new spec for what is wrong. |
| `an open pull request is based on it: <url>` | Another spec is stacked on the branch. `reject` does not close its pull request: close it by hand (`gh pr close <url>`), reject its spec if it is not rejected yet, then run again. |
| `<other id> is built on it` | Another spec is stacked on the branch. Reject it too, then run again (`accept` refuses it while the spec below is not merged). |
| `it was pushed to GitHub, and gh cannot reach GitHub now` | Run again once `gh` works. |
| `its worktree <path> is on <branch>, not on bot/<id>`, or `... is on a detached HEAD ...` | The old worktree was left on another commit (an inspection, an unfinished rebase), so its work would not reach the kept branch. Finish or abort what is under way there, `git -C <path> switch bot/<id>`, then run again. |
| `the branch was deleted by hand and its worktree <path> is still there` | What the worktree holds is on no branch any more. Put the branch back (`git -C <path> switch -c bot/<id>`) or, when nothing there matters, remove the worktree (`git worktree remove --force <path>`), then run again. |
| `its worktree <path> holds another git repository (<folder>)` | A commit keeps only a link to a git repository inside another one, not its files. Move the folder out of the worktree, then run again. |
| `its worktree is locked` | `git worktree unlock <path>`, then run again. |
| `... the uncommitted work in <worktree> is in their way` | The remote has new commits and the worktree has changes to the same files. Stash them (`git -C <worktree> stash -u`), then run again: the stash stays in your repository. Do not commit them there, the two branches would diverge. |

**The specs stacked on a rejected build are yours to reject.** Their code stands on code you sent back, so nothing more is paid for on it: a spec stacked on it that was paused or answered stays `resume`, and `status` and `run --dry-run` say `built on the rejected build of <id>: reject <other id> too, then approve it again`. One that already has a pull request keeps it, its CI is still read, and no fix is started for it. A spec that was about to start on a build you just rejected does not start (`<other id>: not started, it waits for <id> (rejected)`). Reject the one above, and close its pull request if it has one: the engine never closes the pull request of another spec (see the table above). The next run then rebuilds the spec below; approve the spec above again and it is built on the new build, its old one kept as `rejected/<other id>-<n>` like any other. While a run is still working on the spec above, the one below waits: `<other id> is still running on its rejected build: starts once it has ended`.

A spec that is refused this way holds no file and no slot: the other approved specs start in the same run, those that share its files included. The same goes for a rejected build before its spec starts again.

A run that stops in the middle (an outage while the pull request is closed, or a commit pushed to the remote branch just before its deletion) loses nothing either: the branch is renamed before anything is touched on GitHub, and the next run finishes the job.

**The old worktree's folder** is first renamed to `.stip/worktrees/.old-<id>-<n>`, then deleted. When it cannot be deleted (a read-only folder in it, for example), the run names it, the build goes on, and the next rejected build tries again. A folder that git no longer knows as a worktree is only moved, to `.stip/worktrees/.left-<id>-<n>`: nobody committed what it holds, so look at it before you delete it.

**While a run still works on it.** Your command wins, at any time: what you reject, approve or accept is never written over by the run. Its worker finds out before its next write, lets the spec go (`<id>: rejected by the tech lead: this run lets it go`) and pushes nothing more. The step under way (a build, a review, a QA run) is not cut: it goes on until it ends, is paid for, and counts in the cost of the rejected spec. A pull request that opened just as you rejected stays in the spec's state, so the next build closes it with your reason. A rejection typed while the run sets the old build aside starts nothing either. A spec you also approved again is then built again by the same run; until then `status` and `run --dry-run` say `its rejected build is still running: it is built again once that step has ended`.

The same holds the other way round: a command that takes its time, such as a try in a sandbox, keeps what the run wrote meanwhile. Each write reads the state again, merges and replaces the file while it holds `.stip/state/states.lock`.

**The state.** The spec's state gets `previous_builds`, one entry for each build set aside, oldest first, which `status --json` shows on every spec (`[]` without one):

```json
{"branch": "rejected/<id>-1", "pr": "https://github.com/<owner>/<repo>/pull/12", "rejection": "<your reason>", "at": "2026-12-22T02:14:07"}
```

`pr` is the closed pull request, or the path of the old `PR.md` when the repository is not on GitHub. `rejection` is empty when you gave no reason. `evidence`, `decisions` and `review` start empty for the new build, like its attempts and its cost: what you read in the morning is about the new build only.

**Reading or deleting a rejected build.** The engine never deletes a `rejected/*` branch.

```sh
git branch --list 'rejected/*'             # the builds that were set aside
git log <base>..rejected/<id>-1            # the commits of one
git branch bot/<id> rejected/<id>-1        # give a build its branch back (while no bot/<id> exists)
git branch -D rejected/<id>-1              # delete one for good: its commits are nowhere else
```

**A build under way is not approved again.** `approve` refuses a spec that has a build nobody rejected, whether it is paused, parked or in error: `<id> has a build under way on bot/<id> (status resume). To start it over, send it back first: stip.py reject <id> "<why>"`. Then approve it: the old build is set aside like any other. To go on with that build instead, `answer` it if it is parked, or let the next run continue it.

**A branch nobody rejected.** A `bot/<id>` that no rejected build explains (made by hand, or left by a state file that was deleted) is still refused: `branch bot/<id> already exists. Delete it or reject the spec.`

## QA in burner

Most try scenarios of a web app are mechanical. sbx-burner has a recipe, `qa/scenarios`, that plays them in a real browser inside a sandbox and gives one verdict per scenario. A spec that asks for it gets this first pass before its PR opens, so you try by hand only what it could not settle.

**Asking for it.** `spec.json` may carry `"qa"`, a list of burner recipe ids:

```json
{"try": {"command": "npm start", "port": 3000, "scenarios": ["Open / and read hi.", "Failure path: an empty name is refused."],
         "pages": ["/", "/stats"]},
 "qa": ["qa/scenarios", "qa/a11y"]}
```

A recipe id is `<category>/<name>`, in lowercase letters, digits and dashes. `"qa"` absent or empty means no QA, and the spec behaves as before. `approve` exits 1, with the reason, when `qa` is not such a list, or when it is not empty and the try has no `command` or no `port`: QA needs a web app to start.

`"pages"` in the try is optional. It is the list of pages handed to a recipe that looks at pages, `qa/a11y` for instance: each one is a path starting with `/`, and a page listed twice is given once. Without it, or with an empty list, the recipes are handed `["/"]`: set it when the spec adds or changes a page other than `/`, so that the recipe is told to open it. For a spec with `qa`, `approve` exits 1 and names `try.pages` when it is anything else than a list of paths starting with `/` (`"/"`, `["stats"]`).

**What the engine runs.** When a build is proven (green, reviewed, and green on its final commit: the checks run again when the review's fix changed it), and before its PR opens, the engine runs each recipe, in order. A build that is not proven runs no QA. For one run, it writes the try block to `.stip/state/<id>/qa/try.json`, `{"command": <try.command>, "scenarios": [...], "pages": [...]}`, then runs:

```sh
burner run <recipe> --target-app <worktree> --app-cmd <try.command> --app-port <try.port> [--app-health <try.health>] --prompt-file .stip/state/<id>/qa/try.json --runs-dir .stip/state/<id>/qa/runs --yes --json
```

It reads burner's events on stdout, one JSON object per line, and takes the last one whose `type` is `done`: its `report` is the path of `report.md`, and `report.json` sits next to it. From `report.json`, the failed count is `metrics.scenarios_failed`, or `counts.findings` when burner gives no such metric; `passed` and `blocked` are `metrics.scenarios_passed` and `metrics.scenarios_blocked`, 0 when absent. Nothing else of burner's output is relied on.

**A failure must reproduce.** A browser agent can misread a scenario. So when a run has a failed count above 0, the engine runs the recipe once more. Each recipe ends in one state:

| State | When | At the merge |
|---|---|---|
| `passed` | The first run has no failure, or the second has none. In the second case the reason says `failed once, passed on the second run`. | Nothing. |
| `failed` | Both runs have a failure. | **Blocks**: `accept` refuses without `--reason`. |
| `unavailable` | `burner` is not on `PATH`. The reason is `burner not found`. | Informs: one warning line. |
| `error` | No verdict. burner gave no `done` event, a `done` event without a report, a `report.json` that cannot be read, or ran longer than `qa_timeout_minutes` (60 by default): the reason says which, with the last lines of burner's stderr. Or its report says it checked nothing (see below). A second run that gives no verdict after a failed first one is an `error` too, with the first run's counts. | Informs: one warning line. |

No state stops the build: the PR opens as usual, with the same public description. Only a failure that reproduces blocks the merge, the way an untried scenario does. burner being absent, not logged in or broken never does.

**A QA that checked nothing has no verdict.** "No failure" is not "passed" when nothing was looked at: a green on nothing would be worse than a red. So a report without a failure is `passed` only when it shows that something was checked. It is an `error` when `report.json` says the opposite:

| The report | The reason holds |
|---|---|
| It counts scenarios (`metrics.scenarios_passed`, `scenarios_failed` or `scenarios_blocked` is there), and none passed and none failed. | `no scenario was played`, then ` (<n> blocked)` when some were blocked: `no scenario was played (3 blocked)`. |
| It counts no scenario, it has other numbers in `metrics` (`cost_usd` apart), none of them is over 0, and it has no finding. `qa/a11y` with 0 pages and 0 violations, for instance. | `burner reports nothing checked`, then the names of those numbers. |

This `error` is like the others: it is not run again, it does not block the merge, `accept` prints its warning line and `qa <id>` exits 1. It keeps the counts and the report of the run, so the line reads `qa/scenarios: error, 0 passed, 0 failed, 3 blocked`. Read the report to see why nothing was played: scenarios that never reached the recipe, an app that did not start, pages it could not open.

Nothing else changes. A run that played at least one scenario keeps its verdict: 2 passed and 1 blocked is `passed`, with its counts. A report with a failed count above 0 is a failure, run a second time. And a report without any such number (no scenario count, and no number in `metrics` but `cost_usd`) is judged on its failed count alone, as before. So a recipe that only counts the problems it found would end in `error` each time it finds none: it has to report how much it checked (pages, scenarios, screens) as a number in `metrics`.

**Where the results are.** The spec's state keeps `qa`, one item per recipe, and `status --json` gives it on every spec (`[]` without QA):

| Field | Meaning |
|---|---|
| `recipe` | The recipe id. |
| `state` | `passed`, `failed`, `unavailable` or `error`. |
| `passed`, `failed`, `blocked` | The scenario counts of the last run that gave a report. An `error` on a report that checked nothing keeps them. |
| `runs` | How many times burner ran: 0, 1 or 2. |
| `report` | The path of the last `report.md`, or `null`. Read it to see each scenario's verdict. |
| `reason` | Why, when the state needs one; `""` otherwise. |

Each recipe adds `qa <recipe>: <state>` to the spec's history, before `draft pr`. The engine's notes (`.stip/state/<id>/notes.md`) gain a `## QA` section with one line per recipe: its state, the counts, the number of runs and the report. The text `status` adds `QA failed: <recipe>` to the line of such a PR.

**Running it again.** After reading a report, or once burner is installed:

```sh
python3 .stip/stip.py qa <id>
```

`stip.py qa <id>` runs the spec's QA again now, on its worktree, by the same rule (a failure must reproduce), and replaces the spec's `qa` results and the `## QA` section of its notes. It prints one line per recipe, `qa/scenarios: passed, 2 passed, 0 failed, 1 blocked`, and exits 0 when every recipe passed, 1 otherwise. It exits 1 with the reason for a spec without `qa`, for a spec without a worktree (a merged one), and for an agent started by Stip.

**QA and the merge.** `accept <id>` refuses, exit 1, a spec with a recipe in state `failed`: it names the recipe, its counts and its report. Fix the code and build again, run `qa <id>` again if the report shows a misread, or merge anyway with `accept <id> --reason "<why>"`, which keeps `merged with a failed QA (<recipe>): <why>` in the history. For a recipe in state `unavailable` or `error`, `accept` prints one warning line on stderr and merges. The try checklist still applies: QA is a first pass, and the ticks are yours.

**A real run needs sbx-burner.** Install it so that `burner` is on `PATH`, and run `sbx login` once: without the login burner cannot start a sandbox, and the recipe ends in `error` with burner's own words. QA adds one or two burner runs to each build that lists `qa`, each within `qa_timeout_minutes`.

**What it costs.** A burner run reports its cost in `report.json` (`metrics.cost_usd`; a real `qa/scenarios` run costs about $0.20). The engine adds it to the spec's `cost_usd`, for the QA of a run and for `qa <id>` alike, so QA counts in `max_cost_usd`, and to the day's spend (see [The daily budget](#the-daily-budget)). A report without a cost counts as 0. During a run, a QA recipe waits when the day's budget is spent; `qa <id>` is yours, and runs anyway.

## Checking the criteria

Green tests do not prove that a spec does what it promises: the tests can miss it, and the reviewer reads the diff without using the product. With `agents.checker`, a second agent uses the product before the pull request opens, and no pull request opens while a criterion is not held. Without the setting, nothing in this section applies.

**The setting** is an agent command in `.stip/config.json`, like `agents.reviewer`. An agent from another vendor than your builder's is a good choice: it does not share its blind spots. With Codex:

```json
{"agents": {"checker": ["codex", "exec", "--sandbox", "workspace-write",
                        "-c", "sandbox_workspace_write.network_access=true", "-"]}}
```

Add the `checker` line to the `agents` you have, and keep the others. `workspace-write` lets the commands Codex runs read your whole disk, but write only in the spec's worktree and the temporary folders. `network_access=true` opens the network to them, the internet included. A product that listens on a local port needs it: without it, `workspace-write` refuses even `127.0.0.1`. Leave that `-c` pair out when your product needs no port. `danger-full-access` removes every limit: the checker then does anything your account can do.

**The check.** Once a build is green, reviewed and its QA played, the engine starts a fresh checker in the spec's worktree. It gets the commit, every criterion word for word, the contract, the cited inputs, the try kit and all your answers on this spec. It is told to use the product for each criterion, the normal case then the failure path, and never to count a green test as a proof. Every check covers every criterion, on one commit. What the checker leaves in the worktree is swept out, a commit included: do not commit on `bot/<id>` during a check, or your commit goes with it (kept on `refs/stip/swept/<id>`, and the run says so).

| Verdict | Meaning | It must carry |
|---|---|---|
| `held` | The checker saw it work. | The evidence: a command and what it printed. |
| `not held` | It saw it fail, twice. | The evidence, and the words of the criterion that do not hold. |
| `unclear` | The words read in two ways, and the product satisfies one. | These words, and both readings. |
| `not proven` | It could not check it. | What it tried, what stopped it, what it would take. |

The engine does not trust a verdict that lacks its proof. A criterion the checker left out, an unknown verdict, a missing evidence or a quote the criterion does not have counts as `not proven`. Of two verdicts on one criterion, the worst counts. The checker's notes, on what no criterion says, block nothing.

**What follows:**

- **Every criterion is held**: the draft pull request opens. Its description has `## Acceptance criteria`, with the commit, one line per criterion and the notes, and no path of your machine.
- **Some are `not held`, the rest `held`, and an attempt is left**: a builder gets them with their evidence, as one more attempt. Once the build is green again and its QA played again, every criterion is checked again. The reviewer does not run again. A build gets two checks at most.
- **Anything else holds the spec back**: an `unclear` or `not proven` criterion, a second check that is not all held, no attempt left. Tests still red once the attempts are spent hold it back too, before any review or check.

A spec that is held back is `parked`: nothing is pushed, no pull request opens, and later runs leave it alone, with the specs that depend on it. Its question gives each criterion that is not held, or the end of the red tests.

**The ways out** are yours:

| Command | What it does |
|---|---|
| `python3 .stip/stip.py answer <id> "<answer>"` | One correction by a builder, who gets the verdicts and your answer, even when the attempts are spent. Then one full check. When the tests are red after it, the attempts the spec has left are used first. |
| `python3 .stip/stip.py answer <id> "<answer>" --as-is` | One full check of the code as it is, with no builder: to settle a reading, or after a commit of yours. Refused when the tests are red. |
| `python3 .stip/stip.py open <id> "<why>"` | Opens the draft pull request at once. Its description starts with `NOT PROVEN` and gives your reason and the table: both are public. The specs that depend on it go on. Refused when the branch moved since the check. |
| `python3 .stip/stip.py reject <id> "<why>"` | Sends the spec back to its contract. |

An answer acts at the next run. `open` can also be asked for in the chat, by naming the spec: your agent runs it with your words in `--said`, kept in the history. The agents the engine starts cannot run it.

**No verdict.** A checker that reaches its plan's limit, crashes, runs out of time (`step_timeout_s`) or prints no readable verdict pauses the spec: no attempt is spent, no pull request opens, and `could_not_start` gives the reason. The next run only makes the check. A plan's limit is waited for like the others, even in plain text (see [When the plan's limit is reached](#when-the-plans-limit-is-reached)).

**After a CI fix.** A verdict counts for one commit. When the engine pushed a [CI fix](#ci-on-the-pr) and the CI is green, every criterion is checked once more, once per pull request, and the description is rewritten with the new table (an edit you made to it on GitHub is lost). The specs that depend on it wait for this check. When a criterion is not held, the pull request stays a draft and becomes `NOT PROVEN`, no builder starts, and `accept` needs `--reason`.

**Not with `builder_sandbox`.** The checker runs on your machine what the builder wrote, as the builder's own tests do without a sandbox. `run` exits 1 when both are set.

**For tools**, every spec of `status --json` has `criteria_check`, `null` without a check:

| Key | Holds |
|---|---|
| `head`, `at` | The full commit that was checked, and when. `""` and `null` when tests held the spec back before any check. |
| `runs` | How many checks gave a verdict. |
| `criteria` | One `{"id", "verdict", "quote", "readings", "evidence"}` per criterion, as the engine counts it. Like the notes, they are kept without the paths of your machine: relative inside the worktree and the repository, `~` for your home folder. |
| `notes` | What the checker saw that no criterion says. |
| `reason` | What is not held in a few words (`AC-1 not held`), or why the tests are red; `""` when all is held. |
| `held_back` | `"criteria"`, `"tests"`, or `""` when the spec is not held back. |
| `opened_anyway` | The reason given to `open`, or `""`. |

For a spec that is held back, `needs_you` keeps the kind `question` and lists the commands above that apply. The cockpit and the monitor show it as a parked question for now.

**What it costs.** Two checks per build at most, one more per answer and one after a CI fix, on the checker's plan. A checker can be wrong: a wrong refusal costs you one answer or one `open`.

## Builders in a sandbox

By default a builder is `agents.builder` running on your machine with `--permission-mode auto`, and it runs there the code and the tests it writes. The deny rules stop it from deciding for you; they do not stop a bad install script. With `builder_sandbox`, each builder step runs in a disposable sbx-burner sandbox, and only a patch comes back. The acceptance tests and the repository checks, which run the code the builder wrote, run in a sandbox too. So a run starts none of the builder's code on your machine, unless your own setup does it: git hooks that run files of the repository, or a reviewer that is not `claude`. Those two are yours to close; both are described below.

**Setting it up.** `.stip/config.json` carries `builder_sandbox`, a burner recipe id:

```json
"builder_sandbox": "dev/agent-dev"
```

`dev/agent-dev` is sbx-burner's coding agent: it works on a read-only copy of a repository inside a sandbox and returns a patch, a summary and its final JSON reply. Absent or empty, builders run as before. A value that is not a recipe id (`<category>/<name>`, in lowercase letters, digits and dashes) makes `run` exit 1 with the reason.

**What runs where.**

| In a sandbox | On your machine |
|---|---|
| Every step of the builder, with `burner run`: build attempts, review fixes and CI fixes, with whatever the builder runs (installs, the code, the tests it tries). | The engine itself, with `git` and `gh`: it commits, restores the locked files, opens the PR and reads its CI. |
| The acceptance tests and the `check` command, with `burner exec`: after each attempt, on the final commit, after a review fix or a CI fix, and for `check <id>`. | `git apply`, which puts the builder's patch into the worktree. It writes files and runs none of them. |
| | The reviewer (`agents.reviewer`), which can only read: see below. |
| | The agent that revises a draft (`agents.define`, or `agents.builder` without one). It works on the draft before the spec starts, never in a builder's worktree. |
| | The acceptance tests of a draft, at `approve` and for `check <id>` before the spec starts: you and the define agent wrote them, and no builder has touched them yet. `verify` also runs where you call it, on code that is already merged. |
| | The QA recipes and `try <id> --run`: burner already runs those in a sandbox of their own when it is installed (see [QA in burner](#qa-in-burner) and [Trying a PR](#trying-a-pr)). A try without a `port`, or with `--local`, runs on your machine. |

`builder_sandbox` is the one switch for all of it: without it, the builders and the checks run on your machine as before, and the reviewer keeps its own flags.

**The reviewer can only read.** The reviewer reads the builder's work on your machine, in the spec's worktree. With `builder_sandbox`, the engine changes the command of a `claude` reviewer so that it runs nothing from there, for the review of the build and for the review of a CI fix:

- **No settings file** (`--setting-sources=`). A hook in the worktree's `.claude/settings.json` is a command, and a builder can write that file.
- **Only tools that read** (`--tools=Read,Grep,Glob`): no Bash, no edits, no subagents. A `--tools` or `--setting-sources` of your own in `agents.reviewer` is replaced; the rest of the command is kept.
- **Your settings, not the builder's.** A relative path in its `--settings` is read from the checkout Stip runs from, not from the worktree.

Two consequences. The reviewer no longer loads the repository's `CLAUDE.md` by itself: it gets the contract, the diff and the inputs the spec cites, and can open any other file, so cite `AGENTS.md` in the spec's `inputs` when the review must follow it. And the engine knows only `claude`'s flags: when `agents.reviewer` is another program, or a wrapper around `claude`, make it read-only yourself.

**One thing left to you: git hooks.** The engine's own `git` commands (`commit`, `push`, `checkout`) run your repository's git hooks, on your machine. A builder cannot write in `.git/hooks`: `git apply` refuses a path under `.git`. But a hook often runs files that are in the repository, and a builder can change those:

- `core.hooksPath` points into the repository, as husky sets it up: the hook itself is a tracked file.
- A hook in `.git/hooks` reads a tracked file: pre-commit and its `.pre-commit-config.yaml`, lefthook and its `lefthook.yml`, or a hook of yours that calls `npm test` or a script of the repository.

The engine does not turn your hooks off by itself, because some protect you (a scan for secrets before a push) or are needed (git-lfs uploads its files in `pre-push`). When a hook of yours runs files of the repository, turn hooks off in the checkout Stip runs from before an unattended run. The specs' worktrees share that setting:

```sh
git config --local --get core.hooksPath  # note the value, if there is one
git config core.hooksPath /dev/null      # no hook runs, neither tracked ones nor those in .git/hooks
git config --unset core.hooksPath        # after the run; or set the value you noted
```

What those hooks checked is then left to `check`, which runs in the sandbox, and to the PR's CI. The same care applies to a git filter, diff driver or `core.fsmonitor` of your git config whose command is a file of the repository: `core.hooksPath` does not turn those off.

**The refusal.** With `builder_sandbox` set and no `burner` on `PATH`, `run` exits 1 before it starts anything, with `builder_sandbox is set but burner is not found`. No spec starts and no branch is created. A builder never falls back to the host, and neither do the checks: `check <id>` on a started spec exits 1 with `the sandbox could not run the checks: builder_sandbox is set but burner is not found`. `run --dry-run`, which builds nothing, still answers.

**The patch flow.** In place of `agents.builder`, each builder step runs, with the same `step_timeout_s`:

```sh
burner run <recipe> --target <worktree> --prompt-file .stip/state/<id>/steps/NN-<kind>/prompt.md --runs-dir .stip/state/<id>/sandbox --yes --json
```

1. burner copies the spec's worktree into a sandbox, runs its agent there with the step's prompt, and writes a run folder under `.stip/state/<id>/sandbox/`.
2. The engine reads burner's events on stdout and takes the last one whose `type` is `done`: its `report` is the path of `report.md`, and the run folder is the folder that holds it.
3. It applies `<run folder>/workspace/evidence/artifacts/changes.patch` to the worktree with `git apply`. This is where burner leaves the builder's work; no other folder is read. An empty patch changes nothing. A missing patch changes nothing either when `report.json` reports no change; when it reports one, the step fails (see the table below).
4. The step's reply is `reply.json` in the same `workspace/evidence/artifacts/` folder when present, else `summary.md` beside it, else nothing. The decisions and a parked question are read from it as from any builder's reply.
5. The step's cost is `metrics.cost_usd` of `report.json`, 0 when absent. Tokens are not tracked for a sandboxed step.

The prompt of such a step says that the builder commits nothing: burner forbids it, and the patch is the delivery. After the step, the engine commits what the patch left, restores the locked contract, acceptance tests and project inputs, runs the checks in a sandbox (see below), and the reviewer reads the diff. Which agent and which model run inside the sandbox are burner's defaults; `agents.builder` is not used for these steps.

**When the sandbox gives nothing usable.** Nothing is applied, and the step's reply is the reason:

| Reply | When |
|---|---|
| `the sandbox patch did not apply: <git's message>` | `git apply` refused the patch. It is all or nothing: no part of the patch reaches the worktree. |
| `the sandbox patch is missing: <the path it looked for>` | `report.json` reports a change (its `artifacts` list `artifacts/changes.patch`, or `metrics.files_changed` is above 0) and there is no `workspace/evidence/artifacts/changes.patch` in the run folder. The builder's work did not come back, and its reply is not read. |
| `the sandbox left a link instead of a file: <path>` | `changes.patch`, `reply.json` or `summary.md` is a symbolic link, sits under a linked folder, or is not a regular file inside the run folder. The file is not read and nothing is applied, even when the other files are sound. |
| `the sandbox gave no report: <reason>` | burner gave no `done` event, a `done` event without a report, or ran longer than the step timeout. The reason carries the last lines of burner's stderr. |
| `burner refused the run (exit 2): <burner's error line>` | burner exited 2 with no `done` event: it refused the command itself, for example an old burner without `--json` (`flag provided but not defined: -json`). The reason quotes burner's error line, not its usage listing. |
| `burner refused the run (exit 2, no usage listing: burner may have crashed; see <the step's output.txt>): <last lines>` | The same exit 2 with no `done` event, but burner printed no usage listing. Nothing tells a refusal from a crash that exits 2 here, so the reason says so and carries the last lines of burner's stderr, joined by ` \| `, and the path of the full output. |

An agent that could not start in the sandbox, because its login expired for instance, is not in this table: the spec pauses and no attempt is spent (see [When an agent could not start](#when-an-agent-could-not-start)).

For the first four, a build attempt then goes on as a red attempt: it counts in the budget, and the next attempt's prompt gives the reason. A review fix lost this way is recorded as not fixed, with the reason. A CI fix lost this way is undone, and the next CI fix gets the reason.

**A refused run parks the spec.** No attempt can fix a command that burner refuses, so a build attempt or a CI fix that burner refuses parks the spec after that one step, with the reason above as its question, and no other attempt starts. Repair burner (update sbx-burner so that `burner run` accepts `--yes --json`, its machine mode: never prompt, events as NDJSON on stdout), then answer the parked spec (`answer <id> "burner updated"`) and `run` again. When the reason says burner may have crashed, read the step's `output.txt` first: after a crash that will not repeat, answering and running again is enough. A refused review fix is recorded as not fixed, with the same reason: the review never gets a second round.

**The checks.** To decide green or red, the engine runs the acceptance command, then the `check` command when one is set, each in a sandbox of its own:

```sh
burner exec <worktree> --cmd '<command>' --runs-dir .stip/state/<id>/checks --timeout-min <N> --json
```

1. burner copies the spec's worktree into a fresh sandbox, installs its dependencies, runs the command there with `sh -c` and no network, removes the sandbox and prints one JSON object. Its run folders are under `.stip/state/<id>/checks/`.
2. The command is the same as on the host, with paths relative to the worktree: `tests/acceptance/<id>/...`, never a path of your machine.
3. The engine reads three fields of the JSON and nothing else: `exit_code` becomes the evidence's `code`, `output_tail` its `tail`, and a `timed_out` command with no failing exit code counts as exit 124, the code a timeout has on the host. The result is the last JSON object on burner's stdout that stands on its own: an `exit_code` nested in another object is not the command's.
4. The evidence keeps its shape, `{"cmd", "code", "tail"}`, plus `"where": "sandbox"`. Without `builder_sandbox` it says `"where": "host"`. The spec's notes say that the checks ran in a burner sandbox.
5. `<N>` is `test_timeout_s` in whole minutes, rounded up (600 seconds give 10). The engine waits 10 minutes more for the sandbox itself (its creation, the installs, its removal) before it stops burner.

A command that fails in the sandbox makes a red attempt, as on the host: its exit code and its output are in the evidence and in the next builder's prompt, which says that it ran in the sandbox with no network. `check <id>` on a started spec takes the same path: it prints `<id>: green on <commit> (checked in the sandbox)` or the failing output, and exits 0 or 2.

- **No network.** A test that downloads something, calls a remote API or installs a package while it runs fails in the sandbox, even when it passes on your machine. Make such a test work offline, or leave it out of the acceptance tests and of `check`.
- **A copy.** The command runs on a copy of the worktree, so what it writes never reaches the worktree or the branch.
- **The criteria come from the tail.** On the host the engine reads which criteria passed from the whole test output; here it has only `output_tail`. When the output is longer than what burner keeps, a criterion named before the kept part is not listed. The exit code still decides green or red.
- **Slower.** Each command is a sandbox to create, with its installs, and to remove. A build with a `check` uses two per evaluation, and at least two evaluations: after the attempt and on the final commit.

**When the sandbox cannot run the checks.** burner exits with an error, or prints no result with an exit code: it is not logged in, it is an old burner without `exec`, the sandbox did not start. Nothing is then known about the code, and the next attempt would meet the same sandbox. So the attempt is neither green nor red, no evidence is recorded for it, and the spec parks after that one step with its question:

| Question | When |
|---|---|
| `the sandbox could not run the checks (burner exec exit <n>): <burner's error line>` | burner exited with an error. This is burner's own exit code, never the command's, which is in the JSON. The line is the one before burner's usage listing when it prints one, else its last lines, joined by ` \| `. |
| `the sandbox could not run the checks: burner exec printed no result with an exit code: <its last lines>` | burner exited 0 without a JSON object that has an integer `exit_code`. |
| `the sandbox could not run the checks: burner exec ran longer than ...` | burner was still running 10 minutes after the command's own time limit, and the engine stopped it. |
| `the sandbox could not run the checks: builder_sandbox is set but burner is not found` | `burner` left the `PATH` during the run, or `check <id>` was called without it. |

The first three end with `Full output: .stip/state/<id>/checks/burner-exec.txt`: the `burner exec` line, its exit code, and all of its stdout and stderr.

The cause is the sandbox or the builder's own change, and burner's error line tells which. Repair the sandbox when it is the sandbox (`sbx login`, or `burner update --install` when burner has no `exec` command: it came with v0.2.0). When the builder's change does not install (burner exits 4, for example on a lock file out of sync with its manifest), there is nothing for you to repair: say in the answer what you want done. Then answer the parked spec (`answer <id> "logged in again"`) and `run` again. The work of the parked attempt is still in the worktree, so the next run checks it first, before any builder:

| The checks, after your answer | What happens |
|---|---|
| green | The spec goes on to the review and the PR. No attempt is spent. |
| red | The next attempt starts with your answer and the failing output. |
| still cannot run | One attempt starts with your answer and what burner printed, to repair what the builder's change broke. If the checks cannot run after it either, the spec parks again: each answer gives one attempt, never a loop. |
| still cannot run, and burner exits 3 (its code for a machine that is not ready: no sbx, no login) or is not on `PATH` | The spec parks again and no attempt is spent: no builder can repair your machine. |
| still cannot run, and the spec's budget is spent | The spec parks again and says so. It never becomes a PR whose checks did not run. Finish its branch yourself, or `reject` it. |

`check <id>` runs the same checks without changing the spec, to see whether the sandbox works again; when it does not, `check` exits 1 with the same reason and leaves the spec as it was.

The same happens after a review fix and after a CI fix, with one difference: the fix that could not be checked is undone before the spec parks. A review fix is recorded as not fixed (`it could not be checked`), and the review runs again once the spec resumes. A CI fix is not pushed, and the answer sends the next run back to the CI fix, as for a [parked CI fix](#ci-on-the-pr); the builder of the next fix gets your answer and what burner printed about the last one.

**Why links are refused.** The agent in the sandbox can write the run folder. A link there, such as `reply.json` pointing at a file of your machine, would make the engine read that file and copy it into the spec's record and pull request. So the engine reads these three files only when each is a regular file that really is inside the run folder, and it checks all three before it applies anything.

**The record.** The step keeps its folder as any other: `prompt.md`, `command.txt` (the `burner run` line), `output.txt` (burner's events) and `meta.json`, which also holds `sandbox`: `{"recipe", "run_dir", "patch", "error"}`. `patch` is the path of the applied patch, under `workspace/evidence/artifacts/`, or `null` when nothing was applied; `error` is the reason from the table above, or `null`. `status --json` gives `builder_sandbox` at the top level: the recipe, or `null`.

**What the sandbox needs.** sbx-burner v0.2.0 or later installed so that `burner` is on `PATH`, with both `burner run` and `burner exec`; `sbx login` run once (without it burner cannot start a sandbox: a builder step ends in `the sandbox gave no report`, and the checks park the spec); and the credentials of the agent burner runs inside the sandbox, set up as sbx-burner documents. The repository must install and test without the network once its dependencies are in place. A sandboxed step is slower than a local one: the sandbox starts and the repository is copied for each step and for each check command.

## The daily budget

Dollars matter when you pay by the token. On a subscription, the amounts Stip shows are what the same tokens would cost on the API: set no budget, and let [the plan's limit](#when-the-plans-limit-is-reached) be the budget.

A spec can have its own ceiling (`max_cost_usd`, none by default), but nothing in it limits a whole day: a keep-alive, a scheduler or a team of agents can approve and run specs all night, and ten specs at $10 each is $100 nobody chose. `daily_budget_usd` in `.stip/config.json` is one number that caps what the agents spend in a day:

```json
{"daily_budget_usd": 25}
```

There is none by default, and nothing changes without the key. `0` starts nothing. A value that is not a number of dollars, 0 or more, is refused: `run` exits 1 and names the key before it starts anything, since a budget nobody can read would cap nothing.

**What counts.** Today's spend is the cost of everything the agents did today, across all specs:

| What | Its cost |
|---|---|
| Every agent step, sandboxed or not: a build attempt, a review, its fix round, a CI fix and its review, a draft's revision (`revise`). | `cost_usd` of the step's record, `.stip/state/<id>/steps/NN-<kind>/meta.json`, or `.stip/state/<id>/previous/<k>/steps/NN-<kind>/meta.json` once the build was rejected and set aside. |
| Every QA run in burner: the QA of a spec during a run, `qa <id>` and `promote <target> --qa`. | `metrics.cost_usd` of burner's `report.json`, 0 when it has none. The engine keeps it in `.stip/state/qa-costs.ndjson`, one line per run that cost something. |

"Today" is the local date of the machine that runs the engine. A step or a QA run counts on the day it started, whenever it ends. The spend is read from these records each time it is needed, never kept as a running total, so every run and every command of the day sees the same number. A step whose agent reports no cost (another CLI than Claude Code, or a step stopped by its timeout) counts as 0. What burner does without an agent (`try --run`) costs nothing.

A spec's `cost_usd` includes its QA runs, so they count in its `max_cost_usd` too, when it has one.

**The pause.** Before each agent step and before each QA recipe, `run` compares today's spend with the budget. While the spend is at or over it, `run` starts neither:

- **A spec in progress stops before that step.** It keeps its worktree, its branch, its attempts and its evidence. Its history gets `paused: the daily budget ($25) is spent`, and it waits with the status `resume`. `status` says where it stopped, for instance `paused before its review: the next run with daily budget left continues it`.
- **A spec that has not started stays `approved`.**
- **An open PR whose CI is red stays `pr`.** Its CI is still read, which costs nothing, and its history gets the same `paused:` line once; the fix waits. The budget can also run out between a CI fix and the review of that fix: see [A CI fix held before its review](#a-ci-fix-held-before-its-review).
- **The run ends as usual and exits 0.** After the status it prints `daily budget spent: $25.43 of $25 today`. A run started while the budget is spent prints the same line and starts no agent step. Amounts are written without trailing zeros.

**The next run with budget left continues, it does not start over.** That is the next day's run, or the next run after you raise `daily_budget_usd`. A run that is still at work when the day changes, because it follows a CI, continues the paused specs itself and starts the approved ones; a CI fix that waits is left to the next run, and so is a raised `daily_budget_usd`, which a run reads only when it starts. A paused spec whose dependency was rejected meanwhile does not go on (see [After a rejection](#after-a-rejection)). Each paused spec goes on from the step it stopped before:

| It stopped before | The next run |
|---|---|
| A build attempt | Starts that attempt, with the same prompt it was going to get: the failure of the attempt before it, or the tech lead's answer. The attempts already used stay counted. |
| The review | Has the diff reviewed, with no build attempt before it. |
| The fix round of the review | Gives the review's findings their fix round, without a second review. |
| A QA recipe | Plays that recipe and the ones after it, keeps the results of the ones already played, then opens the PR. No builder runs again. |
| A CI fix | Reads the CI again and starts the fix if it is still red. |
| The review of a CI fix | Reads the CI again and, if it is still red, tests the held fix again, has it reviewed, then pushes it. |

**You can [work in the worktree](#working-in-a-specs-worktree) of a paused spec.** The engine does not review, test or push what you have not committed there:

| What the next run with budget left finds | What it does |
|---|---|
| Another branch is checked out in the worktree, wherever the spec stopped. | Leaves the spec as it is, until `bot/<id>` is checked out there again. |
| The spec was paused after its build (before its review, its review fix or its QA), and someone works in its worktree. | Leaves the spec as it is. `status`, `run --dry-run` and the monitor say `paused before its review, and someone works in its worktree: 2 uncommitted change(s) there (<path>)`. Commit or undo your changes on `bot/<id>`, and the run after that goes on. |
| The spec was paused after its build, and you committed on its branch. | Runs the checks again on your commit first. Green, it goes on from the step it stopped before, and a QA already begun is played again from its first recipe. Red, it goes back to a builder with the failure, within the attempts left, then to a new review. |
| The spec was paused before a build attempt. | Commits what is in the worktree, puts the approved contract, tests and project inputs back if they changed, then starts the attempt from there. |

An `answer <id> "<text>"` typed while a spec is paused before a build attempt is added to the prompt of that attempt. The other steps read no answer.

**What you start yourself runs anyway.** `qa <id>`, `promote <target> --qa` and `revise <id>` are started by a person: they run whatever the budget says, and their cost counts in today's spend.

**Seeing it.** `run --dry-run` ends with `Daily budget: $3.2 of $25 spent today` when the key is set, and names each spec the budget holds back: `- <id>: the daily budget ($25) is spent`; the monitor shows the same reason on that spec. `status --json` has `budget` at the top level: `{"daily_usd": 25, "spent_today_usd": 3.2}`, or `null` without the key (and for a value `run` refuses).

**A run can go over the budget by the steps already running.** A step's cost is known only when it ends. The steps that run when the budget is reached finish, so the day can end over the budget by at most what those steps cost: up to `max_parallel` of them. A QA recipe is one step here: when its first run fails, the second run that must reproduce the failure is not held back. Set the budget with that margin in mind. For the same reason, a spec that was starting when the budget ran out can pause before its first attempt: it then has its worktree and its branch, and waits as `resume` with 0 attempts instead of `approved`.

**Turning it off.** Remove `daily_budget_usd` from the config. The next run continues the paused specs. To go back to an engine from before the daily budget, do that first and let one run finish: an older engine does not know the pause, so it would start a paused spec's attempts again, and pay for a new CI fix where one is held.

### A CI fix held before its review

Nothing reaches the PR before it is reviewed. When the budget runs out once a CI fix is made and tested, or when its reviewer [could not start](#when-an-agent-could-not-start), the fix waits outside the worktree, on the ref `refs/stip/held/<id>` of your repository, which is never pushed. The worktree goes back to the PR's commit, so `try`, `check` and `qa <id>` run what the PR holds. `status` shows `CI fail: <check> (a tested fix waits for its review)`, followed by `: the reviewer could not start` in that case, and `git show refs/stip/held/<id>` shows the fix.

You can work in the worktree meanwhile, for instance to fix the CI yourself. The engine resets and cleans nothing there while a fix is held:

| What the next run with budget left finds | What it does |
|---|---|
| The CI passes. | Drops the held fix. The history says `ci fix dropped: the CI passed without it`. |
| The CI is red, and someone works in the worktree. | Leaves the worktree and the held fix as they are, prints why, and exits as usual. The history says `ci fix waits: someone works in its worktree`, once. Commit or undo your changes, and the run after that goes on. |
| The CI is red, and you committed in the worktree. | Drops the held fix, since the branch is no longer the one it was made for. The history says `ci fix dropped: the branch moved since the pause`, and the CI is followed as for any other commit. |

Once a run takes the fix up again, it stays held until it is pushed, or undone because the checks or the review refused it. A run that stops in between loses nothing: the next one starts again at the checks of the fix. When the sandbox cannot run them, the spec parks, and your answer sends the same fix to its checks again, not to a new builder.

When GitHub refuses the push of a held fix (a branch rule, no network), the fix stays held with its review. `status` says `(a reviewed fix waits for its push)` and `ci.error` why. The next runs test it again and only push it: no second review, whatever is left of the daily budget.

`accept` merges the PR as it is on GitHub: it warns that the held fix is not in the merge, then drops it. The commit of a dropped fix is in the spec's state, as `ci.last_fix.head`.

## When an agent could not start

An agent whose login expired ends at once, without reading a file. Nothing is wrong with the spec, and no builder can repair a login: only you can. So the spec pauses, no attempt is spent, and the work goes on by itself once the agent can start again.

**What counts.** An agent could not start when the last result it printed has `is_error` true, no cost and no output token. The engine reads that result in the agent's own output and, for a [builder in a sandbox](#builders-in-a-sandbox), in `logs/agent.log` of burner's run folder. An agent that worked and then failed (it cost something, or wrote something) spends its attempt as usual, and so does one that prints no such result or hits the step timeout. A network failure at the very start looks the same as an expired login, and pauses the spec too.

**What it does to the spec.** The spec keeps its worktree, its branch and its attempts. Its history gets `paused: the builder could not start: <first line of the agent's message>` (or `the reviewer`), and the run prints it with the spec's id. A run starts that agent once per spec, goes on with the other specs, then exits 0.

| The agent that could not start | The spec | The next run |
|---|---|---|
| The builder of an attempt | Waits as `resume`; the attempt is not counted. | Makes that same attempt, with the same prompt. |
| The reviewer | Waits as `resume`: no PR opens without its review. | Has the diff reviewed, with no other builder. |
| The builder of the review's fix round | Waits as `resume`; the one fix round is not spent. | Gives the findings their fix round, without a second review. |
| The [checker](#checking-the-criteria), also when it gives no verdict | Waits as `resume`; after a CI fix, stays `pr`. | Makes the check, and nothing else. |
| The builder of a CI fix | Stays `pr`; the PR is left as it is and the attempt is not counted. | Reads the CI again and makes the fix if it is still red. |
| The reviewer of a CI fix | Stays `pr`; the fix is not pushed. It is [held](#a-ci-fix-held-before-its-review), as when the daily budget is spent. | Reads the CI again and, if it is still red, tests the held fix again, has it reviewed, then pushes it. |

Until the next run, `needs_you` in `status --json` has an item of kind `error` for the spec, with the agent's message and the command `run`; the spec's `could_not_start` holds the same text, `""` otherwise. `status` and the monitor show it on the line of a paused spec. The line of an open PR names the agent: `CI fail: <check> (its fix waits: the builder could not start)`, or `(a tested fix waits for its review: the reviewer could not start)`. The message comes from the agent, so in the sandbox it names the command that signs in on this machine: for that builder, the text adds where to sign in.

**Signing in again.** Sign in where that agent runs, then start `run` again. There is nothing to answer or approve.

- **On this machine** (the reviewer, and the builder without `builder_sandbox`): run `claude auth login`. For unattended runs, `claude setup-token` gives a longer-lived token to set as `CLAUDE_CODE_OAUTH_TOKEN` in the environment that starts `run`.
- **In the sandbox** (the builder with `builder_sandbox`): that login is another one, and signing in on this machine does not renew it. Run `sbx run claude <a folder>`. The session opens with `Login expired`: type `/login` there, finish in the browser, and wait for `Login successful` before you leave. That login then serves every sandbox. `sbx login` is not this one: it signs in to Docker.

With another agent CLI, use its own login command.

**Going back to an older engine.** A paused spec is an ordinary `resume`, kept like a pause of the daily budget: an engine that knows the daily budget continues it from the same step.

### When the plan's limit is reached

`You've hit your session limit · resets 3am` is the one cause that passes by itself, so the run waits for it instead of ending in the middle of the night.

- **No attempt is spent**, even when the limit stops the agent in the middle of its work. What a builder had done stays in the worktree, and the next one is told to go on from there. The review's fix round starts again from the green build.
- **The run stays alive.** When a builder met the limit, no other spec starts: it would meet the same one. The run says `the plan's limit is reached (<message>): trying again at 03:01`, and its state in the cockpit, the monitor and `status --json` says what it waits for. `needs_you` stays empty for these specs: there is nothing to do.
- **It tries again** one minute after the moment the message gives, in the time zone it names. It tries every `limit_retry_s` seconds (900) when the message gives no time, or names a time zone this machine does not know, as in a container without time zone data. Then every step it stopped starts again, the fix of an open PR's CI included.
- **It gives up** after `limit_wait_hours` in all (12), and ends like a run whose agent could not start: the next run goes on. A limit that ends later than that, such as a weekly one, is not waited for: the run says it once, goes on with the specs that limit does not stop, still waits for a nearer one, and ends when nothing else is left. `0` does not wait at all.

A spend limit, an organisation's monthly limit or an empty credit balance does not pass by itself: that is an agent that could not start, and yours to settle.

The engine reads the limit in the JSON result an agent prints (`--output-format json` or `stream-json`). A builder that prints plain text spends its attempts on it. The [checker](#checking-the-criteria) may print plain text: its limit is recognized there too.

## Project inputs

The tech lead's own files tell the team what to build: `PRODUCT.md` (the users and their journeys), `DESIGN.md` (tokens, screens, voice), `ARCHITECTURE.md` (the technical decisions) and `AGENTS.md` (how the team works). `stip-define` reads them before its first round and offers the templates in `skills/stip-define/assets/` for a missing one, which it fills with you, never alone.

- **A spec cites what it relies on** in the `inputs` field of `spec.json`: a whole file (`PRODUCT.md`) or one section (`DESIGN.md#answer-screen`, the heading's GitHub anchor). A cited section runs to the next heading of the same or a higher level, and carries the file's YAML frontmatter with it, so the design tokens travel with a screen.
- **Approval reads the citations on the base branch** and records a hash of each. It refuses a citation whose file is not on the base branch, whose anchor matches no heading or several, or whose file has local changes that are not committed to the base branch yet.
- **The builders and the reviewer receive the cited texts** in their prompts, read from the commit the spec started from. The builder's prompt also names every project input as locked.
- **The project inputs are locked during a build.** A spec cannot own one in `files` or `docs`: approval refuses it. When an attempt or the review fix changes, adds or deletes a project input, the engine restores it, like the contract: the attempt counts as red, and a review fix is undone.
- **A changed citation stops the spec before it starts.** When a cited text changed on the base branch since approval, `run` sets the spec to `changed` and builds nothing for it; `status`, `run --dry-run` and the monitor name the citation. Read the new text, adjust the spec if needed, and approve it again. A change elsewhere in the file, outside the cited section, does not stop it. A spec already started keeps going, with a warning (⚠) in `status` and the monitor.
- **The list is configurable**: `project_inputs` in `.stip/config.json` replaces the default list (`PRODUCT.md`, `DESIGN.md`, `ARCHITECTURE.md`, `AGENTS.md`, `CLAUDE.md`, `design/`).

## What the engine guarantees

- **Evidence is the engine's, not the agent's.** "Green" means the acceptance tests and the repository checks passed, measured by the engine on the PR's commit. A PR is proven only when that evidence is on the last commit of its branch.
- **A doc that did not change is a remark, not a red build.** `docs` lists files, folders or globs (`docs/**/*.md` names `docs/a.md` too). A glob that starts at the root, such as `*.md`, claims every file, the [project inputs](#project-inputs) included, so an approval refuses it. The builder is asked to update them, and the engine looks at what changed. When a listed doc did not change, the reviewer is told and judges whether it now misleads its reader, the PR says `Docs not changed: <docs>`, and so do the notes. You decide.
- **Nothing you typed is destroyed.** The engine first commits what it removes from a spec's worktree on a private ref of your repository, except the files git ignores. See [Working in a spec's worktree](#working-in-a-specs-worktree).
- **The contract cannot drift.** Any change to the contract, the acceptance tests or the project inputs is reverted and costs an attempt. A contract or a test edited after approval, or a cited text changed on the base branch, needs a new approval (a corrected [setting](#settings-you-can-still-correct) does not).
- **Only the human approves, comments and revises a draft, answers, rejects, opens a pull request that is not proven, merges (a spec or a promotion) and sets the branch rules.** Builders and reviewers are blocked twice. Agents started by the engine get `STIP_AGENT` in their environment, and those commands refuse to run under it. The engine also passes every agent it starts with the `claude` command deny rules for `approve`, `comment`, `revise`, `answer`, `open`, `reject`, `accept`, `protect` and `gh pr merge`, and for edits to what decides a spec's limits (`.stip/drafts`, `.stip/state` and `.stip/config.json` of the main checkout), in its `--settings`, merged into the command's own `--settings` when it has some. These rules stop the tools that edit files, not every shell command: what keeps a builder away from your files is [the sandbox](#builders-in-a-sandbox). The deny rules are a Claude Code feature: an agent command that is not named `claude` (another CLI, or a wrapper script around `claude`) gets none, and only `STIP_AGENT` blocks it. To keep both guards with a wrapper, name it `claude` and let it forward `--settings`, or put the rules in a settings file the wrapped agent reads. The agent of your own conversation is different: it may run `approve`, `reject` and `open` when you say so in the chat, with your words recorded by `--said`, and `comment` and `revise` when you ask for them, so `init` writes project deny rules in `.claude/settings.json` only for `answer`, `accept`, `protect` and `gh pr merge` (and for edits to approved specs and acceptance tests). Run again, `init` removes the `approve` and `reject` rules an older version wrote and keeps every other rule. To keep your own agent from approving, add `"Bash(*stip.py approve*)"` and `"Bash(*stip.py reject*)"` back to `permissions.deny` and do not run `init` again, or put them in `.claude/settings.local.json`, which `init` never touches.
- **Parallel without conflicts.** Specs build in parallel, up to `max_parallel`, when the files they own do not overlap. The listed docs count as owned files, and a glob claims the directory it starts in. Files stay claimed until the branch is merged. A spec that depends on another one, or that owns some of its files, does not wait for your merge: it is stacked on that branch once it has a proven PR whose CI, if it has one, is green. For a shared file, the engine adds the other spec to its `depends_on`, so you merge them in that order. When you send the first one back, send the second one back too: it stands on code you refused, and nothing new starts on top of it. Where GitHub squashes or rebases pull requests, the second one would conflict with the first, so it waits for that merge instead. A spec that needs several branches starts on the one that holds the others; when none does, it waits until enough of them are merged, and `status` says which. Before `accept` merges a spec and deletes its branch, it moves the open PRs stacked on that branch to the base branch, so GitHub does not close them. A stacked spec whose dependency was merged during its build opens its PR on the base branch. A spec listing no files shares them with every other one, so it never builds beside another.
- **Nothing outlives a step.** Every command runs in its own process group, and the engine stops that group when the command ends or times out.
- **Every step leaves a record.** `.stip/state/<id>/steps/NN-<kind>/` keeps `prompt.md`, `command.txt`, `output.txt` and `meta.json` (duration, exit code, timeout, cost, tokens, session). The records of a rejected build move to `.stip/state/<id>/previous/<k>/steps/` when the spec is built again.
- **With `builder_sandbox`, a builder never runs on the host, and the engine runs what it wrote only in a sandbox.** Its steps go through `burner run`, the acceptance tests and the checks through `burner exec`, and `run` refuses to start without `burner`. A sandbox that cannot run the checks parks the spec; the engine never runs them on the host instead. Git hooks kept in a tracked folder are the exception. See [Builders in a sandbox](#builders-in-a-sandbox).

## Configuration (`.stip/config.json`)

| Key | Default | Meaning |
|---|---|---|
| `base` | `dev` if it exists | Branch the specs start from and PRs target. |
| `promotion` | `["staging", "main"]` | The branches above the base, in promotion order. `init --ci github` and `protect` cover the base and these, and `promote` takes one as its target. See [CI and branch rules](#ci-and-branch-rules) and [Promotion](#promotion). |
| `acceptance` | detected | Acceptance runner. `{tests}` expands to the test files, `{dir}` to their folder. A spec can override it. |
| `check` | `bash scripts/check.sh` if present | Repository checks run with every evaluation. |
| `max_parallel` | 3 | Specs built at the same time. |
| `max_attempts` | 6 | How many builder attempts a spec has, CI fixes included. `spec.json` can override it. |
| `max_cost_usd` | none | A ceiling in dollars per spec, for who pays by the token. `spec.json` can override it. An older `init` wrote `10.0` here: remove the line to have none. |
| `limit_retry_s`, `limit_wait_hours` | 900, 12 | When the plan's limit is reached: seconds between two tries when its message gives no time, and the longest a run waits in all (`0`: not at all). See [When the plan's limit is reached](#when-the-plans-limit-is-reached). |
| `daily_budget_usd` | none | What the agents may spend in one local day, across all specs, in dollars. Once today's spend reaches it, `run` starts no agent step and no QA: the specs pause, and a later run continues them. See [The daily budget](#the-daily-budget). |
| `max_diff_lines` | 400 | Above this, the PR says the diff is large. |
| `merge_method` | allowed by the repository | How `accept` merges a PR on GitHub: `merge`, `squash` or `rebase`. Without it, the engine asks GitHub and takes the first one the repository allows, in that order. |
| `step_timeout_s`, `test_timeout_s` | 1800, 600 | Time limits for one agent step and for one test run. |
| `ci_poll_s` | 60 | Seconds between two readings of a PR's checks, and between two looks for specs that can start while a run waits. See [CI on the PR](#ci-on-the-pr). |
| `ci_wait_s` | 1800 | The longest a run waits for the checks of one PR before it leaves its CI `pending` for the next run. It starts again after each rerun and each pushed fix; the jobs without a machine have their own limit, `ci_no_machine_reruns`. |
| `ci_no_machine_reruns` | 8 | How many times one run asks GitHub again, per spec, for a job that never got a machine, before it leaves the CI `pending` for the next run. |
| `qa_timeout_minutes` | 60 | The longest one burner run of a QA recipe may take before it is stopped and recorded as an `error`. See [QA in burner](#qa-in-burner). |
| `builder_sandbox` | none | A burner recipe id, such as `dev/agent-dev`: every builder step runs in a sandbox with `burner run`, and its patch is applied to the worktree. The acceptance tests and `check` then run in a sandbox too, with `burner exec`, and a `claude` reviewer can only read files. See [Builders in a sandbox](#builders-in-a-sandbox). |
| `qa_promote` | none | The promotion QA that `promote <target> --qa` runs: `{"recipes", "command", "port", "health", "pages"}`. See [QA at promotion](#qa-at-promotion). |
| `project_inputs` | see [Project inputs](#project-inputs) | The tech lead's files: locked during a build, and refused in a spec's `files` and `docs`. A folder ends with `/`. |
| `agents.builder`, `agents.reviewer` | Claude Code, see below | The command that runs an agent. The prompt goes on stdin, or into a file if an argument contains `{prompt_file}`. |
| `agents.checker` | none | The command of the agent that uses the product and checks each criterion before the PR opens. Not with `builder_sandbox`. See [Checking the criteria](#checking-the-criteria). |
| `agents.define` | `agents.builder` | The command of the agent that revises a draft from your comments. See [Revising a draft](#revising-a-draft). |

The default agents are `claude -p --permission-mode auto --output-format json --setting-sources project,local --strict-mcp-config`, with `--model sonnet` added for the reviewer. Leaving out the user's settings and MCP servers makes a run behave the same on every machine. It also keeps personal hooks out of the night. With `builder_sandbox`, the reviewer does not load the project's settings either (see [Builders in a sandbox](#builders-in-a-sandbox)). Claude Code also reads instruction files from the folders above the repository, for instance `~/.claude/CLAUDE.md` when the project sits under the home folder. So the engine passes `--settings` with `claudeMdExcludes` listing those files, and only the repository's own instructions apply (`"isolate": false` turns this off). The same `--settings` carries the deny rules for the human's commands, with or without `isolate`. An agent command that already has its own `--settings` (JSON or a file, written `--settings X` or `--settings=X`) keeps them: the engine adds the deny rules to its `permissions.deny` and leaves the rest alone, without `claudeMdExcludes`. If those settings cannot be read as a JSON object, the step stops with an error instead of starting an agent without the rules. The engine reads cost, tokens and session from Claude's JSON output. Any other CLI that takes a prompt and prints the agent's reply works too, though without cost or token tracking.

The builder ends its reply with `{"status": "done" | "park", "decisions": [{"decision", "why"}], "question"}`. The reviewer ends with `{"verdict": "ok" | "changes", "findings": [{"where", "problem", "severity"}]}`. A reply without that object counts as saying nothing, and the engine's tests still decide.

## Verified, and not yet

**Verified:**
- `tests/test_stip3_engine.py` drives the whole loop with a scripted agent. It covers:
  - red, then green;
  - acceptance tests changed by the agent, then restored;
  - an exhausted budget;
  - a park, an answer, then a resume;
  - a listed doc that did not change;
  - a review fix that is kept, and one that is undone;
  - parallel and overlapping specs;
  - stacking and merge order;
  - a step timeout that stops the agent's children;
  - the guard on human commands;
  - the checks at approval;
  - the event stream (`tests/test_stip3_events.py`, `tests/acceptance/events-log/`): one line per save, a framed run, parallel builds and several processes writing together, a torn line, `events` with its three options;
  - the gate (`tests/test_stip3_verify.py`, `tests/acceptance/verify-gate/`): `verify` on merged specs, in a fresh clone and in a worktree, a failing spec and a failing check, `verify --json`, the workflow written once by `init --ci github`, and `protect` printed, applied through a fake `gh`, and refused to an agent. Not observed yet: the workflow running on GitHub, and `protect --apply` against a real repository;
  - promotion (`tests/test_stip3_promote.py`, `tests/acceptance/promote/`): the carried specs and their try records, the chain, origin refs after a fetch, a PR created or updated through a fake `gh`, the `promotion` event, the refusals, `promote --json`. Not observed yet: a promotion PR opened on GitHub;
  - the try checklist (`tests/test_stip3_try.py`, `tests/acceptance/try-checklist/`): `--ok`, `--failed` with its note, the refused marks, an agent, `try.checks`, a mark untried again when its scenario changes, `accept` refused or merged with a reason, the rejection that carries the failed scenarios. Observed on GitHub since: PRs #21, #22 and #24 merged with a reason; the cockpit shows the checklist on its PR screen;
  - the sandboxed try (`tests/test_stip3_try.py`, `tests/acceptance/try-sandbox/`): `burner preview` called through a fake `burner`, `last_try`, a failed preview and an unreadable answer, the fallback, `--local`, `--sandbox`, an agent. Not observed yet: a try through the real sbx-burner;
  - QA in burner (`tests/test_stip3_qa.py`, `tests/acceptance/qa-run/`): `burner run` called through a fake `burner`, the counts, a failure that reproduces and one that does not, burner absent, no report, an unreadable report, a timeout, an unproven build, `qa <id>`, `accept` refused or merged with a reason, the notes and `status --json`; a report that played no scenario or whose numbers are all 0, which gives no verdict, and the `pages` of a try, handed to the recipes or refused by `approve` (`tests/acceptance/qa-honest/`). Not observed yet: a QA run through the real sbx-burner and its `qa/scenarios` recipe;
  - QA at promotion (`tests/test_stip3_promote_qa.py`, `tests/acceptance/promote-qa/`): `promote --qa` through a fake `burner`, the frozen commit and its removal, the project inputs given as prompt files, a failure that reproduces, burner absent, the refusals, the body and `promote --json`; the scenarios and the pages of the promoted web apps given to the `qa/` recipes alone, `qa_promote.pages`, and a body without a path of the machine (`tests/acceptance/qa-honest/`). Not observed yet: a promotion QA through the real sbx-burner and its `ux/`, `qa/scenarios` and `qa/a11y` recipes, and what those recipes do with `scenarios` and `pages`;
  - builders in a sandbox (`tests/test_stip3_builder_sandbox.py`, `tests/acceptance/builder-sandbox/`): `burner run` called through a fake `burner` for a build, a review fix and a CI fix, the patch applied, the reply and the cost, a patch that does not apply, no report, a timeout, a missing or empty patch, a park, the refusal without burner or with a malformed value, `status --json`. The files are read from the layout of a recorded real `burner run dev/agent-dev` (`tests/acceptance/sandbox-artifacts/`): the patch and the reply under `workspace/evidence/artifacts/`, a reported patch that is missing, a linked reply, patch, summary or folder. Observed with the real sbx-burner and its `dev/agent-dev` recipe too, on a throwaway app: whole builds and CI fixes;
  - the checks in a sandbox (`tests/test_stip3_checks_sandbox.py`, `tests/acceptance/checks-sandbox/`): `burner exec` called through a fake `burner` that runs the command in a copy of the worktree, a green and a red run, the evidence's `where`, a result on several lines, a nested exit code, a command stopped at its time limit, a burner that fails, has no `exec` or prints no result, the park, its answer and the checks that run first, a review fix and a CI fix that could not be checked, `check <id>`, the host unchanged. The flags are those `burner exec --help` lists. Observed with the real `burner exec` too, on a throwaway app: green checks and red ones. The fake `burner` of the older acceptance suites (`tests/acceptance/builder-sandbox/`, `sandbox-artifacts/` and, through the first, `burner-cli/`) has such an `exec` too, so their sandboxed builds end in a PR;
  - the revision of a draft (`tests/acceptance/revise/`, `ReviseTest` in `tests/test_stip3_engine.py`): comments and their place, a deleted comment, a revision by a scripted define agent and by the builder, the diff, a second revision, the undo, an approved spec that needs a new approval, the failures that change nothing, files outside the draft restored with a copy kept and the human's own left, a comment added while a revision runs, a second revision, an undo and a delete refused meanwhile, an agent and a started spec refused. Not observed yet: a revision by the real Claude Code agent;
  - a rejected spec built again (`tests/test_stip3_rebuild.py`, `tests/acceptance/rebuild-after-reject/`): the kept branch with the worktree's work and the remote's commits, a second rejection, the pull request closed through a fake `gh` and the remote branch deleted on a bare origin, a commit pushed just before that deletion, a diverged remote, a merged pull request, a stacked one, `gh` down, a stop in the middle that the next run finishes, a worktree that cannot be deleted, a git repository inside it, a rejection while the build still runs, a worktree left on a detached HEAD or on another branch, two rejected specs that share files, two stacked specs both rejected and built again once the upper pull request is closed, a paused spec that waits while the build below it is rejected, `previous_builds`. Observed on a GitHub repository too: a build rejected, closed with its reason and built again, and a diverged branch left alone;
  - the tech lead's commands typed while a run works on the same spec (`tests/test_stip3_taken_over.py`): a rejection, an approval, a merge, a ticked scenario and a try while the CI is followed, a rejection during a build, during its last check, during its review, while its pull request opens, while the old build is set aside, while the new worktree is made and while the spec before it starts, a spec approved again while it starts, an approval whose draft tests end after the run read the spec, a spec refused by the run then approved again, a dependency rejected while the spec above it waits to start or while its worktree is made, a sandbox try during a build and during a CI fix, and many writes at the same time;
  - work done by hand in a spec's worktree (`tests/test_stip3_budget.py`, `tests/test_stip3_checks_sandbox.py`): another branch checked out there before or during each step, uncommitted changes when a CI fix would start, a commit made during the checks, the review, the QA or the review of a CI fix, a merge refused while a commit is not pushed, a file typed while the checks run, what a try, a reviewer, a QA recipe or a killed run left there, an acceptance test edited before an attempt, a merge with uncommitted work, a git repository or a submodule inside the worktree. All with the scripted agent and fakes;
  - the daily budget (`tests/test_stip3_budget.py`, `tests/acceptance/daily-budget/`): the spend read from the step records and the QA costs of the day, a run that starts nothing, a pause before an attempt, the review, its fix round, a QA recipe, a CI fix and the review of a CI fix, each continued by the next run without starting over, a held CI fix kept off the worktree, left waiting while someone works there, and dropped when the CI passed without it, the branch moved or the PR was accepted, a held fix that outlives a run killed during its review and a sandbox that cannot check it, one that GitHub refuses, reviewed once and pushed later, a held fix on the last attempt that is not shown as out of budget, a paused spec whose worktree someone works in, or on whose branch someone committed, a run killed just after it checked such a commit, an answer typed during a pause, an approval refused while a build is under way, no CI fix on a rejected build, a run that follows a CI and goes on with the other specs when the day changes, `qa <id>`, `promote --qa` and `revise` that run anyway and count, a budget that is not a number, `run --dry-run` and `status --json`. All with the scripted agent, a fake `burner` and a fake `gh`. Observed on GitHub since, on a throwaway app with real sandboxes: one spec stopped by the budget before its review, before its CI fix and before the review of that fix, each time continued by the next run until its CI passed; and another that waited while its worktree had uncommitted work, then was checked again on a commit made by hand, reviewed, fixed and opened as a PR. Not observed yet: a real night stopped by the budget and continued the next day;
  - the check of the criteria (`tests/test_stip3_criteria_check.py`, `tests/acceptance/criteria-check/`): each verdict and what it must carry, a correction, a spec held back and each way out, a checker that gives no verdict, the check after a CI fix. With a scripted checker and a fake `gh`. What the sandbox of the Codex example allows was tried on macOS with `codex sandbox` (codex-cli 0.179.0) on 2026-12-25; a check by a real Codex through this engine was not observed yet;
  - an agent that could not start (`tests/test_stip3_cannot_start.py`, `tests/acceptance/agent-cannot-start/`): a builder, a sandboxed builder, a reviewer, the builder of a review fix, the builder and the reviewer of a CI fix, each started once by the run and again by the next one, no attempt spent, the other specs built meanwhile, an agent that worked and then failed. With scripted agents that answer what Claude Code answered with an expired login on 2026-12-22. Observed for real on the same day, on a lab project with PRs on GitHub: a builder in the sandbox whose login had expired, a signed-out builder and a signed-out reviewer on this machine, then a CI fix whose builder and later whose reviewer could not start. The next run went on from each of these steps, and a builder went on in the sandbox once someone had signed in there again;
  - project inputs (`tests/test_stip3_inputs.py`): citations recorded at approval, cited texts in the prompts, the lock, and a changed citation that stops a spec;
  - the CI on the PR (`tests/acceptance/ci-fix/`, `CiTest` in `tests/test_stip3_engine.py`): the wait, the required checks, the rerun, a fix pushed to the same PR and reviewed on its own diff, changes outside the spec undone, a fix undone for red tests or a finding, a park and its answer, a spent budget, a dependent that waits, a later run, and a job GitHub never started (`tests/acceptance/ci-no-machine/`): its reruns, their limit, a real failure beside it, a job that cannot be read, a rerun GitHub refuses. Through a fake `gh` and a bare origin. Observed on a GitHub repository too, on a throwaway app: a red check rerun once, then fixed by a builder, reviewed, pushed to the same PR and green. For a job without a machine, GitHub's answer about the job was recorded on this repository on 2026-12-22; its rerun by the engine was not observed there, nor what GitHub answers for a job it does not start for another reason than a missing machine;
  - the monitor: live activity and cost from a streaming agent, the snapshot, and the full screen in a pseudo-terminal.
- Two unattended runs on a lab project with the prototype of this engine: 3 stacked specs, then 2 parallel specs with draft PRs on GitHub.
- One unattended run with this engine on the same project: 2 parallel specs, green on the first attempt, reviewed, with draft PRs on GitHub, in 2 minutes for $1.68. CI passed on both PRs, and the two branches merged together pass every test. A second run with this engine built one more spec while the monitor followed it live: the agent's actions second by second, then the review, which found one medium finding, and the fix round that cleared it. It was green on the first attempt and ended in a draft PR, in 2 minutes for $1.12. Not observed in a real run yet: a red attempt followed by a green one, and a parked spec.

**Not yet built:** a failed QA sent back to the builder, the promotion QA in the cockpit, the daily budget in the cockpit, weekly or monthly budgets, risk classes and scheduled runs. Coming from Stip 2? See [the migration guide](migration-stip3.md).
