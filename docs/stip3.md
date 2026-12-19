# Stip 3 (preview)

Stip 3 turns the developer into a tech lead with a team of agents. You discuss an idea until it holds, approve an executable contract, and the engine builds it unattended (overnight if you like). In the morning you get draft pull requests carrying their own evidence. You read the diff, try it locally, and merge.

It ships as two preview skills next to the seven 2.x skills, which are unchanged: `stip-define` and `stip-build`. They share one engine, `scripts/stip.py` (Python 3.10+, standard library only). Install them with `python3 scripts/install.py --destination <skills dir> --preview`.

## The cycle

1. **Define** (`stip-define`). The agent challenges the idea for at least three rounds: the strongest counter-argument, a pre-mortem, an alternative, and numbered questions with recommended answers. When you declare agreement, it splits the idea into specs, each with:
   - EARS acceptance criteria;
   - acceptance tests that fail today;
   - what builders may decide alone;
   - the files and docs the spec owns;
   - its dependencies and a try kit.
2. **Approve** (you). `python3 .stip/stip.py approve <id>` locks the contract and its tests under one hash. Approval is refused while questions are open, while the template is still there, or when the tests already pass.
3. **Build** (`stip-build`, or `python3 .stip/stip.py run`, run directly or from a schedule). For each ready spec, the engine:
   - creates a branch `bot/<id>` and a worktree with the approved contract committed;
   - starts one fresh builder process per attempt;
   - after each attempt, restores the contract if it changed, commits leftovers, and runs the acceptance tests, the repository checks and the docs check itself;
   - when a check fails, sends the output into the next attempt, until green or out of budget (attempts or cost);
   - has a fresh reviewer, on another model, read the engine-computed diff, then gives its high and medium findings one fix round, whatever verdict it gave (a round that breaks the tests is undone);
   - opens a draft PR, or writes `.stip/state/<id>/PR.md` when the repository is not on GitHub.
4. **Morning review** (you). Use `status`, `try <id> [--run]`, then `accept <id>` to merge, `reject <id> "<why>"` to send the spec back, or `answer <id> "<answer>"` for a parked question. The next run resumes a spec once its question is answered.

## What the engine guarantees

- **Evidence is the engine's, not the agent's.** "Green" means the acceptance tests and the repository checks passed and every listed doc changed, all measured by the engine on the PR's commit.
- **The contract cannot drift.** Any change to the contract or the acceptance tests is reverted and costs an attempt. A draft edited after approval needs a new approval.
- **Only the human approves, answers, rejects and merges.** Agents started by the engine get `STIP_AGENT` in their environment, and those commands refuse to run under it. `init` also writes Claude Code deny rules for them.
- **Parallel without conflicts.** Specs build in parallel, up to `max_parallel`, when the files they own do not overlap. The listed docs count as owned files, and a glob claims the directory it starts in. Files stay claimed until the branch is merged. A dependent spec is stacked on its dependency's branch once that dependency has a proven PR. A spec listing no files runs alone.
- **Nothing outlives a step.** Every command runs in its own process group, and the engine stops that group when the command ends or times out.
- **Every step leaves a record.** `.stip/state/<id>/steps/NN-<kind>/` keeps `prompt.md`, `command.txt`, `output.txt` and `meta.json` (duration, exit code, timeout, cost, session).

## Configuration (`.stip/config.json`)

| Key | Default | Meaning |
|---|---|---|
| `base` | `dev` if it exists | Branch the specs start from and PRs target. |
| `acceptance` | detected | Acceptance runner. `{tests}` expands to the test files, `{dir}` to their folder. A spec can override it. |
| `check` | `bash scripts/check.sh` if present | Repository checks run with every evaluation. |
| `max_parallel` | 3 | Specs built at the same time. |
| `max_attempts`, `max_cost_usd` | 6, 10 | Default budgets per spec. `spec.json` can override them. |
| `max_diff_lines` | 400 | Above this, the PR says the diff is large. |
| `step_timeout_s`, `test_timeout_s` | 1800, 600 | Time limits for one agent step and for one test run. |
| `agents.builder`, `agents.reviewer` | Claude Code, see below | The command that runs an agent. The prompt goes on stdin, or into a file if an argument contains `{prompt_file}`. |

The default agents are `claude -p --permission-mode auto --output-format json --setting-sources project,local --strict-mcp-config`, with `--model sonnet` added for the reviewer. Leaving out the user's settings and MCP servers makes a run behave the same on every machine. It also keeps personal hooks out of the night. Claude Code also reads instruction files from the folders above the repository, for instance `~/.claude/CLAUDE.md` when the project sits under the home folder. So the engine passes `--settings` with `claudeMdExcludes` listing those files, and only the repository's own instructions apply (`"isolate": false` turns this off). The engine reads cost and session from Claude's JSON output. Any other CLI that takes a prompt and prints the agent's reply works too, though without cost tracking.

The builder ends its reply with `{"status": "done" | "park", "decisions": [{"decision", "why"}], "question"}`. The reviewer ends with `{"verdict": "ok" | "changes", "findings": [{"where", "problem", "severity"}]}`. A reply without that object counts as saying nothing, and the engine's tests still decide.

## Verified, and not yet

**Verified:**
- `tests/test_stip3_engine.py` drives the whole loop with a scripted agent. It covers:
  - red, then green;
  - acceptance tests changed by the agent, then restored;
  - an exhausted budget;
  - a park, an answer, then a resume;
  - missing docs;
  - a review fix that is kept, and one that is undone;
  - parallel and overlapping specs;
  - stacking and merge order;
  - a step timeout that stops the agent's children;
  - the guard on human commands;
  - the checks at approval.
- Two unattended runs on a lab project with the prototype of this engine: 3 stacked specs, then 2 parallel specs with draft PRs on GitHub.

**Not yet built:** generating CI and branch protection at setup, `dev` → `staging` → `main` promotion, risk classes, scheduled runs, and a migration guide from 2.x.
