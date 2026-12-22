# agent-cannot-start: pause a spec whose agent cannot start, and say why

## Why
On 2026-12-22 the Claude login of the sandbox expired during a run. The engine started four builders in two minutes. Each one ended within a second, at $0, without reading a file. The spec lost all its attempts and ended in a `NOT PROVEN` PR that never says that nobody was signed in. At night, that would be every spec of the queue. Nothing was wrong with the spec, and no builder can repair a login: only the tech lead can, and then the work should go on by itself.

A reviewer that cannot start does as much harm, silently: its verdict is `none`, so the PR opens, or a CI fix is pushed, without a review.

What claude answered (recorded): exit 1, and as the last line of its JSON output
`{"type":"result","subtype":"success","is_error":true,"terminal_reason":"api_error","num_turns":1,"total_cost_usd":0,"usage":{"input_tokens":0,"output_tokens":0},"result":"Failed to authenticate: this login reached its time limit and cannot be renewed. Run claude auth login to sign in again, …"}`.
In the sandbox that line is in `logs/agent.log`, in burner's run folder. Burner exits 4 and `run.status` in its `report.json` is `agent failed or timed out`.

## Scope
- An agent could not start when its last result has `is_error` true, no cost and no output token. The engine reads that result in the agent's own output, and for a sandboxed builder in `logs/agent.log` of burner's run folder.
- The spec then pauses at that step, as when the daily budget is spent: it keeps its worktree, its branch and its attempts, and the next `run` starts the same step again. The step spends no attempt, and not the review's one fix round either.
- The spec's history gets `paused: the <builder or reviewer> could not start: <first line of the agent's message>`, and the run prints it with the spec's id.
- A run starts a blocked step once per spec. It goes on with the other specs, then ends with exit 0.
- On an open PR, a CI fix whose builder could not start leaves the PR as it is. A CI fix whose reviewer could not start is not pushed: it waits for its review, as when the daily budget is spent.
- Until the next run, `needs_you` in `status --json` has an item of kind `error` for the spec, with the agent's message and the command `run`.
- docs/stip3.md explains it, with how to sign in again on this machine and in the sandbox.

## Out of scope
- An agent that worked and then failed (a cost, or output tokens): its attempt counts, as today.
- The step timeout, and what burner refuses (`burner refused the run`): as today.
- Signing in for the tech lead, or warning before a login expires.
- The define agent of `revise`, which already reports its error to the person who started it.

## Acceptance criteria (EARS)
- AC-1: When a builder could not start, the engine shall pause the spec with no attempt spent and no PR, with the agent's message in its history, and the run shall exit 0 after starting that builder once.
- AC-2: When the builder can start again, the next run shall make that same attempt and open the PR.
- AC-3: When a sandboxed builder could not start, the engine shall read the message in burner's run folder and pause the spec the same way.
- AC-4: If the reviewer could not start, then the spec shall pause before its review, and the next run shall review it without another builder.
- AC-5: When an agent worked and then failed, its attempt shall count, as today.
- AC-6: When the builder of a CI fix could not start, the PR shall stay open with no attempt spent, and the next run shall make the fix.
- AC-7: If the reviewer of a CI fix could not start, then the fix shall not be pushed until a later run has reviewed it.
- AC-8: While a spec waits for an agent that could not start, `needs_you` shall hold an item for it with the agent's message.
- AC-9: When a reader opens docs/stip3.md, they shall find what an agent that could not start does to a spec, and how to sign in again.

## How it is tested
Scripted agents that answer the line recorded above while a mark says that they are signed out.
- AC-1: the builder is signed out
  1. Approve alpha and run with the builder signed out.
  → Exit 0, one builder started, 0 attempts, no PR, `paused: the builder could not start: Failed to authenticate` in the history and in the output.
- AC-2: then it is signed in
  1. Run again.
  → Alpha is a proven PR with 1 attempt.
- AC-3: the same with `builder_sandbox` and a fake burner that leaves the recorded `logs/agent.log`
  → The same pause, then the same PR.
- AC-4: only the reviewer is signed out
  → The build is green, alpha has no PR. After signing in, the next run reviews it and opens the PR, with 1 builder in all.
- AC-5: the builder answers `is_error` with a cost of $0.02 and 120 output tokens
  → The attempts are spent, as today.
- AC-6: the fake GitHub of `ci-fix`, a red CI, and the builder signed out for the CI fix only
  → The PR stays open with 1 attempt. After signing in, the next run pushes the fix: 2 attempts, CI `pass`.
- AC-7: the same, with the reviewer signed out for the CI fix only
  → The fix is not on GitHub. After signing in, the next run reviews it and pushes it, with no other builder.
- AC-8: `status --json` after the first run of AC-1
  → `needs_you` names alpha, with `Failed to authenticate` in its text.
- AC-9: docs/stip3.md
  → It says `could not start`, `claude auth login` and `sbx run claude`.

## Builders' latitude
- Decide alone: how the pause is kept in the state, how much of a long message is shown, whether `status` shows it on the spec's line too.
- Park: a new spec status, a new kind in `needs_you`, or any change to what a parked spec is.

## Risks and rollback
- An agent CLI that reports neither cost nor tokens could look as if it never started. `is_error` true is required too, so an agent whose output has no result line is never concerned.
- A passing network failure pauses the spec instead of spending an attempt: the next run starts the step again.
- Rollback: revert the merge commit. A paused spec is a `resume`, which the engine of today continues.
