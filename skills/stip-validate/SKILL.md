---
name: stip-validate
description: Turn an explored change into a reviewable contract with observable AC-n criteria, an explicit out-of-scope list, a walking skeleton and vertical slices with agreed test seams, and rollback paths for one-way doors, then record the user's explicit approval of its current version.
license: Apache-2.0
metadata:
  version: "2.2.0"
  author: BRYANN2K
---

# stip-validate

Turn exploration into a clear, reviewable contract: what will be true when done, how each point is observed, and the slice order that proves it.

## 1. Write `spec.md`

Read `proposal.md`, affected specs, and selected extensions' `check.md` (for candidate criteria). Write the desired contract in `spec.md` (for an existing `--target`, write the complete next spec, never a delta that drops existing requirements):
- **Acceptance criteria (`- AC-1: ...`):** unique, stable `AC-<number>` IDs (never domain prefixes like `AC-SEC-1`). Keep small changes crisp (4–7 observable criteria, avoiding boilerplate). Each states an observable outcome and how to verify it *before archive* (include an explicit `AC-n` for any user-requested docs such as usage guide or migration/rollback notes). Keep post-release production success signals in `proposal.md` (criteria requiring real prod traffic stay `unverified` and block check).
- **Out of scope:** explicit list of what this change leaves out.
- **Open decisions:** keep material unresolved choices visible as questions.
- **Extension candidates:** adopt useful items from `check.md` as normal `AC-n` lines; extensions create no parallel spec or implicit obligations (hard requirements come only from the contract, engine, or declared external obligations like WCAG/law).
- **If `.workflow/org/` exists:** add `Lane: <lane> — <reason>` and a `## Gates` section listing every validate gate (`- <gate>: applies — <answer>` or `not-applicable — <why>`; actual answers, never promises).

Explain the contract to the user in plain language: what changes for whom, what stays unchanged, what is risky, and (under an org) lane + gate decisions.

## 2. Shape `tasks.md` (when decomposition helps)

`tasks.md` is part of the approved contract (a plan, not a progress tracker; keep discovery in `proposal.md`):
- **Walking skeleton first:** one thin end-to-end path through every layer proving wiring early.
- **Vertical slices:** each slice delivers observable behaviour, names its `AC-n` and dependencies (avoid horizontal layer-by-layer plans).
- **Test seams:** agree the public interfaces tests attach to (HTTP endpoint, exported function, CLI command) so tests survive refactoring.
- **Shared interfaces:** when work splits across surfaces or agents, one task owns the interface file (types/schema/API) and others only read it.
- **Risky / one-way doors:** use **expand–contract** for schema/API changes and state an explicit **rollback path** (or safeguard: backup, dry run, staged rollout).

## 3. Orchestration (schema v2)

If using native orchestration, read [references/orchestration.md](references/orchestration.md) and submit `execution-plan.json` via `stip_plan` (OpenCode) or `plan <id> --file <plan-json>` (use `--migrate` + re-approval for an already-approved v1 change). Include a separate verification task and relevant docs work. Under an org, each task role must allow its phase, every apply task maps a slice with ≥1 `AC-n`, overlapping `write_paths` in the same phase require `depends_on`, and shared interfaces belong in one task's `write_paths` and others' `read_paths`.

## 4. Validate & approve

1. Run `validate <id>` and present the files. Validation checks structure and clears stale approvals; iterate on user feedback.
2. **Explicit approval required** (silence never approves). Only after explicit user agreement run:
   ```text
   approve <id> --by user --ack-user-approval
   ```
   (Never use `--ack-user-approval` to bypass user review. With the Claude Code mod, approval comes only from the person via its band or `/stip-approve`. To withdraw approval without file edits: `runtime revoke-approval <id> --reason <why>`, adding `--force-phase` once apply started.)
3. Stop after presenting the validated contract until the user explicitly approves. Once approved, run `approve <id> --by user --ack-user-approval` and **execute `start` → `stip-apply` → `stip-check` → `stip-docs` → `stip-archive` in one continuous pass** without pausing between phases (stop only on a real blocker, failed gate needing user input, or contract change).

## Runtime & Engine Locks

```text
python3 <this-skill-directory>/scripts/workflow.py --root <physical-project-root> <command>
```

Offline runtime (Python 3.10+, Git; `--help` for arguments). Approval is mandatory and digest-bound to `proposal.md`, `spec.md`, optional `tasks.md`, target, selected extensions, org files (if any), and v2 plan: any edit invalidates approval. Engine rejects missing/duplicate `AC-n`, `TODO`/`TBD`/`FIXME`, or missing org lane/gates.
