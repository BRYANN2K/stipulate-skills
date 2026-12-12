# Engineering organization as code

## Intent

A project describes how it builds software in a few versioned files under `.workflow/org/`: the roles and their craft, the model tier each role runs on, the lanes a change can take, and the gates a person or an agent must answer. One command compiles the roles into the native agents of Claude Code, Codex and OpenCode. The engine reads the same files: it requires the lane and the gate decisions of each change, and binds them, with the org itself, into the approved contract.

Stip's stages and locks stay fixed. No org file can remove approval, evidence, the documentation gate or the scoped commit. A project without `.workflow/org/` keeps today's behaviour, and so does any change opened before its org existed.

## Files

```text
.workflow/org/
  org.yaml            # schema, name, tiers, lanes, gates, stages
  roles/<name>.md     # Markdown frontmatter, then the role's craft as the body
```

`org.yaml` keys:

- `schema`: `stip-org/1`. Required.
- `name`: the organization's name. Required.
- `tiers`: tier name to a mapping of client (`claude-code`, `codex`, `opencode`) to a native model identifier or `inherit`. A missing client means `inherit`.
- `lanes`: a list of `{lane, when, prompt}`. `lane` is a slug, `when` says in prose when the lane fits, and the optional `prompt` says what the work does differently on it.
- `gates`: gate id to `{stage, when, prompt, by}`. `stage` is `validate` or `check`; `when` says in prose when the gate applies; `prompt` is what must be answered; `by` is `person` (the default) or `agent`.
- `stages`: `apply`, `check` or `docs` to the role that does that phase by default.

Role frontmatter: `description` (required), `phases` (required, a list of `apply`, `check` and `docs`), `tier`, `effort`, `extensions` (extension ids the role reads). The body, the role's craft, is required.

Any key that starts with `x-` is accepted and ignored by the engine. Any other unknown key is refused.

## YAML subset

The engine reads a documented subset of YAML with the standard library: block mappings and lists, plain, single-quoted and double-quoted scalars, `|` and `>` block scalars (with an optional `-`), comments, and flow lists or mappings that contain only scalars. It refuses anchors, aliases, tags, several documents, nested flow collections, duplicate keys and tab indentation, with the file name and the line number.

## Lanes and gates in a change

A change opened by `explore` while `.workflow/org/org.yaml` exists records `"org": true` in its state. For such a change:

- When the org declares lanes, spec.md holds exactly one line `Lane: <lane> — <reason>`.
- When the org declares validate gates, spec.md holds a `## Gates` section with one line per validate gate: `- <gate>: applies — <answer>` or `- <gate>: not-applicable — <reason>`. The person's approval of the contract is the answer to these gates, whatever their `by`.
- When the org declares check gates, the check results JSON holds a `gates` array with one entry per check gate: `{"id", "status": "passed" | "failed" | "not-applicable", "evidence", "by"}`.
- The contract digest also covers every file under `.workflow/org/`.

A gate answered "by person" is an attestation, like approval: the engine records who the agent says answered, it does not authenticate them.

## Acceptance criteria

- AC-1: `workflow.py org check` prints the parsed org as JSON for a valid `.workflow/org/`, and refuses, naming the file and the key, an org with a missing `schema` or `name`, an unknown key that does not start with `x-`, a tier or role that is referenced but not defined, a `stages` role whose `phases` lack that phase, a gate stage other than `validate` or `check`, an id that is not a slug, or a role without a description, phases or body; shown by engine tests on sample orgs.
- AC-2: The org parser reads every construct of the documented YAML subset and refuses anchors, aliases, tags, several documents, nested flow collections, duplicate keys and tab indentation with the file name and line number; shown by parser tests, one per accepted and refused construct.
- AC-3: `workflow.py org sync --host <claude-code|codex|opencode>` writes one native agent `stip-role-<name>` per role, whose description is the role's description and whose instructions are Stip's fixed coordination rules followed by the role's body; `--dry-run` writes nothing; shown by a test where one edit to a role body followed by a sync of each client changes that role's agent in `.claude/agents/`, `.codex/agents/` and `.opencode/agents/`, and no other agent file; each client's ownership manifest records the new digest.
- AC-4: A role's tier resolves to the model its tier maps for the client being synced, and `inherit` or an unmapped client leaves the model to the client; an explicit model or effort is still checked against a verified capability snapshot, and a customized or unowned agent file is still preserved and refused, as with `configure_agents.py` today; shown by sync tests.
- AC-5: When `.workflow/org/` exists and `.workflow/config.json` still holds an `orchestration` block, `org check`, `org sync` and `org init` refuse and name the block to remove; `configure_agents.py` run directly in a project with an org refuses and points to `org sync`; without an org, `configure_agents.py` behaves as before, shown by the existing native-agent tests passing unchanged.
- AC-6: A change explored while `.workflow/org/org.yaml` exists records `"org": true`, and editing, adding or removing any file under `.workflow/org/` after its approval makes `start` and `check` refuse until it is validated and approved again; a change explored without an org records no `org` key, and v1 and v2 changes approved before this change stay approved, shown by a test that starts, with the new engine, fixture changes approved by the engine of commit `41e3d4f` and stored with the tests.
- AC-7: For an org change whose org declares lanes, `validate` and `approve` refuse a spec.md without exactly one `Lane:` line, with a lane the org does not declare, or with an empty reason; shown by engine tests.
- AC-8: For an org change, `validate` and `approve` refuse a spec.md whose `## Gates` section misses a validate gate of the org, repeats one, names an unknown gate, uses a decision other than `applies` or `not-applicable`, or leaves the text empty; shown by engine tests.
- AC-9: For an org change with check gates, `check` refuses a results file whose `gates` array misses, repeats or invents a gate, has an unknown status or empty evidence, or marks a gate with `by: person` as passed without `"by": "person"`; the change reaches `checked` only when every criterion passed and every gate is passed or not-applicable; evidence.md lists the gate results; a change without check gates keeps today's results format; shown by engine tests.
- AC-10: For an org change, `plan` refuses a v2 execution plan task whose role is not a role of the org or whose phase is not in that role's `phases`; shown by an engine test.
- AC-11: `status` of an org change reports its lane with the reason, its validate gate decisions and its latest check gate results; shown by an engine test.
- AC-12: `org init` writes a default org that `org check` accepts: lanes `bug`, `fast` and `full`, no gates, no tiers, the roles `researcher`, `implementer`, `reviewer` and `writer`, and `stages` mapping apply, check and docs to the last three; it refuses when `.workflow/org/` already exists; the engine's `bootstrap` command writes no org, so callers and tests that bootstrap a project keep today's behaviour; shown by engine tests.
- AC-13: The skills follow the org when it exists: `stip-explore` reads it, proposes a lane with its reason and names the gates that may apply; `stip-validate` writes the `Lane:` line and the `## Gates` section and presents both at approval; `stip-apply` delegates through `stages` and the org roles; `stip-check` reports the check gates; `stip-bootstrap` runs `org init` for a new project and explains the default org; each says nothing changes without an org; shown by reading the SKILL.md files and by `validate_skills.py`.
- AC-14: The skill bench shows no regression: on the worktree configuration, the explore-interview mean stays at or above 13.8 out of 20 (the after-claude baseline of 14.8 minus its standard deviation of 1.0), relevant extensions selected and irrelevant ones left out are each at most one case below the after-claude baseline, and check still refuses every insufficient result; shown by a bench report saved under `evals/runs/` and summarized in evidence.
- AC-15: `docs/org.md` documents the files, every key, the YAML subset, the commands, the precedence over the `orchestration` block, the lane and gate formats, and the limits (attestation, no authentication, stages not configurable); README and `docs/native-agents.md` link to it; shown by reading the documents.
- AC-16: The engine and `configure_agents.py` still use only the Python standard library; `build_skills.py` leaves every shipped copy identical to its source; `validate_skills.py`, `validate_extensions.py` and `python3 -m unittest discover -s tests` pass; shown by their output.

## Out of scope

- Scorers in `.workflow/org/scorers/`, their use by check and the retro, the export to an Open Factory Spec tree, and archived changes exported as benchmark tasks.
- Routing stages by lane. A lane is recorded, bound and followed by the skills as guidance; it never skips approval, check, docs or archive.
- Read-only roles enforced by each client, such as a `writes: false` key.
- Showing the lane and gates in the Claude Code mod's band and pane, and extending its write guard to `.workflow/org/`. The mod keeps working, because it reads the engine's status and does not compute digests.
- Converting an existing `orchestration` block into an org. The engine refuses the mix and names the block instead.
- Moving a change opened before the org into the org.
- Authenticating the person who answers a gate, and full YAML.

## Open decisions

- Should the default org declare lanes, so every change of a new project carries a `Lane:` line written by the skill? This contract says yes: the line costs one sentence and makes the path of every change readable.
- Should a lane change anything mechanical in this version? This contract says no: lanes are guidance plus a recorded, approved choice, and routing waits until the recorded lanes show it is needed.
