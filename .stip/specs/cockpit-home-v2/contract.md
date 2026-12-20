# cockpit-home-v2: The cockpit home shows tokens, criteria titles, the try state and a help overlay

## Why
In the Diazo review of the cockpit (2026-12-20), Bryan asked to see the tokens in, out and cache next to the cost, a section called acceptance criteria with a readable title per criterion, where the manual try of a PR stands, and a help that explains the screen without leaving it. The engine specs tokens, test-plan and try-checklist add those facts to `status --json`; the home must show them. The other cockpit screens also need a way to be tested from the outside, one frame at a time, after a few keys.

## Scope
- The header's run line ends with the cost, then the tokens of every spec: `$8.94 · tokens 2.41M in 186k out 1.92M cache`.
- The detail of a spec gets a `COST` row (cost, try n/m, time) and a `TOKENS` row, a try row from `try.checks`, and an `ACCEPTANCE CRITERIA` section with each criterion's title.
- `h` opens a help box over the home, as DESIGN.md#help shows; `h` or `esc` closes it. `h` no longer moves left: `←` does.
- `--once --keys <k1,k2,...>` replays keys before printing the frame, and runs to completion each engine command they start.
- Numbers follow DESIGN.md#typography. `packages/cockpit/README.md` documents the new rows, the help and `--keys`.

## Out of scope
- The home's list layout (the VIEW column stays; the grouped list of DESIGN.md#home is a later spec).
- The contract screens (cockpit-contract-v2) and the PR screen's checklist (cockpit-pr-v2).
- Any change to the engine: the cockpit reads `status --json` and runs `stip.py` commands only.

## Acceptance criteria (EARS)
- AC-1: When `status --json` has a top-level `tokens`, the home's header shall show, after the run's cost, `tokens <in> in <out> out <cache> cache` with each number written as DESIGN.md#typography says; if there is no `tokens`, then the home shall show no token figure and work as before.
- AC-2: When the selected spec has a cost, the detail shall show a `COST` row with the cost, `try <attempts>/<max>` and the time spent, and, when the spec has `tokens`, a `TOKENS` row with its in, out and cache tokens.
- AC-3: When the selected spec has criteria, the detail shall show an `ACCEPTANCE CRITERIA` section with one line per criterion: its sign, its id and its `title`, or its `text` when the title is empty.
- AC-4: When the selected spec has try scenarios, the detail shall show a try row from `try.checks`: `not tried 0/<n> checks · p opens the checklist` when none is marked, `✗` and `<k> failed` when one failed, `✓` and `<n>/<n> ok` when all are ok; a spec without scenarios shall have no try row.
- AC-5: When the human presses `h` on the home, the cockpit shall draw a help box over it with the sections `The signs`, `The header` and `Keys`, saying that the cache tokens are read again from the cache; `h` or `esc` shall close it, and `←`/`→` shall still move between the columns.
- AC-6: When the cockpit runs with `--once --keys <list>`, it shall replay the comma-separated keys (key names such as `enter`, `esc`, `tab`, `space`, `up`, `down`, `left`, `right`, `backspace`, or text to type), run to completion each engine command they start, then print the last frame.
- AC-7: When a reader opens `packages/cockpit/README.md`, it shall document the token figures, the try row, the help on `h` and `--keys`.

## How it is tested
- AC-1: The header shows the run's tokens
  1. A fake engine whose status has cost $8.94 and tokens 2,410,000 in, 186,000 out, 1,920,000 cache.
  2. Print one frame of the home, 150 by 44.
  → The run line holds $8.94 then 2.41M in, 186k out, 1.92M cache; a status without tokens shows no token figure.
- AC-2: The detail shows the spec's cost and tokens
  1. A selected PR with $2.56, try 1/6, 28 minutes and tokens 612k in, 41k out, 498k cache.
  → A COST row with $2.56 and try 1/6, a TOKENS row with the three figures.
- AC-3: Criteria show their titles
  1. Three criteria, two with a title, one without.
  → ACCEPTANCE CRITERIA lists AC-1 and AC-2 with their titles and AC-3 with its text.
- AC-4: The try row follows the checklist
  1. The same PR with five untried scenarios, then one failed, then all ok, then none.
  → not tried 0/5 checks · p opens the checklist; then ✗ and 1 failed; then ✓ and 5/5 ok; then no try row.
- AC-5: h opens and closes the help
  1. Keys h; then h,h; then h,esc.
  → The first frame holds The signs, The header, Keys and the cache explanation; the two others hold none of them.
- AC-6: Keys are replayed and their commands run
  1. Two specs; keys right, down (to the spec list, then the next spec).
  2. A PR; keys r, then the text not ready, then enter.
  → The detail shows the second spec; the fake engine was called with reject alpha "not ready".
- AC-7: The README documents it
  → The README names TOKENS, the try row, h for help and --keys.

## Builders' latitude
- Decide alone: the code structure, how `--keys` drives the model, the exact spacing of the rows, the help's wording beyond the three section names.
- Park: removing a key or a view the home has today, any new engine command, a new dependency.

## Risks and rollback
- `h` moved from "left" to help: `←` keeps moving; the help's Keys section says so.
- An engine older than the tokens and try-checklist specs prints no `tokens` or `try.checks`: the rows are left out, nothing breaks.
- Rollback: revert the merge; the home goes back to today's.
