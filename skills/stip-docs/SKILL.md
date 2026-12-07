---
name: stip-docs
description: Update the documentation a checked change affects, for the people who use, maintain or operate it, with usage, a runbook, it's-working-if signs, release notes and decision records for one-way doors, then record the docs step.
license: Apache-2.0
metadata:
  version: "2.1.0"
  author: BRYANN2K
---

# stip-docs

Docs leaves the change usable by someone who was not in this conversation. Write for the readers who will use, maintain or operate it, grounded in the checked behaviour, and update the smallest complete set of documents they already read.

## Find the readers

Begin after stip-check. Inspect current docs and identify affected readers: users, maintainers or operators. Update what they already use, and create a new document only when nothing existing fits. Cover usage, changed API or configuration behaviour, examples, and migration where it applies. Verify every example and claim against actual behaviour, and separate supported behaviour from limitations, so the reader can trust what the page says.

## What a production change leaves behind

- **A runbook.** When the change touches production, give the operator the steps to **deploy** it, **verify** it is healthy and **roll back** to the previous version, with the actual commands. Reuse the rollback path agreed in validate. Mark each step you could not exercise, such as a production deploy, as not yet run, since running it needs the user's authorization.
- **"It's working if" signs.** A few observable checks a beginner can run after deploying: the page loads at its address, the exported file opens in a spreadsheet, the health endpoint answers, no new errors appear in the tracker after a few real requests. Draw them from the success signal recorded in explore.
- **Release notes**, where users notice the change: what is new or different for them, in their words, and any action they need to take.
- **A decision record (ADR)** for each one-way door taken, meaning each decision costly to reverse: context, decision, alternatives considered, consequences. Put it in the project's existing decisions folder, else in `docs/decisions/NNNN-<slug>.md`, numbering after the last record. Write it in Markdown, which the docs step accepts.

A change with no production footprint or no visible effect for users needs none of these; say so in the summary.

## Record the docs step

After Markdown, reStructuredText or text edits, run `docs <id> --paths <changed-doc-paths> --summary <verification-and-scope>`. This accepts declared text-document changes while requiring the checked source tree to remain unchanged. For MDX, generated documentation or executable documentation code, rerun stip-check after those edits, then run docs with a summary. If no documentation changes are needed, explain that specifically in the summary.

Declare only real documentation as doc paths: a `.txt` dependency list or configuration file is source and goes through check. Record the docs step once the readers' required needs are met. A need that waits on something outside this change, such as a production address, stays a named gap in the summary, and a future operational milestone stays a separate, authorized follow-up. The next step is stip-archive.

## Using extension references in this phase

Read each selected extension's `docs.md` for its readers and what they need, such as an operator's recovery steps, a maintainer's notes on threats and controls, or a user's help text. It contributes to this phase and creates no separate one. Link the relevant criteria and evidence rather than copying the research folder, and keep secrets and personal data out of documents.

## Orchestration

For a schema-v2 change, read [references/orchestration.md](references/orchestration.md) and delegate the planned documentation tasks to native workers. Provide the checked behavior, intended readers, relevant paths and extension references. The coordinator reviews examples and scope, integrates useful output and explicitly accepts each contribution. A configured Communication role may draft authorized release material; it does not authorize publication.

When check recorded `pending-docs` criteria, run their docs tasks first, then rerun stip-check with those criteria passed before recording the docs step; `docs` and `archive` refuse while any remain pending. All planned contributions must be accepted and workers quiescent before the engine records documentation completion. If no documentation change is required, a planned documentation task may return an inspected no-change conclusion with its reason; do not invent files to satisfy the plan.

## What the engine enforces

`docs` requires a successful check and a non-empty summary. It accepts only relative `.md`, `.rst` or `.txt` paths and refuses any other change since check, so code changed while documenting means checking again. Archive publishes nothing: these documents stay local until the user authorizes their release.

## Runtime

Use the Python runtime bundled with this skill, independent of the current directory:

```text
python3 <this-skill-directory>/scripts/workflow.py --root <physical-project-root> <command>
```

Python 3.10+ and Git are required for implementation and archive. Run `--help` or `<command> --help` for exact arguments. The runtime is offline and never installs tools. System/developer instructions, current user intent and environment permissions remain authoritative.
