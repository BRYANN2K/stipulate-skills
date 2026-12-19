# project-inputs: the tech lead's project files reach every agent, locked

Status: draft, waiting for the tech lead's approval. Tests: `tests/test_stip3_inputs.py` (they fail today).

## Why

The tech lead's work happens before the build: the product, the design, the architecture. Today the engine passes only the contract to the agents. A builder never sees the screens or the decisions already taken, so it invents the interface and reopens settled choices. Nothing stops it from editing those files either. And a spec approved against one design can still be built after that design changed.

## Scope

- **Project inputs** are files that only the tech lead changes. By default: `PRODUCT.md`, `DESIGN.md`, `ARCHITECTURE.md`, `AGENTS.md`, `CLAUDE.md` and the `design/` folder. `project_inputs` in `.stip/config.json` replaces that list.
- **Citations**: the `inputs` field of `spec.json` lists what the spec relies on. `FILE` cites a whole file, and `FILE#anchor` cites one section.
  - The anchor is the heading's GitHub anchor: lowercase, punctuation dropped, spaces turned into hyphens.
  - A section runs from its heading to the next heading of the same or a higher level. Headings inside code fences don't count.
  - A cited section also carries the file's YAML frontmatter (the `DESIGN.md` tokens).
- The engine reads cited texts **from the base branch**, the one the spec's worktree starts from. The spec state records a hash per citation, under `inputs`.
- **Prompts**: builders and the reviewer receive the cited texts.
- **Lock**: when a builder step touches a project input, the engine undoes it, as it does for a change to the contract.
- **Freshness**: a spec whose cited text changed after approval doesn't start. A spec that already started gets a warning.
- **Docs**: `docs/stip3.md` gains a "Project inputs" section, which says where the templates are (`skills/stip-define/assets/`).

## Out of scope

- The templates themselves, and how `stip-define` uses them: that is the spec `define-reads-inputs`.
- Bots proposing changes to project inputs.
- Visual evidence: screenshots in the PR, and checking that code uses the tokens.
- Reading Figma directly.

## Acceptance criteria (EARS)

- AC-1: When the tech lead approves a spec whose `spec.json` lists `inputs`, the system shall record a hash of each cited text on the base branch, and print the citations it recorded. A cited text is the whole file, or the section plus the file's YAML frontmatter.
- AC-2: If a citation names a file or a section that does not exist on the base branch, or an anchor that several headings share, then the system shall refuse the approval and name each such citation.
- AC-3: If a cited file in the working tree differs from the base branch, then the system shall refuse the approval and say to commit it to the base branch first.
- AC-4: If a spec's `files` or `docs` include a project input, then the system shall refuse the approval, because only the tech lead changes project inputs.
- AC-5: When the system starts a builder (each attempt and the review fix) or the reviewer for a spec with citations, the prompt shall hold each citation followed by its text. A builder's prompt shall also name the project inputs as locked.
- AC-6: If a builder step changes, adds or deletes a project input, then the system shall restore the project inputs as they were at the spec's start. It shall treat the step like a change to the contract: the attempt counts as red and the next attempt is told why, and a review fix is undone.
- AC-7: When a run finds that a cited text on the base branch no longer matches its approval, the system shall not start the spec and shall set its status to `changed`. `status` and the monitor shall name each changed citation and say to read it and approve again.
- AC-8: When the tech lead approves a `changed` spec again, the system shall record the new hashes, and the next run shall build the spec.
- AC-9: While a started spec is not merged, `status` and the monitor shall warn when one of its citations changed on the base branch since approval, naming it.
- AC-10: Where `project_inputs` is set in `.stip/config.json`, the system shall lock exactly the listed paths instead of the default list.

## Builders' latitude

- **Decide alone**:
  - function names and layout inside `scripts/stip.py` and `scripts/stip_tui.py`;
  - prompt wording;
  - how anchors treat rare characters;
  - caching the reads from the base branch. The monitor refreshes every second, so one read per base commit is the expected cost.
- **Park**:
  - a new dependency;
  - any change to how the contract itself is locked;
  - a change to an existing command's arguments.

## Risks and rollback

- **Specs that cite nothing** behave as today, except for the lock.
- **A builder that used to edit `AGENTS.md` or `CLAUDE.md`** now sees the edit undone and loses an attempt. That is the intent, and AC-4 rejects specs that list those files.
- **Rollback**: revert the merge. Older engines ignore the extra `inputs` key in states.

## Spec data

- Depends on: nothing.
- Builds in parallel with: `define-reads-inputs`. They share no files.
- Owns: `scripts/stip.py`, `scripts/stip_tui.py` and their generated copies under `skills/stip-*/scripts/`, plus `docs/stip3.md`.
- Locked acceptance tests: `tests/test_stip3_inputs.py`, plus the `inputs` action of `tests/fixtures/stip3_fake_agent.py`.
- Risk: medium. It touches the lock, which the other guarantees rely on.
- Try it in the lab:
  1. Normal: commit a `DESIGN.md` with a "Search results" screen on `dev`, cite `DESIGN.md#search-results` in a spec, and approve it. `status` lists the spec, and the builder's `prompt.md` holds the section.
  2. Changed: edit that section on `dev`. `run --dry-run` and `status` name `DESIGN.md#search-results` and say to approve again.
  3. Untouched: edit another section. The spec still starts.
  4. Failure: cite `DESIGN.md#nope`. `approve` is refused and names the citation.
