---
name: stip-bootstrap
description: Set up Stip once in a new or existing repository. Install the workflow, map the project and its path to production, and record its real commands, conventions and domain glossary. Use before the first change, not before each feature.
license: Apache-2.0
metadata:
  version: "2.1.0"
  author: BRYANN2K
---

# stip-bootstrap

Bootstrap is a tech lead's first week on a project: learn what exists, how it reaches production and which words the team uses, so every later change starts from facts. It runs once. Feature work starts at stip-explore, and rerunning bootstrap preserves current changes and project notes.

## Set up the workflow

1. Read the repository instructions and enough of the code, docs and history to name the project's intent, structure and delivery context. For a new repository, clarify the minimum intent with the user before proposing foundations. For an existing one, keep its conventions and separate observed behaviour from intended behaviour, because code shows what happens, not what was meant.
2. Run `python3 <this-skill-directory>/scripts/setup_stip.py --root <physical-project-root>`. This prepares the workflow, appends one bounded block to AGENTS.md, adds an `@AGENTS.md` import to CLAUDE.md while preserving existing instructions, and copies all bundled domain packages into the project as available extensions. It does not initialize Git, choose a stack, certify maturity, or select extensions for any change.
3. Review the existing AGENTS.md and resolve contradictions with the user explicitly, since two instruction files that disagree leave every later phase guessing.
4. Populate `.workflow/project.md` with the intent, the project map, the production map, the glossary, and the commands you actually ran or found wired into the project.
5. Report what was created, preserved, inferred and still unknown.

## Map the project

Classify each relevant area as **established** (observed, with evidence), **inferred** (plausible, not verified), **incomplete** (partly in place), **missing** (searched for and not found) or **not-applicable** (out of scope, with the reason). Inspect source as well as docs: an interface may have an undocumented component system, and missing documentation does not prove a practice is absent. Cloud-only work needs no design assessment.

## Map the path to production

The **production map** shows how code becomes a running service and how the team recovers when it breaks. Mark each item on the same scale, citing the file, configuration or command that supports it:

- **environments**: local, preview, staging, production, and how they differ;
- **hosting and the deploy method**: where it runs and what ships a version (a CI job, a script, a manual step);
- **data stores and backups**: each store, its backup, and whether a restore has ever been tested;
- **secrets handling**: where secrets live and how the code reads them;
- **monitoring and error tracking**: how the team learns that something broke;
- **the rollback method**: how to return to the previous good version.

A missing item is a finding, not a failure: it tells stip-explore which questions to raise before a change reaches users. A library or local tool may mark most items not-applicable.

## Record a glossary

Add a short **glossary** to `project.md`: the project's domain terms, one line each, with the name the code uses when it differs. A shared vocabulary keeps the user, the contract and the code naming the same things. Start with the terms met while mapping; later changes extend it.

## Calibrate to the person

Infer the user's experience from how they write: their vocabulary, their questions, what they take for granted. Ask once, only if it stays unclear. A beginner gets the reason and a safe default; an experienced engineer gets the decision and the trade-off. The locks are identical for both. Stip stores nothing about the person, so each session infers again from the conversation.

## Using extension references in this phase

All 32 domain packages are bundled in this skill under `assets/extensions/`, and setup makes each one available in the project. Availability is not selection. Setup preserves already configured packages, customizations and disabled entries; keep existing extension configuration, and register a custom path only when its package exists. Use the catalog descriptions to note which domains the project evidence touches, and leave the full references unread: stip-explore selects and reads only the references a change needs.

## Orchestration

When adopting native orchestration, read [references/orchestration.md](references/orchestration.md). Identify the current host and preserve its existing model, agent and permission settings. Prepare only that host's worker definitions with the bundled `configure_agents.py`; unassigned roles inherit. OpenCode uses its own workers and plugin settings, while Codex and Claude Code use their respective native files. Leave existing approved changes unmigrated and start no workers during setup.

Keep project discovery with the main coordinator. Delegate a bounded inventory only if it will resolve a useful question; an installed extension or configured role does not require a worker.

## What the engine enforces

Setup writes workflow metadata with user approval required, and the engine refuses any configuration that disables it. Bootstrap creates no change folder: the first real stip-explore creates its own. A successful bootstrap means the workflow is in place, not that the project is production-ready; the production map says how far it is.

## Runtime

Use `scripts/setup_stip.py` above for normal bootstrap, including the bundled catalog. The low-level `workflow.py bootstrap` command only creates workflow metadata and remains available for core-only fixtures.


Use the Python runtime bundled with this skill, independent of the current directory:

```text
python3 <this-skill-directory>/scripts/workflow.py --root <physical-project-root> <command>
```

Python 3.10+ and Git are required for implementation and archive. Run `--help` or `<command> --help` for exact arguments. The runtime is offline and never installs tools. System/developer instructions, current user intent and environment permissions remain authoritative.

For explicit OpenCode `/stip-*` command files, run `python3 <this-skill-directory>/scripts/install_opencode_commands.py --destination <project-root>/.opencode/commands` when requested. Use `~/.config/opencode/commands` instead for a requested global installation. This installs wrappers that load the existing skills; it does not duplicate their procedures.
