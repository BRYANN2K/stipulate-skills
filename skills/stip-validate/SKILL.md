---
name: stip-validate
description: Turn an explored change into a reviewable contract with observable AC-n criteria, an explicit out-of-scope list, a walking skeleton and vertical slices with agreed test seams, and rollback paths for one-way doors, then record the user's explicit approval of its current version.
license: Apache-2.0
metadata:
  version: "2.1.0"
  author: BRYANN2K
---

# stip-validate

Validate turns the exploration into a contract the user can read, challenge and approve: what will be true when the change is done, how each point will be observed, and in what order the work proves it. A good contract lets a beginner see what they agree to and an experienced engineer spot the gap quickly.

## Write the contract

Read the change proposal, relevant current specs and selected extension contributions. Write the desired contract in spec.md: scope, observable behaviour, acceptance criteria and material unresolved decisions. For an existing target, this is its complete next specification, not a delta that drops old requirements.

- **Acceptance criteria.** Use `- AC-1: ...` lines with unique, stable identifiers. Each states an observable outcome and how it can be tested: "An export filtered to March contains only March rows, shown by a test on the export endpoint", rather than "Filtering works". Write criteria the change can meet before archive. The production success signal stays in proposal.md, to watch after release: a criterion that needs real traffic stays `unverified`, and the change cannot pass check.
- **Out of scope.** List what this change deliberately leaves out, so the boundary is reviewable and later requests have a home.
- **Open decisions.** Keep the material ones visible as questions; a plan or checklist does not settle a decision.
- **Lane and gates.** For a change opened under `.workflow/org/`, write one line `Lane: <lane> — <reason>` in spec.md. Add a `## Gates` section with one line per validate gate of the org: `- <gate>: applies — <the answer>` or `- <gate>: not-applicable — <why>`. A gate that applies carries its answer, not a promise to answer later. Without an org, skip both.

Then explain the contract to the user in plain language: what changes for whom, what stays the same, and what is risky. Under an org, show the lane and each gate decision too, because the person's approval is their answer to those gates.

## Shape the plan

Create tasks.md only when decomposition helps, and keep detailed discovery in proposal.md. It is part of the approved contract: a plan, not a progress tracker.

- **Walking skeleton first.** A walking skeleton is one thin path that runs end to end through every layer, such as a request that reaches the database and comes back to the screen, with almost no behaviour. It proves how the pieces connect before effort goes into any one of them.
- **Vertical slices.** Each following slice crosses the layers it needs and delivers working behaviour a person or a test can observe. It names the `AC-n` it covers and the slices it depends on. Horizontal layers, all the models and then all the endpoints, push integration risk to the end.
- **Test seams.** A seam is a public interface where tests attach: an HTTP endpoint, a module's exported function, a CLI command. Agree them now, so apply writes tests against behaviour that survives refactoring.
- **Interface contract first.** When work splits across front end and back end, or across agents, one task owns the shared interface file (types, schema, API description) and the others only read it. A needed change goes back to the coordinator, and to the user when it alters approved behaviour, because a silent edit breaks every reader at once.
- **Risky changes.** For a risky schema or API change, use **expand–contract**: add the new shape beside the old, move readers and writers over, then remove the old shape in a later step, so each step is safe to deploy and to reverse. Give every one-way door, a decision costly to reverse, a **rollback path**: how to return to a working state if it fails, or, where none exists, the safeguard taken first, such as a backup, a dry run or a staged rollout.

## Using extension references in this phase

Read each selected extension's `check.md` for candidate criteria. They are candidates, not a checklist: adopt the useful ones and rewrite them as observable `AC-n` lines in the one shared spec.md. The engine only recognizes `AC-<number>` and never remaps domain identifiers, so a form like `AC-SEC-1` stays out. Extensions create no parallel specification or approval. Hard requirements come from the approved contract, the engine, or an external obligation the project declared in its spec, such as a law, a chosen WCAG level or a security standard.

## Orchestration

For native orchestration, read [references/orchestration.md](references/orchestration.md). Prepare a compact `execution-plan.json` with stable task IDs, roles, phases, criteria, dependencies, file ownership and objectives. Use OpenCode's `stip_plan` tool when available, or `plan <id> --file <plan-json>`. This explicitly opts the change into state schema v2 and binds the semantic task graph to approval. A previously approved or started v1 change requires `--migrate` and renewed approval; do not silently convert it. Include a separate verification task/session and relevant documentation work without creating a task for every installed extension.

Under an org, each task's role is one of its roles, and that role's `phases` include the task's phase; `stages` names the default role for each phase. The slices map onto apply tasks: one task per slice, the walking skeleton included, and the engine requires each task to name at least one `AC-n`. Use `depends_on` for their order and `write_paths` for ownership; same-phase tasks whose write paths overlap must depend on each other. The shared interface file sits in one task's `write_paths` and in the others' `read_paths`.

## Approval

Run `validate <id>` and present the files to the user. Validation checks structure and invalidates a stale approval; it does not approve meaning. Continue editing through natural-language feedback. An explicit request to apply the presented, unchanged contract can supply approval; silence cannot.

Only after that agreement run `approve <id> --by user --ack-user-approval`. This flag is an audit attestation, not user authentication. Never invoke it to bypass the user's review. If the user withdraws an approval without changing the files, run `runtime revoke-approval <id> --reason <why>`, adding `--force-phase` once apply has started. With the Claude Code mod, approval comes only from the person through its band or `/stip-approve`, as the orchestration reference describes.

Stop after a reviewable draft unless approval/apply was actually requested. The next operation is stip-apply.

## What the engine enforces

User approval cannot be disabled and is bound to the contract digest. Proposal, spec, optional tasks, target and selected extension guidance are bound to approval. Text changes to these documents invalidate approval, including wording corrections. For a change opened under `.workflow/org/`, every org file is bound too, and `validate` and `approve` refuse a missing, repeated or unknown lane or gate decision. V2 additionally binds semantic execution-plan changes; model settings and mutable worker progress remain outside the approved files. The engine rejects a spec without `AC-n` criteria, with duplicate identifiers, or with TODO, TBD or FIXME markers. Apply refuses to start without a current approval.

## Runtime

Use the Python runtime bundled with this skill, independent of the current directory:

```text
python3 <this-skill-directory>/scripts/workflow.py --root <physical-project-root> <command>
```

Python 3.10+ and Git are required for implementation and archive. Run `--help` or `<command> --help` for exact arguments. The runtime is offline and never installs tools. System/developer instructions, current user intent and environment permissions remain authoritative.
