# cockpit-pr-narrow: fit the PR screen in a narrow terminal

## Why
The PR screen always draws two columns, and the right one keeps at least 38 cells. In a terminal under 100 columns, the left column has about 36 cells left. The criteria, the evidence and the review's findings then wrap a few words per line, and the screen is hard to read. The review of cockpit-pr-v2 found it (2026-12-20). The review of cockpit-pr-evidence found a second gap: a review with a note but no verdict shows `not reviewed yet` and drops the note.

## Scope
- Under 100 columns, the PR screen shows one column: `TRY IT` and `DECIDE` first, then the left column's sections. `pgup`/`pgdn` scroll it, and `↑↓`, `space`, `x`, `enter`, `m` and `r` work as on the wide screen.
- `REVIEW` shows the reviewer's note even when the review has no verdict.
- From 100 columns up, the screen stays as it is.

## Out of scope
- The other screens.
- The home's list (spec cockpit-home-groups).

## Acceptance criteria (EARS)
- AC-1: While the terminal is narrower than 100 columns, the PR screen shall show one column, with `TRY IT` above `PROVEN BY THE ENGINE`, and each criterion's title on the same line as its id.
- AC-2: While the PR screen shows one column, `space`, `x` with a note, and `m` shall run the same engine commands as on the wide screen.
- AC-3: When the spec's review has a note and no verdict, `REVIEW` shall show the note.
- AC-4: While the terminal is 100 columns or wider, `TRY IT` and `PROVEN BY THE ENGINE` shall stay side by side, on the same line.

## How it is tested
- AC-1: One column under 100 columns
  1. A fake engine with a spec in PR, five try scenarios and two criteria; open the PR screen at 80 columns.
  → TRY IT comes on a line above PROVEN BY THE ENGINE; "AC-1" and its whole title share a line.
- AC-2: The keys work in one column
  1. At 80 columns: p, space; then p, down, x, a note, enter; then p, m with every scenario ok.
  → The engine gets try alpha --ok 1, try alpha --failed 2 --note with the note, and accept alpha.
- AC-3: A note without a verdict
  1. A review with no verdict and the note "the reviewer timed out".
  → REVIEW shows the note.
- AC-4: Two columns from 100 columns
  1. Open the PR screen at 150 columns.
  → TRY IT and PROVEN BY THE ENGINE are on the same line.

## Builders' latitude
- Decide alone: the exact breakpoint handling at 100, how the one column is scrolled, internal structure inside the owned files.
- Park: a new key, a change to another screen, a change to the engine.

## Risks and rollback
- A long checklist pushes the engine's sections below the fold in one column; `pgdn` reaches them.
- Rollback: revert the merge.
