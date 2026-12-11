---
name: stip-bootstrap
description: Set up Stip once in a new or existing repository. Scan the project for facts, talk with the user to learn what they want, map the project and its path to production, and propose the first change (foundations or docs alignment). Use before the first change, not before each feature.
license: Apache-2.0
metadata:
  version: "2.1.0"
  author: BRYANN2K
---

# stip-bootstrap

Bootstrap is a tech lead's first week on a project. Learn what exists and how it reaches production. Agree with the owner on what they want. Leave the project ready for its first change. It runs once. Feature work starts at stip-explore, and rerunning bootstrap preserves current changes and project notes.

It runs in three steps: **scan** for facts, **get to know the project** with the user, then **record** the map and propose the first change.

## 1. Scan for facts

Run the bundled scanner before forming any opinion:

```text
python3 <this-skill-directory>/scripts/scan_project.py --root <physical-project-root> --format markdown
```

Use `--format json` when you need the detail. The scanner is read-only and offline. It reports:

- languages, manifests and their declared commands;
- frameworks, CI, deploy configuration and tests;
- environment files, without their values;
- every doc with its kind and age;
- **doc drift**: links and file paths in docs that no longer exist;
- conventions such as the docs and decision folders and linters;
- any existing `.workflow/`.

Detection is heuristic, so confirm what matters in the code. Then run `python3 <this-skill-directory>/scripts/setup_stip.py --root <physical-project-root>`. Setup:

- prepares the workflow and appends one bounded block to AGENTS.md;
- adds an `@AGENTS.md` import to CLAUDE.md while preserving existing instructions;
- copies all bundled domain packages into the project as available extensions.

It does not initialize Git, choose a stack, certify maturity, or select extensions for any change.

## 2. Get to know the project, together

Facts are your job; intent is the owner's. Code shows what happens, not what was meant, so open a conversation before writing the map.

**Restate what you understood** in a few lines:
- what the project seems to be;
- its stack;
- how it runs and how it ships;
- the state of its docs;
- the risks the scan surfaced, such as a tracked `.env` file, no CI, or docs that contradict the code.

**Then ask numbered questions, each with a recommended answer** drawn from the evidence, so "yes" accepts it. Use the host's question tool if it has one.

1. **What is it for, and for whom?** Recommend from the README and the code.
2. **Which stage is it at?** A prototype, an MVP, or in production with real users? Recommend from the deploy configuration and the monitoring you found.
3. **What do you want next?** One to three outcomes, which become the first changes.
4. **Which constraints are real?** Deadlines, budget, where data must live, a law, an accessibility level, the skills of whoever maintains it.
5. **What must stay as it is?** The conventions and documents the owner cares about.

Fold their corrections into the map. Mark what they told you apart from what you observed. For a new, empty repository, this conversation is the whole map: clarify the minimum intent, and leave the stack to the first change.

## 3. Record the map

Populate `.workflow/project.md` with four things:
- the intent agreed above;
- the project map;
- the production map;
- the glossary.

Add the commands you actually ran or found wired into the project. Link to existing docs rather than copying them, so each fact lives in one place. Review the existing AGENTS.md, and resolve contradictions with the user explicitly: two instruction files that disagree leave every later phase guessing.

**Project map.** Classify each relevant area:
- **established**: observed, with evidence;
- **inferred**: plausible, not verified;
- **incomplete**: partly in place;
- **missing**: searched for and not found;
- **not-applicable**: out of scope, with the reason.

Inspect source as well as docs. An interface may have an undocumented component system, and missing documentation does not prove a practice is absent.

**Production map.** It shows how code becomes a running service, and how the team recovers when it breaks. Mark each item on the same scale, citing the file, configuration or command:
- environments;
- hosting and the deploy method;
- data stores and backups, including whether a restore was ever tested;
- secrets handling;
- monitoring and error tracking;
- the rollback method.

A missing item is a finding, not a failure. It tells stip-explore which questions to raise before a change reaches users.

**Glossary.** The project's domain terms, one line each, with the name the code uses when it differs.

## Write the default organization

For a new project, run `org init` once setup is done. It writes `.workflow/org/`:
- three lanes, `bug`, `fast` and `full`, each with when it fits and what it changes;
- four roles, `researcher`, `implementer`, `reviewer` and `writer`, and the role behind each phase;
- no gates and no model tiers.

Tell the person in two sentences what it is: how this project builds software, versioned with the code, and optional to edit. For an existing project, offer it rather than run it, since every later change then records its lane. When `.workflow/config.json` already has an `orchestration` block, leave the org out until those settings move into it, because the engine accepts one source of truth. Without an org, the workflow runs as before.

## Propose the first change

End by recommending the first change. The user decides, and may skip it.

### A new project: `foundations`

Before any feature, settle once what a tech lead settles:
- the product frame and the declared constraints;
- the stack. Proven technology is the default. A one-way door, such as hosting, the primary database, the identity provider or the language, gets a short decision record.
- an architecture that is just enough: a context sketch, the data model, the integrations and the main risks. Start as one deployable of deep modules.
- a minimal design system when a person uses a surface;
- a walking skeleton that runs end to end.

### An existing project: `docs-alignment`

Propose this change when:
- the scan shows doc drift;
- core docs are missing;
- instructions contradict each other.

Align the docs to a convention: the project's own if it has one, otherwise this baseline.

- **README**: what the project is, who it serves, quick start, how to run the tests.
- **CONTRIBUTING**: setup, commands, conventions, how to propose a change.
- **Architecture**: context, main parts, data, integrations, key decisions.
- **Decision records**: in the existing folder, else `docs/decisions/NNNN-<slug>.md`.
- **CHANGELOG**: for anything released to others.
- **SECURITY**: for public projects.
- **AGENTS.md**: agent instructions only. As docs grow, sort them by type: tutorials, how-to guides, reference and explanation.

Keep what is good and fix what is false. Leave the rest.

Both changes go through stip-explore and the user's approval like any other. A rerun of the scanner showing no drift makes a good acceptance criterion. Bootstrap itself rewrites no project docs beyond AGENTS.md and the workflow files, because a wholesale rewrite without approval would discard the conventions the owner asked to keep.

## Calibrate to the person

Infer the user's experience from how they write. Ask once, only if it stays unclear.
- **A beginner** gets the reason and a safe default.
- **An experienced engineer** gets the decision and the trade-off.

The locks are identical for both. Stip stores nothing about the person.

## Using extension references in this phase

All 32 domain packages are bundled under `assets/extensions/`, and setup makes each one available. Availability is not selection. Setup preserves configured packages, customizations and disabled entries; register a custom path only when its package exists. Note which domains the project evidence touches, and leave the full references unread: stip-explore selects and reads only what a change needs. `software-architecture` and `design-system` usually serve `foundations`; `content-design` serves `docs-alignment`.

## Orchestration

When adopting native orchestration:
- Read [references/orchestration.md](references/orchestration.md).
- Identify the current host, and preserve its existing model, agent and permission settings.
- Prepare only that host's worker definitions: with an org, `org sync --host <client>`; without one, the bundled `configure_agents.py`. Unassigned roles inherit.
- Leave existing approved changes unmigrated, and start no workers during setup.

Keep project discovery with the main coordinator.

## What the engine enforces

Setup writes workflow metadata with user approval required. The engine refuses any configuration that disables it.

Bootstrap creates no change folder: the first real stip-explore creates its own. A successful bootstrap means the workflow is in place, not that the project is production-ready. The production map says how far it is.

## Runtime

Use `scripts/setup_stip.py` above for normal bootstrap, including the bundled catalog. The low-level `workflow.py bootstrap` command only creates workflow metadata, and remains available for core-only fixtures.

Use the Python runtime bundled with this skill, independent of the current directory:

```text
python3 <this-skill-directory>/scripts/workflow.py --root <physical-project-root> <command>
```

- **Requirements:** Python 3.10+ and Git, for implementation and archive.
- **Exact arguments:** run `--help` or `<command> --help`.
- **Offline:** the runtime never installs tools.
- **Authority:** system and developer instructions, current user intent and environment permissions remain authoritative.

For explicit OpenCode `/stip-*` command files, run `python3 <this-skill-directory>/scripts/install_opencode_commands.py --destination <project-root>/.opencode/commands` when requested. Use `~/.config/opencode/commands` instead for a requested global installation. This installs wrappers that load the existing skills; it does not duplicate their procedures.
