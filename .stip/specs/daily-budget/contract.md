# daily-budget: pause the runs when the day's agent budget is spent

## Why
Each spec has its own cost ceiling (`max_cost_usd`), but nothing limits a whole day. Bots will start runs without a human: a keep-alive, a scheduler or a team of agents can approve and run specs all night, and ten specs at $10 each is $100 nobody chose. The tech lead needs one number that caps what the agents spend in a day, and a run that stops cleanly at that number and picks up where it stopped the next day, instead of failing the specs.

## Scope
- New config key `daily_budget_usd` (a number; none by default, so nothing changes without it).
- Today's spend is the cost of everything agents did today (local date), across all specs: every agent step (builder, reviewer, define; `cost_usd` of its record), sandboxed or not, and every QA run (`metrics.cost_usd` of burner's report.json, 0 when it has none): a spec's QA, `qa <id>` and `promote <target> --qa`. A real QA run costs about $0.20, and each spec has at least one.
- A spec's `cost_usd` includes its QA runs.
- Before each agent step and before a spec's QA, the engine compares today's spend with the budget. When the spend is at or over it, it starts neither:
  - a spec in progress stops before that step, keeps its worktree, branch and attempts, and its history gets `paused: the daily budget ($<budget>) is spent`;
  - specs not started yet stay approved;
  - the run prints `daily budget spent: $<spent> of $<budget> today` and exits 0.
- The next `run` on a day with budget left continues a paused spec from where it stopped (next attempt, its review, or its QA), without starting it over.
- `qa <id>` and `promote <target> --qa` are started by a person: they run whatever the budget says, and count.
- `run --dry-run` prints `Daily budget: $<spent> of $<budget> spent today` when the key is set.
- `status --json` has `budget`: `{"daily_usd": <budget>, "spent_today_usd": <spent>}`, or `null` without the key.
- docs/stip3.md explains `daily_budget_usd`, what counts, and the pause.

## Out of scope
- What burner does without an agent (`try --run`, `burner exec`): it costs nothing.
- Weekly or monthly budgets, budgets per person.
- The cockpit screen.

## Acceptance criteria (EARS)
- AC-1: While today's spend is at or over `daily_budget_usd`, `run` shall start no agent step, shall print `daily budget spent: $<spent> of $<budget> today` and shall exit 0, and approved specs shall stay approved.
- AC-2: When the budget is spent during a run, the spec in progress shall stop before its next agent step with `paused: the daily budget ($<budget>) is spent` in its history, keeping its attempts and worktree.
- AC-3: When a later run has budget left, it shall continue the paused spec with its next attempt, and the spec shall reach its PR without restarting its attempts.
- AC-4: When `daily_budget_usd` is set, `status --json` shall show `budget` with `daily_usd` and `spent_today_usd`, and `run --dry-run` shall print `Daily budget: $<spent> of $<budget> spent today`; without the key, `budget` shall be `null`.
- AC-5: When a QA run ends, its reported cost shall be in today's spend; for a spec's QA it shall also be in the spec's `cost_usd`.
- AC-6: If the budget is spent when a spec's build is ready for its QA, then the spec shall pause before the QA, and the next run with budget left shall play the QA and open the PR without another build attempt.

## How it is tested
- AC-1: no budget left
  1. Set `daily_budget_usd` to 0.001, and record an agent step of $0.01 started today in an earlier spec's steps (or spend it with a first run).
  2. Approve a spec and run.
  → Exit 0, the line `daily budget spent:` printed, the fake agent not called, the spec still approved.
- AC-2 and AC-3: a pause, then the next day's run
  1. Set `daily_budget_usd` to 0.015; the fake agent costs $0.01 a call; plan alpha = wrong, wrong, right.
  2. Run: attempts 1 and 2 run ($0.02), then the run pauses before attempt 3.
  → Exit 0; alpha has 2 attempts, a `paused: the daily budget ($0.015) is spent` event, and its worktree.
  3. Raise `daily_budget_usd` to 1 and run again.
  → Alpha's attempt 3 runs, it goes green and reaches `pr` with 3 attempts in all.
- AC-4: the views
  1. With the key at 0.5 and $0.01 spent today: `status --json` and `run --dry-run`.
  → `budget` is `{"daily_usd": 0.5, "spent_today_usd": 0.01}`; the dry run prints `Daily budget: $0.01 of $0.5 spent today`.
  2. Without the key: `status --json`.
  → `budget` is `null`.
- AC-5: a QA run that costs $0.5
  1. A spec with `qa`, a fake burner whose report says `cost_usd` 0.5, a budget of 10; run, then `qa <id>`.
  → Today's spend goes over 0.5, then over 1; the spec's cost holds the QA's.
- AC-6: no budget left for the QA
  1. The same spec with a budget of 0.015: the build and the review spend $0.02.
  → No burner run; the `paused:` event. With a budget of 10, the next run plays the QA once, opens the PR, and calls no builder.

## Builders' latitude
- Decide alone: where the spend is computed and cached, the money formatting beyond the quoted lines, how a paused spec is marked internally.
- Park: a new spec status visible to the cockpit, or any change to `max_cost_usd`.

## Risks and rollback
- A step's cost is known only after it ends, so a run can go over the budget by at most the steps already running (up to `max_parallel`). The docs say so.
- Rollback: remove `daily_budget_usd` from the config; revert the merge commit.
