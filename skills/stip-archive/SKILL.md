---
name: stip-archive
description: Close a documented change by promoting its accepted specification, archiving it and creating one scoped local Git commit whose message explains why, then offer a short retro and name what still stands between the commit and working production.
license: Apache-2.0
metadata:
  version: "2.1.0"
  author: BRYANN2K
---

# stip-archive

Archive closes the change: the accepted spec becomes the project's current contract, the change folder moves to the archive, and one local commit records exactly the verified work. The user invoking this skill requests that local commit. Closing a change never publishes, pushes or deploys.

## Before archiving

Archive only after current approval, successful acceptance checks and documentation completion. Read `status` and inspect the intended Git changes.

## Commit

Run `archive <id> --message <meaningful-message> --paths <exact-source-and-doc-paths-changed-since-start>`. The command promotes spec.md to `.workflow/specs/<target>.md`, moves the complete change to archive and commits those workflow records plus exactly the supplied paths. A new feature normally uses its change id as target; an evolution uses the target selected during explore.

Write a message that explains **why**: the problem solved and the decision taken, since the diff already shows what changed. Follow the repository's usual subject style, and name the change id in the body.

The command refuses stale evidence, changed HEAD, concurrent target-spec edits, staged work, or selected files that already had modifications at apply start. Keep other work intact: reconcile the Git situation with the user when it cannot be safely separated, rather than resetting, overwriting or absorbing it. If HEAD moved, the engine does not automatically rebase evidence, and re-running `start` keeps the original baseline; explain the situation and let the user choose how to reconcile it.

Commit hooks run normally. A failed commit restores the workflow transaction and unstages its paths when HEAD did not change. Hook-caused source changes or an already-created unexpected commit require inspection; claim rollback or success only as far as the output shows.

Read back the archive, accepted spec and Git commit. Report the commit hash and any remaining work, including glossary updates to project.md, which the archive commit does not include. Git history is the archive's locator, so leave the commit as made rather than amending it to insert its own hash.

## Retro

Then offer, briefly, a **retro**: what went wrong or slowed this change that a **guardrail** could catch next time, meaning a test, a CI check, a pre-commit hook or a written standard. Give one or two items, each with the guardrail you recommend. Propose them as a future change through stip-explore, because this change is closed and its commit covers only the verified work.

## The road to production

Say what remains between this commit and working production, if anything: push and review, deploy, a migration to run, a secret to set, the "it's working if" signs to observe. Point to the runbook when there is one. Each of these steps needs the user's own authorization.

## Using extension references in this phase

Extensions add no step to archive. Their guidance was bound to the approval digest, so a selected reference changed since approval blocks archive until the contract is approved again. Release material an extension helped draft stays unpublished until the user authorizes its release.

## Orchestration

For a schema-v2 change, read [references/orchestration.md](references/orchestration.md). Reconcile actual native sessions, stop further dispatch and ensure every planned contribution is accepted with no active or unknown workers. The main coordinator performs archive; workers do not change lifecycle records or commit. The engine generates a bounded execution summary during archive; review its task/session/model provenance against observed results. The private `.workflow/.runtime/` registry remains untracked and outside the archive commit.

## What the engine enforces

Archive requires a documented change with a current approval. It commits exactly the paths changed since apply started, and refuses when the tree changed after docs, HEAD moved, the index holds staged work, or a selected file was already dirty before apply. The engine refuses it from a worker with `STIP_WORKER` set.

## Runtime

Use the Python runtime bundled with this skill, independent of the current directory:

```text
python3 <this-skill-directory>/scripts/workflow.py --root <physical-project-root> <command>
```

Python 3.10+ and Git are required for implementation and archive. Run `--help` or `<command> --help` for exact arguments. The runtime is offline and never installs tools. System/developer instructions, current user intent and environment permissions remain authoritative.
