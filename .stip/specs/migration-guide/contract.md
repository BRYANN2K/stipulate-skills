# migration-guide: Migration guide from Stip 2 to Stip 3

## Why
Projects that use the seven 2.x skills (`.workflow/`, stip-bootstrap to stip-archive) have no documented way into Stip 3. They do not know what replaces which skill, what happens to an active change in `.workflow/changes/`, whether the two can live side by side, or how to back out. Without a guide, an existing user either stays on 2.x or mixes the two by trial and error, and the README keeps promising a guide that does not exist.

## Scope
- A new file `docs/migration-stip3.md`, in English, under 220 lines, written for a developer who knows Stip 2.x. It has exactly these sections, in this order: `## Who should migrate`, `## What maps to what`, `## Step by step`, `## Converting an active change`, `## Running both`, `## Rollback`.
- "What maps to what" is a table with one row per 2.x skill (`stip-bootstrap`, `stip-explore`, `stip-validate`, `stip-apply`, `stip-check`, `stip-docs`, `stip-archive`) and its Stip 3 counterpart (`stip.py init` and the project inputs, `/stip-define` and its pushback rounds, the contract and `approve`, `stip.py run`, the engine's own evidence and review, the docs check, `accept` and `.stip/specs/<id>/`). The builders verify each row against `skills/`, `scripts/stip.py` and `docs/stip3.md`, and correct it where the code says otherwise.
- "Step by step" covers: installing the preview skills, `stip.py init` on an existing repository, the base branch, the acceptance runner and the check, committing the setup, and the first spec.
- "Converting an active change" explains how to turn `.workflow/changes/<id>/` into a draft: `stip.py new`, moving the criteria into EARS lines, writing acceptance tests that fail, `stip.py draft-test`, then the human's `approve`. It says what to do with accepted specs in `.workflow/specs/` (citing them as project inputs when they hold).
- "Running both" states that the 2.x skills are unchanged and that Stip 3 neither reads nor writes `.workflow/`.
- "Rollback" explains how to back out: what to delete (`.stip/`, the added `.gitignore` lines, the deny rules in `.claude/settings.json`), and that `.workflow/` is untouched.
- Every `stip.py <command>` the guide names is a real command of the engine; the guide writes `stip.py` followed by a word only when that word is a command. Every relative link resolves.
- README.md links the guide from the Stip 3 section, and its "Still to build" list no longer lists the migration guide.

## Out of scope
- An automatic migration script.
- Changes to the 2.x skills, to `docs/stip3.md` or to the engine.
- Translations.

## Acceptance criteria (EARS)
- AC-1: When a 2.x user opens `docs/migration-stip3.md`, the system shall present the six sections in order, in under 220 lines.
- AC-2: When the user reads "What maps to what", the system shall show a table row for each of the seven 2.x skills with its Stip 3 counterpart.
- AC-3: When the guide names a `stip.py <command>`, the system shall name only commands that the engine accepts (`python3 scripts/stip.py <command> --help` exits 0).
- AC-4: When the guide links a file of the repository, the link shall resolve.
- AC-5: When the user reads "Converting an active change", the system shall explain `stip.py new`, failing acceptance tests, `stip.py draft-test` and the human's approval.
- AC-6: When the user reads "Running both" and "Rollback", the system shall state that `.workflow/` is neither read nor changed by Stip 3, and list what to delete to back out: `.stip/`, the `.gitignore` lines and the deny rules in `.claude/settings.json`.
- AC-7: When a reader opens README.md, the system shall link `docs/migration-stip3.md`, and the "Still to build" list shall no longer promise a migration guide.

## Builders' latitude
- Decide alone: wording, examples, the order inside a section, the README link's wording and place in the Stip 3 section.
- Park: any claim the code does not support, any change outside `docs/migration-stip3.md` and README.md, any change to an acceptance test.

## Risks and rollback
- The guide drifts from the engine as commands change: AC-3 is checked again by `stip.py verify` once the CI gate exists.
- A wrong mapping misleads users: the builders check each row against the code, and the reviewer reads it.
- Rollback: revert the merge.
