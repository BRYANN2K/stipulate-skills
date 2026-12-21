# cockpit-pr-v2: The cockpit PR screen holds the try checklist and merges with all ok or a reason

## Why
The PR screen lists the try scenarios as plain text and only knows whether a try ran. The tech lead checks one scenario, merges, and nothing records what was seen. In the Diazo review (2026-12-20), Bryan chose a checklist on the PR screen: each scenario ticked ok, or failed with a note, one key each, and a merge that needs every scenario ok or a reason. The engine spec try-checklist records the marks and enforces the rule; this spec puts the checklist on the screen.

## Scope
- The PR screen's right column becomes `TRY IT`: one item per `try.checks` entry, a cursor, `enter` runs the try, `space` marks ok, `x` marks failed with a note.
- `m` merges when every scenario is ok, asks for a reason otherwise (from the PR screen and from the home), and merges at once when there is no scenario.
- `r` sends the PR back with a reason; the engine adds the failed scenarios.
- The crumb shows the PR, its size, the tries, the cost and the tokens; the left column's criteria show their titles under `PROVEN BY THE ENGINE`.
- `h` opens this screen's help. `packages/cockpit/README.md` documents the checklist.

## Out of scope
- The engine's marks and rule (spec try-checklist).
- Running a scenario by itself, or recording a try's output.
- The home's try row (spec cockpit-home-v2).

## Acceptance criteria (EARS)
- AC-1: When the human opens a PR, the right column shall be titled `TRY IT` with `<k>/<n> ok` and `<f> failed`, and show each scenario of `try.checks` with `✓` when ok, `·` when untried and `✗` with `you: <note>` when failed; the selected scenario shall show the try command as `$ <command>`; a spec without scenarios shall show `No try scenario to check.`
- AC-2: When the human presses `space`, the cockpit shall run `stip.py try <id> --ok <n>` for the selected scenario; `x` shall ask for a note and run `stip.py try <id> --failed <n> --note "<note>"`; `↑`/`↓` shall move between scenarios; `esc` shall cancel the note without a command.
- AC-3: When the human presses `enter` on the checklist, the cockpit shall run `stip.py try <id> --run`.
- AC-4: When the human presses `m`, on the PR screen or on the home, the cockpit shall run `stip.py accept <id>` if every scenario is ok or there is none; otherwise it shall ask why and run `stip.py accept <id> --reason "<why>"`.
- AC-5: When the human presses `r`, the cockpit shall ask why and run `stip.py reject <id> "<why>"`.
- AC-6: The PR screen's crumb shall show `PR #<n>`, the diff's lines, `try <attempts>/<max>`, the cost and the tokens in and out; its left column shall list the criteria under `PROVEN BY THE ENGINE` with their sign, id and title.
- AC-7: When the human presses `h` on the PR screen, the cockpit shall show its help with a `Keys` section; and `packages/cockpit/README.md` shall document `space`, `x`, `enter` and the merge rule.

## How it is tested
- AC-1: The checklist
  1. A fake engine with a PR whose five scenarios are ok, failed with a note, then untried.
  2. Keys p (open the PR).
  → TRY IT, 1/5 ok, 1 failed; ✓, ✗ with you: and the note, ·; the try command under the selected one. A PR with no scenario says so.
- AC-2: space, x and the arrows
  1. Keys p, space; then p, down, space; then p, down, down, x, broken, enter; then p, x, esc.
  → try alpha --ok 1; --ok 2; --failed 3 --note broken; nothing.
- AC-3: enter runs the try
  1. Keys p, enter.
  → try alpha --run.
- AC-4: m merges with all ok or a reason
  1. All five ok: keys p, m. One untried: keys p, m, checked on staging, enter. No scenario: keys p, m. From the home, one untried: keys m, why, enter.
  → accept alpha; accept alpha --reason "checked on staging"; accept alpha; accept alpha --reason why.
- AC-5: r sends it back
  1. Keys p, r, not ready, enter.
  → reject alpha "not ready".
- AC-6: Crumb and criteria
  → The crumb holds PR #8, 517 lines, try 1/6, $2.56, 612k in, 41k out; PROVEN BY THE ENGINE lists AC-1 with its title.
- AC-7: Help and README
  1. Keys p, h.
  → The screen's help with Keys; the README names space, x and the merge rule.

## Builders' latitude
- Decide alone: the code structure, where the cursor starts, the layout of the left column below the criteria, the help's wording beyond `Keys`.
- Park: merging without the engine's accept, any new engine command, a new dependency.

## Risks and rollback
- An engine older than the try-checklist spec has no `try.checks` and no `--reason`: the checklist shows the scenarios untried, and the engine's error shows on the wait screen if a command is unknown.
- Rollback: revert the merge; the PR screen goes back to today's try kit and merge guard.
