# parallel-test-meet: prove parallel builds by a meeting, not by timing

## Why
`test_disjoint_specs_run_in_parallel_and_overlapping_ones_wait` (tests/test_stip3_engine.py) proves that two disjoint specs build at the same time by comparing timestamps: each fake builder sleeps 1.5 s, and the test asserts that beta started before alpha ended. On a loaded machine, the engine can start beta's process more than 1.5 s after alpha's, and the test fails although the builds ran in parallel. It failed that way by 0.13 s during the cockpit-home-groups build and left that spec NOT PROVEN, so a human had to re-check and accept it by hand. A test that fails under load blocks proofs for nothing, and teaches everyone to ignore red.

## Scope
- The fake agent (tests/fixtures/stip3_fake_agent.py) gets a meeting: with `"meet": ["alpha", "beta"]` in the plan, a builder of a listed spec marks that it has arrived, then waits until every listed spec has arrived or `meet_timeout` seconds pass (default 30). Its line in calls.jsonl carries `"met": true` when all arrived, `false` when it gave up. A spec not in the list, or a reviewer, does not wait and carries no `met` field.
- The parallel test uses the meeting instead of `delay` and the timestamp comparisons: it asserts that alpha's and beta's builders both met. Its other checks (the dry run lines, gamma waiting, the status line) stay as they are.
- The fake agent's docstring explains `meet` and `meet_timeout`.

## Out of scope
- The engine (scripts/stip.py) and its scheduler: nothing changes there.
- Other tests that use `delay`, and other timing-based tests.
- The CI workflow.

## Acceptance criteria (EARS)
- AC-1: When two builders of specs listed in `meet` run at the same time, each shall wait for the other and record `"met": true` in calls.jsonl.
- AC-2: If a builder of a listed spec runs alone, then it shall give up after `meet_timeout` seconds and record `"met": false`.
- AC-3: When a builder's spec is not listed in `meet`, it shall not wait and its line shall have no `met` field.
- AC-4: When `test_disjoint_specs_run_in_parallel_and_overlapping_ones_wait` runs while every CPU of the machine is busy, it shall pass, and it shall not compare builders' start and end times.

## How it is tested
- AC-1: two listed builders meet
  1. Write a plan with `"meet": ["alpha", "beta"]` and `"meet_timeout": 20`.
  2. Start the fake agent as alpha's builder and as beta's builder at the same time, each in its own throwaway repository.
  → Both exit 0, and calls.jsonl has one builder line for each with `"met": true`.
- AC-2: a lone builder gives up
  1. Write a plan with `"meet": ["alpha", "beta"]` and `"meet_timeout": 2`.
  2. Run only alpha's builder.
  → It exits 0 after 2 s or more, and its line has `"met": false`.
- AC-3: an unlisted builder does not wait
  1. Write a plan with `"meet": ["alpha", "beta"]` and `"meet_timeout": 20`.
  2. Run gamma's builder alone.
  → It finishes in well under 20 s, and its line has no `met` field.
- AC-4: the parallel test passes under load
  1. Read the test's source: it has no `assertLess` on `start` or `end`, and it checks `met`.
  2. Start one busy loop per CPU, run that single test with unittest, then stop the loops.
  → The test passes.

## Builders' latitude
- Decide alone: where the arrival marks live (next to the plan file), their names, the polling interval, the helper's name and shape.
- Park: any change to scripts/stip.py or to another test's expectations.

## Risks and rollback
- A meeting that never happens makes the test slow (up to `meet_timeout`) before it fails, never pass wrongly: the timeout keeps a sequential engine visible as a red test.
- Rollback: revert the merge commit; the test goes back to timestamps.
