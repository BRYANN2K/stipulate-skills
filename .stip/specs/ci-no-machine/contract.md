# ci-no-machine: rerun a CI job GitHub never started

## Why
When GitHub has no machine for a job, it ends the job after 15 minutes as `cancelled`: no runner, no step, and the note "The job was not acquired by Runner of type hosted even after multiple attempts". The engine reads that as a red check. It spends the commit's one free rerun, then pays a builder to fix code that has nothing wrong. The builder can only park, so a human has to answer for GitHub.

Measured on this repository from 2026-12-20 to 22: 25 of 317 macOS jobs never got a machine. It stopped `burner-cli` until a human answered, and started a useless builder on `sandbox-artifacts` after two such rounds.

What GitHub answers for such a job (`gh api repos/<owner>/<repo>/actions/jobs/<job id>`, recorded): `"status": "completed", "conclusion": "cancelled", "runner_id": 0, "runner_name": "", "steps": []`. A job that ran has a `runner_name` and steps.

## Scope
- For each counted check that is red and whose link names a job (`…/actions/runs/<run>/job/<job>`), the engine reads that job with `gh api repos/<owner>/<repo>/actions/jobs/<job>`, owner, repository and job taken from the link. A completed job without a runner name and without a step never started.
- A check that never started has no verdict: it is not red. When no counted check is really red, the CI state is `pending` and the engine asks GitHub again: `gh run rerun <run> --failed`, once per run that holds such a job and is over, then it keeps waiting. This spends neither the commit's free rerun, nor an attempt, nor money.
- At most `ci_no_machine_reruns` such reruns per spec and per `stip run` (.stip/config.json, default 8). After that no builder starts either: the spec keeps its open PR with a pending CI, the run says so, and the next `stip run` tries again with a new count.
- When another counted check is really red, the engine does what it does today for that one, and names only that one to the builder.
- When GitHub's answer about a job cannot be read, the check stays red, as today.
- `ci.no_machine` in the spec's state and in `status --json`: the names of the checks waiting for a machine, an empty list when there are none. Their `bucket` is `pending` in `ci.checks`. The run says `<id>: GitHub had no machine for <names>: rerun <n>`, and at the limit `<id>: GitHub still has no machine for <names>`.
- docs/stip3.md explains it where it explains the CI on the PR.

## Out of scope
- What the cockpit and the monitor draw: `pending`, as for any CI that runs.
- Cancelling a job that still waits in GitHub's queue.
- Other CI services than GitHub Actions.

## Acceptance criteria (EARS)
- AC-1: When a check never started, the engine shall rerun its run without a builder, without the free rerun and without an attempt, until it gets a verdict.
- AC-2: When the job then runs and fails once, the engine shall still have the commit's free rerun.
- AC-3: When one check never started and another is really red, the builder's prompt shall name the red one only.
- AC-4: If GitHub gives no machine after `ci_no_machine_reruns` reruns, then the run shall end without a builder, the PR open and the CI `pending`, and the next `stip run` shall try again.
- AC-5: If the job cannot be read, then the engine shall treat the check as red, as today.
- AC-6: When a reader opens docs/stip3.md, they shall find `ci_no_machine_reruns` and what a job without a machine does.

## How it is tested
The fake GitHub of `ci-fix`, with a check that has no machine for its first N rounds and the job's answer recorded above.
- AC-1: no machine twice, then green
  → 2 reruns with `--failed`, 1 builder call, 1 attempt, `ci.reruns` 0, CI `pass`.
- AC-2: no machine once, then a flaky failure
  → 2 reruns, 1 of them the free one, 1 builder call, CI `pass`.
- AC-3: `lint` has no machine, `test` fails until the code is fixed
  → The fix prompt names `test`, not `lint`.
- AC-4: never a machine, a limit of 2
  → 2 reruns, no fix, status `pr`, CI `pending`, `ci.no_machine` is `["test"]`; a second `stip run` reruns 2 more times.
- AC-5: `gh api` fails
  → The free rerun, then a builder.
- AC-6: docs/stip3.md
  → It explains `ci_no_machine_reruns` and a job without a machine.

## Builders' latitude
- Decide alone: where the job is read, how often, how the answer is kept for one round.
- Park: anything that would turn a job that ran and failed into a pending check.

## Risks and rollback
- A run lasts longer while GitHub has no machine: at most 8 rounds of 15 minutes by default, against a paid builder today.
- Rollback: revert the merge commit; the state's new key is ignored by the engine of today.
