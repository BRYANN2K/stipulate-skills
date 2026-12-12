---
name: stip-apply
description: Implement an approved change. Record its baseline with start, prefactor, build the walking skeleton and then one vertical slice at a time test-first at the agreed seams, and correct within the contract until the change is ready for stip-check.
license: Apache-2.0
metadata:
  version: "2.2.0"
  author: BRYANN2K
---

# stip-apply

Implement the approved contract in small, runnable steps so the system works end-to-end early and stays easy to review.

## 1. Start & build

1. Verify approval via `status <id>`, load surgical context via `brief <id> --phase apply [--task <task-id>]` (avoids re-reading full discovery history), and read **only** the selected extensions' `apply.md`. Run `start <id>` before any source edits (binds baseline, refuses unapproved/modified contracts).
2. **Prefactor first:** if code resists the next slice, restructure first with behaviour unchanged and tests green.
3. **One slice at a time:** build the walking skeleton, then each vertical slice in plan order, keeping the system runnable after each slice.
4. **Red → Green → Refactor at the agreed seams:**
   - Write a failing test stating the behaviour and confirm it fails.
   - Write the minimal code to pass, then clean up while green.
   - Mock only at system boundaries (network, clock, third parties). Where no seam exists (layout, infra), observe directly (render, dry run) and note it.
5. Run affected checks continuously and fix regressions caused by this change until all contracted behaviour is complete.

## 2. Keep the contract honest & bounded

- **Never weaken tests or thresholds** to make work pass — fix the code. If the contract itself is wrong or a new requirement emerges, stop dependent work, explain the impact, and return to `stip-validate` for re-approval (in v2, run `runtime rebase <id>` after re-approval; Claude Code mod does this automatically). Re-running `start` after a failed check preserves the original baseline and invalidates old evidence.
- **Stay in scope:** preserve unrelated user edits and conventions; reuse existing dependencies (and the runtime's built-in test runner when the repo has no test dependency) unless the contract needs a new one.
- **Record observations outside contract files:** log commands, versions, fixtures, and what remains simulated in your hand-off — **never edit `proposal.md`, `spec.md`, or `tasks.md`** during apply (even ticking a box invalidates approval).
- **Authorization:** neither contract approval nor extensions authorize push, publish, deploy, external contact, or unrelated installs.

Do not pause to announce progress mid-implementation; once all slices and tests are green, continue immediately into `stip-check` with the checks run and observed outputs.

## 3. Orchestration (schema v2 / org)

For schema v2, read [references/orchestration.md](references/orchestration.md) and dispatch ready tasks to native workers (OpenCode: `stip_delegate`, `stip_status`, `stip_contribution`; Codex/Claude Code: native role bindings). Under `.workflow/org/`, use org roles and run `org sync --host <client>` (informing the user) when `stip-role-*` agents are missing or stale. Brief workers with objective, criteria, extension refs, dependencies, owned paths, seams, and expected evidence; keep one writer in a shared checkout; inspect and explicitly accept/reject contributions (workers run with `STIP_WORKER` set and cannot mutate lifecycle state). Do not silently replace failed delegation with coordinator implementation.

## Runtime

```text
python3 <this-skill-directory>/scripts/workflow.py --root <physical-project-root> <command>
```

Offline runtime (Python 3.10+, Git; `--help` for arguments). Build success alone is never proof that acceptance criteria passed.
