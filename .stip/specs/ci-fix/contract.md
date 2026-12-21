# ci-fix: Follow the PR's CI, rerun a red check once, then fix it within the budget

## Why
The engine proves a spec on the builder's machine, opens a draft PR, and stops looking. The PR's CI then runs on GitHub, and nobody watches it: on 2026-12-20, sbx-burner PR #32 was green locally and red in CI (a required `commitlint` check), and only a human noticed. A dependent spec can also start on a branch whose CI is red. The tech lead wants the engine to own the CI the way it owns the acceptance tests: wait for it, retry a flaky job for free, send a real failure back to a builder on the same PR, and stop with an explanation when no code change can fix it.

## Scope
- **Follow the CI.** When the repository is on GitHub, after opening a draft PR the run keeps that spec's worker going: it reads the PR's checks every `ci_poll_s` seconds (default 60) for at most `ci_wait_s` seconds (default 1800), until no counted check is pending. It reads them with `gh pr checks <pr> --json name,state,bucket,link,workflow`, parsing stdout whatever the exit code (gh exits non-zero while checks fail or are pending). The engine uses no other `gh` command for the CI than `gh pr checks`, `gh run rerun` and `gh run view`.
- **Which checks count.** The checks required by the base branch's rules, read with `gh pr checks <pr> --required --json ...`. When gh reports that no required checks exist, every check counts. A check that does not count is still recorded and shown, but never triggers a rerun or a fix.
- **The state.** The spec's state keeps `ci`: `state` (`pending`, `pass`, `fail`, or `none` when the repository is not on GitHub), `checks` (each with `name`, `bucket`, `required`, `link`), `reruns`, `fixes`, and when it was read. `status --json` shows it on every spec as `ci`, with `state` `none` when there is no CI to follow.
- **Rerun once, for free.** When a counted check fails, the engine first reruns its GitHub Actions run once with `gh run rerun <run-id> --failed`, the run id taken from the check's link (`/actions/runs/<run-id>/`). A check without such a link cannot be rerun. Then it waits again.
- **Fix within the spec's budget.** When a counted check is still red after the rerun, and the spec has attempts and cost left, the engine starts a builder on the same worktree. Its prompt names the failed checks and holds the tail of their logs (`gh run view <run-id> --log-failed`). The attempt counts in the spec's attempts and cost. After it, the engine undoes every change outside the spec's `files` and `docs` (so `.github/`, linter settings, the contract and the acceptance tests stay as they were), runs the acceptance tests and the checks itself as for any attempt, and has the reviewer read the diff of the fix alone. When the fix is green and keeps a clean review (no high or medium finding), the engine pushes it to the PR's branch and follows the CI again. A fix that is red or draws a high or medium finding is undone and counts as a used attempt.
- **Stop with an explanation.** When the builder judges that no change to the spec's files can fix the failure, it parks with its question, as in a build: the spec becomes `parked` and the question reaches the tech lead.
- **Out of budget.** When the CI is still red and the budget is spent, the spec stays `pr` with `ci.state` `fail`, and `needs_you` gets an item of kind `ci` for it, whose text names the failed checks.
- **Dependents wait for a green CI.** On a repository with CI, a dependency is ready only when its PR is proven and its `ci.state` is `pass` (or it is merged). `run --dry-run` says that a dependent waits for its dependency's CI.
- **A later run picks it up.** A run first reads the CI of every open PR whose `ci.state` is `pending` or `fail` with budget left, and acts on it as above, before or while it builds new specs.
- **Docs.** `docs/stip3.md` gains a section `## CI on the PR`: following the CI, `ci_wait_s` and `ci_poll_s`, which checks count (required ones), the free rerun, the fix within the budget, the park, the `ci` item in `needs_you`, and dependents waiting for a green CI. The configuration table lists `ci_wait_s` and `ci_poll_s`.

## Out of scope
- CI providers other than GitHub (`ci.state` is `none` there).
- The cockpit's display of the CI (spec `cockpit-ci`).
- Rerunning or fixing checks that are not required when the branch has rules.
- Merging, or marking a PR ready for review.
- A separate budget for CI fixes.

## Acceptance criteria (EARS)
- AC-1: When the run opens a PR on a repository on GitHub, the system shall read its checks every `ci_poll_s` until none is pending or `ci_wait_s` runs out, and record each check's name, bucket, required flag and link under `ci` in `status --json`.
- AC-2: When a counted check fails for the first time, the system shall rerun its GitHub Actions run once with `gh run rerun <run-id> --failed` before starting any builder, and record the rerun.
- AC-3: When a counted check is still red after the rerun and the spec has budget left, the system shall start a builder whose prompt names the failed check and holds its failed log, count the attempt, push the fix to the same PR's branch, and follow the CI again.
- AC-4: When a CI fix is green, the system shall have the reviewer read the diff of the fix alone, not the whole PR.
- AC-5: When a CI fix changes a file outside the spec's `files` and `docs`, the system shall undo that change before testing and pushing the fix.
- AC-6: When the builder parks during a CI fix, the system shall set the spec to `parked` with the builder's question, shown in `needs_you`.
- AC-7: While a counted check is red and the spec's budget is spent, the system shall keep the spec `pr` with `ci.state` `fail`, and list a `needs_you` item of kind `ci` naming the failed checks.
- AC-8: When the base branch has required checks, the system shall rerun or fix only those, and record the others with `required` false; when gh reports no required checks, the system shall count every check.
- AC-9: While a dependency's PR has a CI that is not green, the system shall not start the dependent, and `run --dry-run` shall say that it waits for the CI; once the CI is green, the dependent shall start.
- AC-10: When a run starts while a PR's `ci.state` is `pending`, the system shall read that CI again and record its new state.
- AC-11: When the repository is not on GitHub, the system shall show `ci.state` `none` and never wait for a CI.
- AC-12: When a reader opens `docs/stip3.md`, the section `## CI on the PR` shall explain `ci_wait_s`, `ci_poll_s`, the required checks, the rerun and the fix within the budget.

## Builders' latitude
- Decide alone: the structure of the CI loop (in the spec's worker or in the run loop), how many log lines go into the prompt, how duplicate check names (the same job from a push and a pull_request event) are merged, the wording of prompts, statuses and the `needs_you` text, the place of `ci` in the `needs_you` order, unit tests under `tests/`.
- Park: any change to the human commands, to the PR's base, to merging, any change to an acceptance test, a need for another `gh` command.

## Risks and rollback
- A run stays up to `ci_wait_s` longer per PR: the wait runs in the spec's worker, other specs keep building, and `ci_wait_s` bounds it.
- A fix weakens a check: changes outside the spec's files are undone, and the reviewer reads the fix's diff.
- gh output changes: the engine only relies on the `name`, `bucket` and `link` fields of `gh pr checks --json`.
- A paid fix for a flaky job: the free rerun comes first.
- Rollback: revert the merge; PRs then go back to being followed by the human.
