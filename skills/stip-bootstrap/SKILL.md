---
name: stip-bootstrap
description: Set up Stip once in a new or existing repository. Scan the project for facts, talk with the user to learn what they want, map the project and its path to production, and propose the first change (foundations or docs alignment). Use before the first change, not before each feature.
license: Apache-2.0
metadata:
  version: "2.2.0"
  author: BRYANN2K
---

# stip-bootstrap

One-time project onboarding: **scan** for facts, **align** with the owner, **record** the map, and propose the first change. Feature work starts at `stip-explore`; rerunning bootstrap preserves existing changes and notes.

## 1. Scan & initialize

1. Run the read-only offline scanner before forming opinions:
   ```text
   python3 <this-skill-directory>/scripts/scan_project.py --root <physical-project-root> --format markdown
   ```
   (Use `--format json` for detail.) Confirm heuristic findings in code: languages/commands, frameworks, CI/deploy/tests, env files (names only), docs & **doc drift**, conventions, existing `.workflow/`.
2. Run `python3 <this-skill-directory>/scripts/setup_stip.py --root <physical-project-root>`: prepares `.workflow/`, appends one bounded block to `AGENTS.md`, adds `@AGENTS.md` to `CLAUDE.md` preserving existing rules, and copies the 32 bundled domain packages as available extensions (never initializes Git, chooses a stack, or selects extensions).

## 2. Align with the owner

Restate in a few lines what the scan showed (purpose, stack, run/deploy path, docs state, surfaced risks like tracked `.env`, missing CI, or doc/code conflicts). Then ask numbered questions, each with a recommended answer drawn from evidence (use the host's question tool if available):
1. **Purpose & audience** (from README/code)
2. **Stage** (prototype, MVP, or production with users — from deploy/monitoring)
3. **Next 1–3 outcomes** (become the first changes)
4. **Real constraints** (deadlines, budget, data residency, legal/WCAG, maintainer skills)
5. **What must stay** (conventions and docs the owner values)

Calibrate depth to the person (plain reasons + safe defaults for beginners; decisions + trade-offs for experienced engineers; store nothing about the person). For an empty repo, this conversation *is* the map; leave stack choices to `foundations`.

## 3. Record `.workflow/project.md`

Include four concise sections, linking existing docs rather than duplicating them, separating owner statements from verified observations, and resolving `AGENTS.md` conflicts explicitly:
- **Intent** + verified commands (actually run or wired in manifests).
- **Project map** — inspect source as well as docs (missing docs ≠ missing practice); classify each area: `established`, `inferred`, `incomplete`, `missing`, `not-applicable`.
- **Production map** (same scale, citing files/configs): environments, hosting/deploy, data stores & tested backups, secrets handling, monitoring/error tracking, rollback method. Missing items inform `stip-explore`.
- **Glossary** — domain terms, one line each (plus code name if different).

**Default organization:** On a new project, run `org init` (writes `.workflow/org/` with `bug`/`fast`/`full` lanes and 4 roles; explain in 2 sentences). On an existing project, offer it rather than running it. Skip if `.workflow/config.json` already defines `orchestration`.

## 4. Propose the first change (user decides)

- **New project → `foundations`:** product frame & constraints; proven stack with ADRs for one-way doors (hosting, primary DB, IdP, language); minimal architecture sketch (one deployable of deep modules); minimal design system if user-facing; deployed walking skeleton. (`software-architecture`, `design-system` usually fit.)
- **Existing project with doc drift, missing core docs, or conflicting rules → `docs-alignment`:** follow the 5-step non-destructive migration playbook in `docs/engineering-docs-standard.md` (audit/triage without deleting history, install `docs/INDEX.md` router + YAML frontmatter, backfill living `system-design.md` C4/Mermaid & runbook, retroactive ADRs for active one-way doors only, close at 0 drift in `scan_project.py`). (`content-design` and `software-architecture` usually fit.)

Both go through `stip-explore` and user approval; bootstrap never rewrites project docs outside `AGENTS.md` and `.workflow/`. Leave extension references unread during bootstrap (`stip-explore` reads only selected ones).

## Orchestration & Runtime

For native orchestration, read [references/orchestration.md](references/orchestration.md) and prepare only the current host (`org sync --host <client>` with an org, else `configure_agents.py`); never start workers during bootstrap or migrate approved changes.

```text
python3 <this-skill-directory>/scripts/workflow.py --root <physical-project-root> <command>
```

Offline runtime (Python 3.10+, Git for apply/archive; `--help` for arguments; `workflow.py bootstrap` is the low-level core-only command). User approval cannot be disabled. For OpenCode `/stip-*` wrappers when requested, run `scripts/install_opencode_commands.py --destination <project-root>/.opencode/commands` (or `~/.config/opencode/commands`).
