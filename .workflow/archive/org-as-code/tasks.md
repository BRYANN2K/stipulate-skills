# Plan

One agent works through the slices in order. Each slice ends with its tests passing and the full suite green.

## Test seams

- **CLI**: `workflow.py org check | sync | init`, and the existing `bootstrap`, `explore`, `validate`, `approve`, `start`, `plan`, `check` and `status`.
- **Functions**: `parse_yaml(text, name)` and `load_org(root)` in `workflow.py`; `configure(...)` and `build_projection(...)` in `configure_agents.py`.
- **New test file**: `tests/test_org.py`. Existing tests stay unchanged, so they prove the behaviour without an org.

## 1. Walking skeleton: a lane from `org.yaml` to approval

- A minimal parser: block mappings, block lists, plain scalars, comments.
- `load_org` reads `schema`, `name` and `lanes`; `org check` prints them.
- `explore` records `"org": true` when `org.yaml` exists; `contract()` adds the digest of the files under `.workflow/org/` only for such a change.
- `validate` and `approve` require the `Lane:` line.
- Proof: one test runs explore, validate, approve, edits `org.yaml`, and sees `start` refuse. A second test proves a change without an org, and v1 and v2 fixtures approved by the engine of commit `41e3d4f`, keep their approval.
- Covers AC-6 and AC-7, and part of AC-1.

## 2. The full YAML subset and the org schema

- Quoted and block scalars, flat flow collections, and every refusal with its line number.
- Every `org.yaml` key, the role files' frontmatter and body, `x-` keys, references between tiers, roles, lanes and stages.
- Covers AC-1 and AC-2. Depends on 1.

## 3. Gates, plan roles and status

- The `## Gates` section at validate and approve; the `gates` array at check, its effect on `checked`, and its lines in evidence.md.
- Plan tasks checked against the org roles and their phases.
- `status` reports the lane, the gate decisions and the gate results.
- Covers AC-8, AC-9, AC-10 and AC-11. Depends on 2.

## 4. Roles compiled into native agents

- `org sync --host` builds the projection from the org: one `stip-role-<name>` per role, tiers resolved per client, the role body after the fixed coordination rules.
- It reuses `configure_agents.py`'s validation, ownership manifest, locking and rollback. The engine imports `configure_agents` lazily from its own directory; `configure_agents.py` never imports the engine and refuses to run alone when an org exists.
- The refusal when an `orchestration` block and an org coexist.
- Covers AC-3, AC-4 and AC-5. Depends on 2.

## 5. Default org

- `org init` writes the default org; the engine's `bootstrap` stays unchanged, and the `stip-bootstrap` skill runs `org init` for a new project (slice 6).
- Covers AC-12. Depends on 2 and 4, so the default roles sync cleanly.

## 6. Skills, docs and measurement

- Update the five SKILL.md files, regenerate the copies with `build_skills.py`, write `docs/org.md`, link it from README and `docs/native-agents.md`.
- Run the package validators and the full suite, then the bench on the worktree configuration.
- Covers AC-13, AC-14, AC-15 and AC-16. Depends on 1 to 5.

## One-way doors and rollback

- **The `stip-org/1` file format.** Users will edit these files. The version field lets a later reader keep accepting version 1. Rollback before release: change the format freely, since no project has an org yet.
- **The `org` key in change state.** No schema version changes. An older engine that meets an org change computes a different digest and refuses to start or check it, so it fails closed. Rollback: revert the commit; an org change in flight is then validated and approved again with the older engine.
- **Safeguard.** The fixture test of slice 1 runs before any other slice, so an accidental change to existing digests is caught first.
