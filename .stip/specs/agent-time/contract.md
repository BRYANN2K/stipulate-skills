# agent-time: show the agents' time and the total time of each spec

## Why
The cockpit shows one duration per spec, from its start to its draft PR. It is read as the agents' time, but it is not. It counts the tests and checks between attempts, and the time a parked spec waits for an answer. It leaves out everything after the PR: the CI, and the CI fixes. On revise (2026-12-20) the cockpit said 30 min, while the agents had worked 41 min, 21 of them fixing the CI after the PR. The tech lead needs both numbers: what the agents cost in time, and how long the spec took to be ready. In the same pass, the PR's public body still says `Large diff`, an engine note that belongs in notes.md.

## Scope
- `status --json` gives each started spec `time`: `agents`, the seconds of every agent step of the spec, CI fixes and reviews included; and `total`, the seconds from its start until it was ready for the human.
- The home's detail shows `COST` as `$<cost> · try <a>/<m> · agents <X> · total <Y>` when the spec has `time`, and as before when it has none.
- The PR's public body no longer holds `Large diff`; notes.md keeps it.
- `docs/stip3.md` explains `time.agents` and `time.total` in `## For tools and bots`.

## Out of scope
- The time of a draft's revisions (revise keeps its own `seconds`).
- The PR screen's crumb.
- Budgets in time: the budget stays in dollars.

## Acceptance criteria (EARS)
- AC-1: When a spec has started, `status --json` shall show on it `time.agents`: the sum of the seconds of its agent steps (builds, reviews, fixes, CI fixes and their reviews), as each step's `meta.json` records them. A spec that has not started shall have `time` null.
- AC-2: `time.total` shall be the seconds from the spec's `started_at` until it was ready: the time the engine saw its CI pass (`ci.at`) when its CI passed, the draft PR's time when the PR has no CI; while the spec builds, is parked, has an error, waits for its CI or fixes it, until now.
- AC-3: When the home's detail shows a spec with `time`, the `COST` row shall read `$<cost> · try <a>/<m> · agents <X> · total <Y>`, with X and Y in the cockpit's duration format (`21 min`, `1 h 05 min`); for a spec without `time`, the row shall stay as before.
- AC-4: If a spec's diff is over `max_diff_lines`, then the PR's public body shall not hold `Large diff`, and notes.md shall.
- AC-5: `docs/stip3.md`, section `## For tools and bots`, shall explain `time.agents` and `time.total`.

## How it is tested
- AC-1: The agents' time is the sum of the steps
  1. A throwaway repository; spec alpha built red then green, so it has two builds and a review.
  2. Read status --json, and each step's meta.json.
  → time.agents is the sum of the steps' seconds; a spec only approved has time null.
- AC-2: The total stops when the spec is ready
  1. A built spec whose state says it started at 10:00 and its CI passed at 10:40.
  2. The same spec with no CI and its draft PR at 10:25; then parked, started an hour ago.
  → total is 2400 s, then 1500 s, then about 3600 s.
- AC-3: The home shows both times
  1. A fake engine whose spec has time 1260 s of agents and 2280 s in total.
  → COST reads "agents 21 min · total 38 min"; a spec without time shows "28 min" and no "agents".
- AC-4: Large diff stays private
  1. A project whose max_diff_lines is 1; build spec alpha.
  → PR.md has no "Large diff"; notes.md has it.
- AC-5: The docs
  1. Read the section For tools and bots.
  → It names time.agents and time.total.

## Builders' latitude
- Decide alone: where the seconds are summed, how a step without `seconds` counts (as zero), the wording of the docs.
- Park: a change to the budget, a new key in the cockpit, a change to another screen.

## Risks and rollback
- A spec built before steps recorded `seconds` shows a smaller agents' time: its missing steps count as zero.
- Rollback: revert the merge.
