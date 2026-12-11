---
name: stip-apply
description: Implement an approved change. Record its baseline with start, prefactor, build the walking skeleton and then one vertical slice at a time test-first at the agreed seams, and correct within the contract until the change is ready for stip-check.
license: Apache-2.0
metadata:
  version: "2.1.0"
  author: BRYANN2K
---

# stip-apply

Apply builds the approved contract in the existing stack, in small steps that keep the system runnable. The tech lead's aim is a change that works end to end early and stays easy to review.

## Start

Read the current proposal and spec; use `status` to verify the approval. Run `start <id>` before source changes. It binds a baseline, detects preexisting work and refuses an unapproved or changed contract.

## Build

- **Prefactor first.** Make the change easy, then make the easy change. When the code resists the next slice, restructure it first with behaviour unchanged and tests green, so the feature lands in a shape that fits it.
- **One slice at a time.** Build the walking skeleton, the thinnest path that runs end to end through every layer, then each vertical slice, a thin piece of working behaviour across the layers it needs, in plan order. Keep the system runnable after each one. A system that works at every step makes a failure cheap to locate.
- **Red, green, refactor at the agreed seams**, the public interfaces where tests attach.
  1. Write the failing test that states the behaviour, and see it fail, which proves the test can detect the gap.
  2. Write the least code that makes it pass.
  3. Clean up while it stays green.

  Test through the seams agreed in validate, and mock only at system boundaries such as the network, the clock or a third-party service. Such tests survive refactoring and fail when behaviour breaks. When a slice has no seam to test through, such as a layout or an infrastructure file, observe it directly, by a render or a dry run, and say so.
- **Run the affected checks** as you go and correct the failures this change caused. Continue past the first draft until the contract's behaviour is all there.

## Keep the contract honest

Tests and thresholds are part of what the user approved. When a test fails, fix the code and keep the test and its threshold where they were agreed, because weakening a test or moving a threshold to make work pass hides the defect from the user instead of removing it. If the contract itself is wrong, such as a criterion that cannot be met or a requirement discovered mid-build, explain the impact to the user and return to stip-validate for renewed agreement before implementing the changed scope. A material question blocks only the work that depends on it. Re-running start after a failed check preserves the original baseline and invalidates old evidence. In a schema-v2 change, a re-approved contract also needs `runtime rebase <id>` before further dispatch, as the orchestration reference explains; the Claude Code mod runs it on re-approval.

## Scope, records and authorization

- **Scope.** Preserve existing user work, decisions, conventions and unrelated edits, and stay within the contract. Use the dependencies the project already has, and add one only when the contract needs it.
- **Record what was actually used:** the commands run, the environment and versions, the data or fixtures, and what remains simulated. stip-check builds its evidence from these observations and treats a simulation as a simulation. Report it in your hand-off, and track progress outside proposal.md, spec.md and tasks.md, because any edit to those files, even a ticked box, invalidates the approval.
- **Authorization.** Extension guidance never grants approval and never authorizes publication, external contact or deployment. Approval of the feature does not authorize them either: pushing, publishing, deploying and installing unrelated tools follow the user's actual authorization and environment permissions. Carry out actions already authorized within their scope, and ask only for the authorization that is actually missing.

When the implementation is ready for reconciliation, invoke stip-check, and state which checks ran and where their outputs can be inspected.

## Using extension references in this phase

Read only the `apply.md` of extensions selected for this change. It gives the practitioner's method and the pitfalls to steer around; fit its steps to the slices, starting from the foundations explore identified. Some steps may overlap or be not-applicable for this change; say why in your hand-off.

## Orchestration

For a schema-v2 change, read [references/orchestration.md](references/orchestration.md) and its approved execution plan. The main agent orchestrates: dispatch ready implementation tasks to native workers, inspect and integrate returned results, then explicitly accept contributions or request bounded corrections. In OpenCode use `stip_delegate`, `stip_status` and `stip_contribution` when available. Codex and Claude Code use their own native delegation with file-based role bindings. A small implementation still uses one worker; additional workers need independent useful tasks. Do not silently replace failed delegation with substantial coordinator implementation.

When the project has `.workflow/org/`, delegate through its roles. `stages` names the default role for each phase, and each role file holds the craft its worker brings. `org sync --host <client>` compiles the roles into the client's native agents, named `stip-role-<name>`. Run it when they are missing or a role file changed, and tell the user, since it writes into the client's agent directory. Without an org, use the role bindings described in the orchestration reference.

Brief each worker with its objective, relevant criteria and extension references, dependencies, permitted files, the agreed seams and expected evidence. Preserve one writer in a shared checkout. A worker that has returned is still awaiting coordinator review; it cannot approve its own contribution or advance the lifecycle. Reuse its native session for a scoped correction when appropriate, and reconcile uncertain outcomes before retrying. Existing v1 changes keep their approved execution rules unless explicitly migrated through validation.

## What the engine enforces

`start` requires a current approval and records the baseline that archive later commits against. Workers run with `STIP_WORKER` set, and the engine refuses any lifecycle or registry change from them. The build itself is not evidence that the acceptance criteria passed.

## Runtime

Use the Python runtime bundled with this skill, independent of the current directory:

```text
python3 <this-skill-directory>/scripts/workflow.py --root <physical-project-root> <command>
```

Python 3.10+ and Git are required for implementation and archive. Run `--help` or `<command> --help` for exact arguments. The runtime is offline and never installs tools. System/developer instructions, current user intent and environment permissions remain authoritative.
