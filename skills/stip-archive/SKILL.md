---
name: stip-archive
description: Close a documented change by promoting its accepted specification, archiving it and creating one scoped local Git commit whose message explains why, then offer a short retro and name what still stands between the commit and working production.
license: Apache-2.0
metadata:
  version: "2.2.0"
  author: BRYANN2K
---

# stip-archive

Close a documented change: promote `spec.md` to `.workflow/specs/<target>.md`, archive the change folder, and create one scoped local Git commit. Invoking this skill requests that local commit — never push, publish, or deploy.

## 1. Verify & commit

1. Confirm `documented` status via `status <id>` and inspect Git state.
2. Run:
   ```text
   archive <id> --message "<why-focused message>" --paths <exact-source-and-doc-paths-changed-since-start>
   ```
   Write a commit message explaining **why** (problem solved + decision taken), matching repo style, with the change ID in the body.
3. Preserve unrelated work: `archive` refuses stale evidence, moved `HEAD`, concurrent target-spec edits, staged work, or paths already dirty at `start`. Reconcile Git conflicts with the user rather than resetting, overwriting, or absorbing unrelated edits. Commit hooks run normally; inspect any hook side effects before claiming success or rollback.
4. Read back the archive, promoted spec, and Git commit (do not amend it to insert its own hash). Report the commit hash and any remaining untracked items (such as `project.md` glossary updates).

## 2. Retro & road to production

- **Retro (1–2 bullets):** run `org retro` when `.workflow/archive/` has history; combine recurring failed gates/scorers with what slowed this change into concrete **guardrails** (test, CI check, hook, standard) to propose as a future `stip-explore` change. Any archived change can also become a replayable benchmark task via `export-bench <id> --format stip|ofs`.
- **Road to production:** name remaining steps needing user authorization (push/review, deploy, migration, secret, post-deploy checks; link runbook if present).

## Extensions, Orchestration & Runtime

- Extensions add no archive step (edited selected references invalidate approval; drafted release material stays unpublished).
- For schema v2, read [references/orchestration.md](references/orchestration.md): coordinator archives only after all planned contributions are accepted and workers quiescent; review generated execution provenance; `.workflow/.runtime/` stays untracked. Workers (`STIP_WORKER`) cannot archive.

```text
python3 <this-skill-directory>/scripts/workflow.py --root <physical-project-root> <command>
```

Offline runtime (Python 3.10+, Git; `--help` for arguments).
