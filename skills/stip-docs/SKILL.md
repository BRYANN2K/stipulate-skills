---
name: stip-docs
description: Update the documentation a checked change affects, for the people who use, maintain or operate it, with usage, a runbook, it's-working-if signs, release notes and decision records for one-way doors, then record the docs step.
license: Apache-2.0
metadata:
  version: "2.2.0"
  author: BRYANN2K
---

# stip-docs

Leave the checked change usable by people who were not in this conversation. Update the smallest complete set of existing docs affected readers already use; create a new file only if none fits (prefer `README.md` for a project's first usage guide).

## 1. Readers & artifacts

Read selected extensions' `docs.md` for domain-specific reader needs (users, maintainers, operators). Verify every example and claim against observed behaviour, distinguish supported behaviour from limits, and keep secrets/PII out of docs.

For changes with production or user-visible impact, cover what applies (skip what does not and say so in the summary; follow `docs/engineering-docs-standard.md` for YAML frontmatter, `docs/INDEX.md` routing, token budgets, and C4/Mermaid diagrams):
- **Usage / API / config / migration / System Design:** updated in existing docs (update living C4/Mermaid diagram if a container or trust boundary changed).
- **Runbook (production changes):** exact deploy, health-check, and rollback commands (reusing `validate`'s rollback path); mark unexecuted steps as not yet run.
- **"It's working if" signs:** concrete post-deploy checks derived from `explore`'s production success signal.
- **Release notes (user-visible):** what changed in the user's words and any required action.
- **ADR (one-way doors):** context, decision, alternatives, consequences in the existing decisions folder else `docs/decisions/ADR-NNNN-<slug>.md`.

## 2. Record the docs step

1. After `.md`, `.rst`, or `.txt` doc edits (never list `.txt` dependencies/configs as docs), run `scan_project.py --root <project> --check-docs` when `docs/INDEX.md` is used, then run:
   ```text
   docs <id> --paths <changed-doc-paths> --summary "<verification-and-scope>"
   ```
   (For MDX, generated docs, or executable doc code, rerun `stip-check` first, then run `docs` with a summary. If no doc edit is needed, explain why in `--summary` and name any external gaps.)
2. Once `docs` succeeds, continue immediately into `stip-archive` so the change closes cleanly with one scoped local commit.

## Orchestration & Runtime

For schema v2, read [references/orchestration.md](references/orchestration.md): delegate planned docs tasks with checked behaviour, readers, paths, and extension refs; resolve `pending-docs` criteria via docs tasks then rerun `stip-check` before `docs`. All contributions must be accepted and workers quiescent. Drafted release notes never authorize publication.

```text
python3 <this-skill-directory>/scripts/workflow.py --root <physical-project-root> <command>
```

Offline runtime (Python 3.10+, Git; `--help` for arguments). `docs` requires `checked` status, non-empty summary, and unchanged source tree since check.
