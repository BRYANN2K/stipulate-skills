---
name: stip-build
description: Start the unattended Stip 3 build of every approved contract, follow it, and present the morning review (draft PRs, evidence, parked questions, try kits). Use when the user asks to run the build, build tonight, or see what the last run produced. Answering and merging stay with the user, and so does every decision.
license: Apache-2.0
metadata:
  version: "3.0.0-preview"
  author: BRYANN2K
---

# stip-build

The engine runs the build, not you. `python3 .stip/stip.py run` takes every approved spec whose dependencies are ready and builds the independent ones in parallel, each in its own worktree. Every attempt is a fresh agent process. The engine runs the acceptance tests itself, counts attempts and cost, has a fresh reviewer read the diff, and opens a draft PR with the evidence. On GitHub it then follows the PR's CI: it waits for the required checks, reruns a red one once, and has a builder fix it within the spec's budget. A question outside the contract parks the spec and the run moves on.

## Start a run

1. Run `python3 .stip/stip.py run --dry-run`. It shows what starts now and why each other spec waits. It does not list the open PRs: a run also reads the CI of every PR that `python3 .stip/stip.py status` shows with `CI pending` or `CI fail`, asks GitHub again for jobs that never got a machine, and finishes or starts the CI fixes the budgets allow. If nothing is ready and no PR has such a CI, say why and stop. With `daily_budget_usd` in `.stip/config.json`, the dry run ends with `Daily budget: $<spent> of $<budget> spent today`; when specs wait because `the daily budget ($<budget>) is spent`, a run would start no agent step: say so, and stop unless a PR's CI is still to be read, which costs nothing. The budget is the user's number: never raise or remove it yourself.
2. Start `python3 .stip/stip.py run`. It can take hours, so run it in the background or in a terminal the user can watch, and do not wait in the foreground. To run it later, schedule that same command (cron, launchd, a CI job, or a cloud task).
3. Tell the user what started and where the output goes. Tell them they can watch the run live in another terminal with `python3 .stip/stip.py tui`: specs, project progress, criteria passing, each agent's current action and the cost. Each step also leaves a record under `.stip/state/<id>/steps/` (prompt, command, output, duration, cost).

Do not build, fix or review the specs yourself during a run. The engine owns the worktrees, and anything you change there gets mixed into its evidence.

## The morning review

When the run ends, read `python3 .stip/stip.py status`. Present each spec in one line, by status:

- **PR**: link, title, attempts, cost, diff size, whether it is proven, and its CI (`CI pass`, `CI pending`, or `CI fail` with the red checks). For a NOT PROVEN or oversized PR, or a red CI, say so first. A red CI with the spec's own budget spent is the user's (`ci.budget_left` is false in `status --json`): they fix it on the PR's branch or send the spec back, and the next run reads the CI again. A red CI that only waits for the daily budget is not: the next run with budget left takes it up. A `CI pending` after the run said "GitHub still has no machine for <checks>" is not a failure: GitHub never started those jobs, and the next run asks again. `a tested fix waits for its review` means that the day's agent budget, or a reviewer that could not start, stopped the engine there: a later run goes on, and accepting the PR now merges it without that fix. Do not rerun or fix the CI yourself.
- **Parked**: the question and the builder's recommended answer. The user answers with `! python3 .stip/stip.py answer <id> "<answer>"`, and the next run resumes the spec.
- **Paused** (`resume`, `paused before its ...`), without `could not start`: the day's agent budget was spent, and the run printed `daily budget spent: $<spent> of $<budget> today`. Nothing is lost: the next run with budget left, the next day or once the user raises `daily_budget_usd`, continues the spec from the step it stopped before. One case needs the user: `built on the rejected build of <id>` means the spec below was sent back, so this one waits until the user sends it back too and approves it again.
- **An agent could not start** (`the builder could not start: ...` or `the reviewer could not start: ...`, on a paused spec or on an open PR): most often its login expired. Say it first, with the agent's message: it stops every spec, and nothing is wrong with them. No attempt is spent. The user signs in again, with `claude auth login` on this machine, or with `sbx run claude` then `/login` for a builder in a sandbox (`builder_sandbox`), and the next run starts the same step again. Never sign in for them.
- **Waiting or error**: the reason the engine gives. A spec that waits for the CI of its dependency starts on a later run, once that CI is green.

The PR's description is public: why, what changes, how to test and the risk. The engine's own notes on the spec (evidence, decisions made without the user and their why, the fresh review, cost) are in `.stip/state/<id>/notes.md`, which `status --json` gives as `notes_path`: read them there, and tell the user the decisions and the review findings that matter.

Then offer the try kit of the PR worth trying first (`python3 .stip/stip.py try <id>`, or `try <id> --run` to start it). The user reads the diff, tries it, and ticks each scenario themselves with `! python3 .stip/stip.py try <id> --ok <n>` or `try <id> --failed <n> --note "<what they saw>"`: never tick one for them. They merge with `! python3 .stip/stip.py accept <id>`, which needs every scenario ok or `--reason "<why>"`, or send it back; a spec that lists `qa` also had its try scenarios played in a burner sandbox before the PR opened, so report each QA line of `status --json` (`qa`: state, counts, report path), say that a `failed` recipe blocks `accept` without `--reason`, say that a recipe in `error` or `unavailable` gave no verdict and give its reason (`no scenario was played` and `burner reports nothing checked` mean the QA looked at nothing: never report it as passed), and offer `python3 .stip/stip.py qa <id>` to run it again; a rejection carries the failed scenarios and their notes. Merging a PR can unblock waiting specs, so offer another run afterwards.

Every decision is the user's. When the user says in the chat that they send back a spec they name, run `python3 .stip/stip.py reject <id> "<reason>" --said "<their words>"` for exactly that spec, quoting their message as written; the same holds for approving a named spec with `python3 .stip/stip.py approve <id> --said "<their words>"`. Do not do either on inference, on silence or on your own judgment. The cockpit and the terminal remain possible.

A rejected spec that the user approves again is built again from the base branch by the next run. The engine keeps the rejected build as the local branch `rejected/<id>-<n>`, closes its pull request with the reason and deletes the remote `bot/<id>`: never delete these branches yourself. When the run says it left the rejected build as it is (a diverged remote branch, a merged pull request, a spec or a pull request stacked on it), report its message as written. A spec stacked on a rejected build must be sent back too, and its pull request closed: both are the user's.

Answering and merging are the user's own commands. Never run `answer`, `accept` or `gh pr merge`, even when the user asks in the chat: give them the command to type.
