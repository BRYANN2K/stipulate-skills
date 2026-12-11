# Engineering organization as code

## Problem

A Stip user still configures agents one client at a time. Roles live in `.workflow/config.json` under `orchestration.clients.<host>.roles`, repeated for Claude Code, Codex and OpenCode. `scripts/configure_agents.py` projects them into native agents with a generic prompt ("bounded implementation or specialist work"). The pipeline itself is fixed in the engine and in the skills' prose: a project cannot say "a schema change needs a migration sign-off", "small reversible changes take a short lane" or "the reviewer runs on our strongest model".

So nobody can read, review or version how a project builds software as one thing, and a team cannot change it through a pull request.

Warp's Open Factory Spec (read at `a2e08ab`, with the `warp-factory-examples` repository at `2e863b3`) shows the target shape: the engineering organization is a set of YAML and Markdown files in Git. Its default blueprint routes work through triage, spec, implement and review with transitions written in prose; roles are `worker.md` files; scorers audit the runs afterwards. Analysis: `docs/analyse-open-factory-spec.fr.md` (working note).

## What Stip takes, and how it differs

| Open Factory Spec | Stip org as code |
|---|---|
| `factory.yaml` with a blueprint | `.workflow/org/org.yaml`: lanes, conditional gates, the role that runs each stage. The stages and their locks stay fixed by Stip. |
| `workers/<name>/worker.md` per role, with a model per harness | `.workflow/org/roles/<name>.md`: one file per role, compiled into each client's native agents by `org sync`. |
| Transitions and gate conditions in prose, judged by the agent | The same, but the engine requires a **recorded decision** for each gate (applies or not, with a reason) before approval, and binds those decisions into the approved contract digest. |
| `transition_stage` declared by the agent, audited by a sampled scorer | Stage moves are engine commands, so they are locked, not only audited. Scorers audit the craft the engine cannot see. |
| `scorers/<slug>/scorer.md` | `.workflow/org/scorers/<slug>.md`, same fields (labels, passing score). Used by check and the retro, later. |
| Runners, automations, webhooks | Not taken: Stip stays skills only, runs inside the client already open, and needs only Python and Git. |

## Draft design

```text
.workflow/org/
  org.yaml              # model tiers, lanes, gates, role per stage
  roles/<name>.md       # frontmatter: description, phases, tier, effort, extensions, writes; body: the role's craft
  scorers/<slug>.md     # optional rubrics (second slice)
```

```yaml
schema: stip-org/1
name: acme-shop
tiers:                  # mapped once, used by every role
  strong: {claude-code: opus, codex: gpt-6.2-sol, opencode: inherit}
  fast:   {claude-code: haiku, codex: inherit, opencode: inherit}
lanes:
  - lane: bug
    when: Something that worked is broken. Reproduce it with a failing test first.
  - lane: fast
    when: Small, reversible, confined to one place, with no data, security or public API effect.
    prompt: Skip tasks.md; one criterion per visible effect.
  - lane: full
    when: Default.
gates:
  schema_signoff:
    stage: validate
    when: The contract changes a database schema, stored data or a public API.
    prompt: Confirm the migration plan and its rollback.
    by: person
stages: {apply: implementer, check: reviewer, docs: writer}
```

- **`org check`** validates the files: unknown keys are rejected except `x-` keys, roles and stages must exist, tiers must be mapped.
- **`org sync --host <client>`** (an engine command) generates `.claude/agents/stip-*.md`, `.codex/agents/stip-*.toml` or `.opencode/agents/stip-*.md` from the role files, reusing `configure_agents.py` and its ownership manifest.
- **Lanes and gates in the engine.** Spec.md carries the lane and its reason, and one decision per validate gate; the check report carries one result per check gate. `validate`, `approve` and `check` refuse a missing or unknown decision, and the org files are bound into the contract digest of each change opened under the org.
- **Core locks are not configurable.** No org key can remove approval, evidence or the scoped commit.
- **`by: person`** gates are answered the way approval is recorded today: an attestation of the person's answer, not an authentication. Binding the gate decisions into the contract digest makes any later edit visible.
- **A new project gets a default org**: the `stip-bootstrap` skill runs `org init`, which writes the three lanes, four roles, no gates and no tiers. The engine's `bootstrap` command is unchanged. A project without `.workflow/org/` keeps today's behaviour exactly, and so does any change opened before its org existed.
- **Migration.** Without an org, the `orchestration` block in `config.json` keeps working. With an org, the engine refuses the block and names it, so there is one source of truth; `org init` adds the default org to an existing project.

## Appetite and slices

About a few days of agent work, in vertical slices:

1. Org files, parser and `org check`.
2. Roles compiled into native agents by `org sync`, for the three clients.
3. Lanes and gates recorded by the engine and bound at approval, through one optional `org` key in the change state and no schema version change.
4. Default org through `org init`, run by the bootstrap skill for a new project; docs and README.
5. Later: scorers used by check and the retro; export to an Open Factory Spec tree; archived changes exported as benchmark tasks.

## Door and blast radius

- **One-way for the file format**: users will edit these files, so the schema needs a version and `x-` keys from day one.
- **The state gains one optional key**: v1 and v2 changes without it keep their digest and their approval.
- **Blast radius**: every new project and every client integration. Nothing changes for an existing project until it adds an org, and in-flight changes keep their approval.

## Premortem

1. **A hand-written YAML parser breaks** on syntax people use (anchors, flow style). Mitigation: a strict, documented subset that rejects the rest with a line number, or JSON.
2. **Ceremony.** Warp's `poteto-factory` example is a deliberate parody: twenty stages to produce one text file. Mitigation: the default org is short, and a beginner never has to open it.
3. **An agent edits `org.yaml` to drop a gate.** Mitigation: the org digest is bound at approval, so an edit after approval revokes it. Extending the Claude Code mod's write guard to `.workflow/org/` comes later.
4. **A prose gate is judged "not applicable" to skip it.** Mitigation: the reason is recorded and shown at approval, and a scorer can audit it later.
5. **Two sources of truth** (`config.json` orchestration and the org). Mitigation: the engine refuses the mix and names the block to remove.

## Success signal

- In a test project, one edit to a role file followed by `org sync` changes the agents of all three clients.
- In this repository, every change after this one shows its lane and its gate decisions at approval.
- The bench shows no regression on explore, selection and check.

## Decisions and open questions

Round 1, answered by the owner on 2026-12-11:

1. **File format: a strict YAML subset plus Markdown frontmatter**, read by the engine with the standard library.
2. **Layout: Stip's own `.workflow/org/`**, with Open Factory Spec field names; an export to an OFS tree comes later.
3. **First version: slices 1 to 4**: org files and `org check`, roles compiled by `org sync`, lanes and gates in the engine, the default org at bootstrap. Scorers and exports come later.
4. **`orca-plugin`'s signed approval is abandoned.** The engine and its copies were restored to the last commit, and `packages/orca/` and its test were removed; a copy remains in `git stash`. Person-only gates therefore rely on the same attestation as approval.

Settled while writing the contract (reversible, open to the owner's review):

- Gates attach to two stages in this version: `validate`, where the approval is the person's sign-off, and `check`, where the check report carries the answer.
- The YAML subset accepts flat flow collections such as `[check]` or `{codex: inherit}`, and rejects nested ones.
- The parser lives in the engine. `org sync` imports `configure_agents.py` from the same directory, which never imports the engine, so no new file ships with the skills.
- Lanes have no mechanical effect in this version: the lane is recorded, approved and followed by the skills as guidance.
- Gate fields follow Open Factory Spec: `when` and `prompt`. A lane's optional `prompt` says what changes on it; the earlier `confirm` key is dropped, since the person already approves the lane with the contract.
- The default roles are `researcher`, `implementer`, `reviewer` and `writer`; the coordinator stays the main session.
- Amended during apply on 2026-12-11: the engine's `bootstrap` writes no org, because the default lanes would otherwise require a `Lane:` line in every existing test and caller that bootstraps a project. The bootstrap skill runs `org init` instead.
