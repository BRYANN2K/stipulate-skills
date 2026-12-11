# Plan

One agent, in order. Test seams: the bench CLI (`plan`, `run`, `report`), `validate_extensions.py`, and the SKILL.md and extension texts read by the bench.

## 1. Walking skeleton: the `--task` filter

Add `--task` to `plan` and `run`, with a test, then plan one selection case on `worktree-claude` to see the path work end to end. Covers AC-8.

## 2. Explore: build versus buy and a shorter first round

Edit `skills/stip-explore/SKILL.md`. Covers AC-1 and AC-2 (text). Depends on 1.

## 3. Extension scope

Edit `extensions/ai-engineering/explore.md`, and its description and case reasons if they need it. Edit `extensions/security-bughunting/extension.json`. Then rebuild the bootstrap catalog. Covers AC-3 and AC-4 (text).

## 4. Harder insufficient cases

Rewrite the 32 `insufficient` cases in `extensions/*/evaluation.json`. Covers AC-5.

## 5. Measure

Run the bench under one run id:
- explore-interview and the whole selection suite on `worktree-claude`;
- the two targeted selection cases with three runs each;
- the check suite on `before-claude`, `after-claude` and `worktree-claude`.

Judges are Claude Opus and Devin SWE-2.1. Covers AC-1 to AC-4 (bench) and AC-7. Depends on 2, 3 and 4.

## 6. Report, README and package checks

Write the evaluation report, update the README, and run the build, validators and full suite. Covers AC-9, AC-10 and AC-11. Depends on 5.

## Rollback

Every step is a text or bench-option change, reverted by reverting its commit. No one-way door.
