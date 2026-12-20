# cockpit-pr-evidence: show the engine's evidence on the PR screen

## Why
The engine's PRs on GitHub now hold only a public description (spec pr-conventional), so the engine's notes are read in the cockpit. The PR screen already shows the criteria, the CI, the review's findings and the builder's decisions with their why. It does not show the evidence: the commit the engine tested, the commands it ran with their exit codes, and the docs it checked. It also leaves out the reviewer's note. Without them, the tech lead has to open `.stip/state/<id>/notes.md` to know what the engine actually ran.

## Scope
- The PR screen's left column shows `EVIDENCE` between `PROVEN BY THE ENGINE` and `CI`, from the spec's `evidence` in `status --json`. It gives the commit, one line per command with its exit code, `· no check` when there is no check, and each doc as `✓` or `✗ missing`.
- `REVIEW` ends with the reviewer's note when there is one.
- `WHAT THE BUILDER DECIDED` keeps each decision with its why under it.
- A spec without `evidence` (an older engine) shows no `EVIDENCE` block.
- The PR screen's help and `packages/cockpit/README.md` name the block.

## Out of scope
- The engine's `evidence` and `notes.md` (spec pr-conventional).
- Opening notes.md from the cockpit.
- The home screen.

## Acceptance criteria (EARS)
- AC-1: When the PR screen shows a spec with `evidence`, the left column shall show `EVIDENCE` with `on <the first 10 characters of head>`, after `PROVEN BY THE ENGINE` and before `REVIEW`. It shall then show a line `✓ <acceptance cmd> → exit 0`, or `✗` when the code is not 0, the same line for `check`, or `· no check` when `check` is null, and then each doc as `✓ <path>` or `✗ <path> missing`.
- AC-2: When the spec's review has a note, the system shall show it in `REVIEW`, after the findings.
- AC-3: If the spec has no `evidence`, then the PR screen shall show no `EVIDENCE` section and still show `PROVEN BY THE ENGINE`, `CI` and `REVIEW`.
- AC-4: When the spec has decisions, `WHAT THE BUILDER DECIDED` shall show each decision with its why.
- AC-5: When the human presses `h` on the PR screen, the help shall explain `EVIDENCE`; and `packages/cockpit/README.md` shall name `EVIDENCE` and `notes.md`.

## How it is tested
- AC-1: The evidence block
  1. A fake engine whose spec in PR has evidence: a head commit, an acceptance command with exit 0, a check with exit 2, one doc present and one missing.
  2. Open the PR screen.
  → EVIDENCE shows "on" and the commit's first 10 characters, the acceptance line with ✓ and exit 0, the check line with ✗ and exit 2, "✓ docs/stip3.md" and "✗ README.md missing", between PROVEN BY THE ENGINE and REVIEW.
- AC-1: A spec with no check
  1. The same spec with check set to null.
  → The block shows "· no check".
- AC-2: The reviewer's note
  1. A review with the note "two nits left as they are".
  → REVIEW shows the note.
- AC-3: An older engine
  1. A spec without evidence.
  → No EVIDENCE; PROVEN BY THE ENGINE and REVIEW still show.
- AC-4: Decisions keep their why
  1. A spec with one decision and its why.
  → Both show under WHAT THE BUILDER DECIDED.
- AC-5: The help and the README
  1. Open the PR screen, press h; read the README.
  → The help names EVIDENCE; the README names EVIDENCE and notes.md.

## Builders' latitude
- Decide alone: wrapping of long commands, the exact help wording, internal structure inside the owned files.
- Park: a new key, a change to another screen, a change to the engine.

## Risks and rollback
- A long command wraps over several lines and pushes the rest of the left column down; the left column already scrolls.
- Rollback: revert the merge.
