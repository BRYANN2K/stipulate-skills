---
doc_type: reference
id: DOC-ORG
status: accepted
owner: stip-core
updated: 2026-12-12
---

# Engineering organization as code

A project can describe how it builds software in a few files under `.workflow/org/`, versioned with the code:
- the **roles** and the craft each one brings;
- the **model tier** each role runs on, for each client;
- the **lanes** a change can take;
- the **gates** that a person or an agent must answer.

One command compiles the roles into the native agents of Claude Code, Codex and OpenCode. The engine reads the same files. It requires each change's lane and gate decisions, and binds them, with the org itself, into the approved contract. A team changes how it works through a reviewed commit, like any other code.

The idea comes from Warp's [Open Factory Spec](https://github.com/warpdotdev/open-factory-spec), and the files use its field names where they overlap. Stip keeps its own stages and locks.

## What does not change

- **Stages and locks are fixed.** No org key can remove approval, evidence, the documentation gate or the scoped commit.
- **No org, no change.** A project without `.workflow/org/` behaves exactly as before, and so does any change opened before its org existed.
- **Same requirements.** Stip still needs only Python 3.10+ and Git. The YAML reader is part of the engine.

## Files

```text
.workflow/org/
  org.yaml            # schema, name, tiers, lanes, gates, stages
  roles/<name>.md     # frontmatter, then the role's craft
  README.md           # optional
  x-<anything>        # optional; not interpreted, but bound like every file
```

Any other entry is refused. Files whose names start with a dot, such as `.DS_Store`, are ignored.

### org.yaml

```yaml
schema: stip-org/1
name: acme-shop

tiers:
  strong: {claude-code: opus, codex: gpt-6.2-sol}
  fast: {claude-code: haiku}

lanes:
  - lane: bug
    when: Something that used to work is broken.
    prompt: Reproduce the failure with a test first, then fix the cause and keep the test.
  - lane: full
    when: Any other change, and whenever in doubt.

gates:
  schema-signoff:
    stage: validate
    when: The change alters a database schema, stored data or a public API.
    prompt: Confirm the migration plan and its rollback.
    by: person

stages:
  apply: implementer
  check: reviewer
  docs: writer
```

| Key | Required | Meaning |
|---|---|---|
| `schema` | yes | `stip-org/1`. A later version keeps reading this one. |
| `name` | yes | The organization's name. |
| `tiers` | no | A tier name maps to one native model identifier per client: `claude-code`, `codex` or `opencode`. A missing client, or `inherit`, keeps the client's own model. |
| `lanes` | no | A list of `{lane, when, prompt}`. `lane` is a slug, `when` says in prose when the lane fits, and the optional `prompt` says what the work does differently on it. |
| `gates` | no | A gate id maps to `{stage, when, prompt, by}`. `stage` is `validate` or `check`. `when` says when the gate applies, and `prompt` says what must be answered. `by` is `person` (the default) or `agent`. |
| `stages` | no | `apply`, `check` or `docs` maps to the role that does that phase by default. The role must list that phase. |

Ids are slugs: lowercase letters, digits and hyphens. A key that starts with `x-` is accepted and ignored, at any level, so teams can annotate without forking the format. Any other unknown key is refused.

### Role files

```markdown
---
description: Checks a change against its acceptance criteria and looks for what breaks it.
phases: [check]
tier: strong
effort: high
extensions: [security-engineering]
---

Check each acceptance criterion against current evidence...
```

| Field | Required | Meaning |
|---|---|---|
| `description` | yes | One line. It becomes the native agent's description, which clients use to pick a subagent. |
| `phases` | yes | The phases the role can work in: `apply`, `check` and `docs`. |
| `tier` | no | A tier from `org.yaml`. |
| `effort` | no | A native effort level. It is checked against a capability snapshot, as with `configure_agents.py`. |
| `extensions` | no | The extension ids this role reads when a change selects them. |

The file name is the role name. `discovery` and `coordinator` are refused, because discovery and coordination stay with the main session. The body is required: it is the craft the role brings, written as guidance for a peer.

## The YAML subset

The engine reads a strict subset of YAML with the standard library. Every accepted file is also valid YAML for other tools.

| Accepted | Refused, with the file and the line |
|---|---|
| Block mappings and block lists, including a list at the same indentation as its key | Anchors (`&`), aliases (`*`) and tags (`!`) |
| Plain, `'single'` and `"double"` quoted scalars on one line | Document markers (`---`, `...`) and directives |
| `true`, `false`, `null`, `~`, integers and decimals | Flow collections inside flow collections |
| Block scalars `\|`, `\|-`, `>` and `>-` | Duplicate keys |
| Flow lists and mappings that hold only scalars, such as `[apply, check]` | Indentation with tabs |
| Comments, on their own line or after a value | A plain value that contains `: `, which must be quoted |

A value on several lines needs `|` or `>`. Quoted keys and complex keys are not supported.

## Commands

All three print JSON on standard output. A refusal prints `{"error": ...}` on standard error and exits with status 1.

```text
python3 <skill>/scripts/workflow.py --root <project> org init
python3 <skill>/scripts/workflow.py --root <project> org check
python3 <skill>/scripts/workflow.py --root <project> org sync --host <claude-code|codex|opencode> [--dry-run] [--capabilities <file>] [--coordinator-model <model>]
```

- **`org init`** writes the default org: lanes `bug`, `fast` and `full`, the roles `researcher`, `implementer`, `reviewer` and `writer`, and `stages` mapping apply, check and docs to the last three, with no gates and no tiers. It refuses when `.workflow/org/` already exists. The `stip-bootstrap` skill runs it for a new project. The engine's `bootstrap` command writes no org.
- **`org check`** validates every file and prints the parsed org, with each file's digest. Role bodies are left out.
- **`org sync`** writes one native agent per role, named `stip-role-<name>`, into `.claude/agents/`, `.codex/agents/` or `.opencode/agents/`. Its instructions are Stip's fixed coordination rules, then the role's body. The bindings map `*/<role>` to the agent and `<phase>/*` to the `stages` role's agent. The command reuses the safeguards of [native worker configuration](native-agents.md). A customized or unowned file is preserved and refused. An explicit model or effort needs a verified capability snapshot. `--dry-run` writes nothing. `org sync` needs `configure_agents.py` next to `workflow.py`, as in every skill's `scripts/` directory.

Workers, which run with `STIP_WORKER` set, cannot run `org init` or `org sync`.

## Lanes and gates in a change

A change opened by `explore` while `.workflow/org/org.yaml` exists records `"org": true` in its state, and `explore` reports the org's lanes, gates, stages and roles. For such a change:

**The lane.** When the org declares lanes, spec.md holds exactly one line:

```text
Lane: bug — the export regressed after the last release.
```

**Validate gates.** When the org declares validate gates, spec.md holds a `## Gates` section with one line per gate:

```markdown
## Gates

- schema-signoff: applies — add the column nullable, backfill, then enforce; rollback drops the column.
- public-api: not-applicable — no endpoint changes.
```

`validate` and `approve` refuse when:
- the lane line is missing, repeated or unknown, or has no reason;
- a gate is missing, repeated or unknown;
- a decision is neither `applies` nor `not-applicable`;
- a gate line has no text.

The separator may be `—`, `--` or `-`. Lines inside fenced code blocks are ignored, so a spec can show examples. The person's approval of the contract is their answer to the validate gates.

**Check gates.** When the org declares check gates, the check results JSON holds a `gates` array with one entry per check gate:

```json
{"subject_digest": "...",
 "criteria": [{"id": "AC-1", "status": "passed", "evidence": "..."}],
 "gates": [{"id": "security-review", "status": "passed", "evidence": "Ana: threat model reviewed, no new entry point.", "by": "person"}]}
```

- The status is `passed`, `failed` or `not-applicable`, and the evidence is required.
- A gate with `by: person` that passes needs `"by": "person"`.
- The change reaches `checked` only when every criterion passed and every gate is passed or not-applicable.
- `evidence.md` lists the gate results under `## Gates`.
- A change without check gates keeps the usual results format.

**Status.** `status <id>` of an org change reports the lane with its reason, the validate gate decisions, and the latest check gate results.

**Plans.** In an execution plan, each task's role must be a role of the org, and that role must list the task's phase.

## Binding and compatibility

- The contract digest of an org change also covers every file under `.workflow/org/`. Editing, adding or removing one after approval makes `start` and `check` refuse until the change is validated and approved again. An agent therefore cannot quietly drop a gate.
- A change opened without an org has no `org` key, and its digest is computed exactly as before. Changes approved before this feature stay approved. A test starts fixtures approved by the earlier engine.
- An older engine that meets an org change computes a different digest, so it refuses to start or check it rather than ignore the org.

## One source of truth

Native roles used to live in the `orchestration` block of `.workflow/config.json`, as described in [native worker configuration](native-agents.md). That block keeps working in a project without an org. With an org, `org check`, `org sync` and `org init` refuse while the block is present, and name it. `configure_agents.py` run directly in a project with an org refuses and points to `org sync`. To move, carry each client's role models into `tiers` and the role files, then remove the block.

## Limits

- **A gate answer is an attestation, not an authentication.** The engine records who the agent says answered, the same way approval is recorded.
- **Lanes are guidance.** A lane is recorded, approved and followed by the skills; it never skips approval, check, docs or archive.
- **Prose conditions need judgement.** A gate's `when` is judged by the agent and the person. The engine requires the decision and its reason, so a wrong "not-applicable" is visible at approval.
- **Additional capabilities (v1.1):**
  - **Read-only roles (`access: read-only`)** in `roles/<name>.md` compile to native restrictions (`disallowedTools` in Claude Code, `edit`/`write` deny in OpenCode, `sandbox_mode = "read-only"` in Codex) and refuse non-empty `write_paths` in v2 execution plans.
  - **Role-scoped skills:** optional `.workflow/org/roles/<name>/skills/**/SKILL.md` directories take precedence over shared skills and are surfaced by `org sync`.
  - **Check gate routing (`on_fail: apply | validate`):** failed check gates with `on_fail: validate` return `next_phase: "validate"` to signal a contract revision.
  - **Project scorers (`.workflow/org/scorers/<slug>.md`) & `org retro`:** declare YAML-frontmatter scorers (`name`, `stage`, `labels`, `passing_score`, `sampling_rate`, `tier`) + Markdown rubrics; record optional `scores` during `check`, and aggregate recurring failures across `.workflow/archive/` with `workflow.py org retro`.
  - **Open Factory Spec export & archived benchmarks:** `workflow.py org export --format ofs [--out <dir>]` renders an OFS v0.1 tree (`factory.yaml`, `workers/`, `scorers/`); `workflow.py export-bench <archive-id> --format stip|ofs` turns any archived change into a replayable benchmark task.
  - **Published JSON Schemas (2020-12):** strict schemas with `^x-` extension slots live under `schemas/*.schema.json`.
  - **Not yet built:** showing the lane and gates in the Claude Code mod UI.
