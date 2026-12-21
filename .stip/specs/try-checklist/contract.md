# try-checklist: The tech lead ticks the try scenarios, and accept needs them all ok or a reason

## Why
A spec's try kit lists three to five scenarios to check by hand, but the engine only records that a try ran, not what the tech lead saw. A PR gets merged after one scenario was checked, or after one failed and nobody wrote down why. In the Diazo review of the cockpit (2026-12-20), Bryan chose a checklist: each scenario is ticked ok or failed with a note, and a merge needs every scenario ok, or a reason written down.

## Scope
- `stip.py try <id> --ok <n>` and `try <id> --failed <n> --note "<text>"` mark scenario n of the spec's try kit (numbered from 1, as `try <id>` prints them).
- The marks live in the spec's state and show in `status --json` as `try.checks`, and in `try <id>`.
- `accept` merges only when every scenario is ok; otherwise it needs `--reason "<why>"`, which is kept in the history. `--untried` stays, as the same option.
- `reject` carries the failed scenarios and their notes into the rejection.
- `docs/stip3.md` explains the checklist in `## Trying a PR`.

## Out of scope
- The cockpit's checklist (spec cockpit-pr-v2).
- Running a scenario by itself: `try <id> --run` stays as it is.
- Checks on `promote`.

## Acceptance criteria (EARS)
- AC-1: When the human runs `try <id> --ok <n>`, the system shall mark scenario n ok, and `status --json` shall show on the spec `try.checks`: one item per scenario, in order, with `n`, `scenario`, `state` (`ok`, `failed` or `untried`), `note` and `at`.
- AC-2: When the human runs `try <id> --failed <n> --note "<text>"`, the system shall mark scenario n failed with that note; if `--failed` comes without a note, or n is not a scenario's number, then the system shall exit 1, say why, and record nothing.
- AC-3: If an agent (`STIP_AGENT` set) runs `try --ok` or `try --failed`, then the system shall refuse it and record nothing.
- AC-4: If a scenario of the try kit is not ok when the human runs `accept <id>` without a reason, then the system shall exit 1, name each failed scenario with its note and each untried one, say that `--reason "<why>"` merges anyway, and merge nothing; a spec whose try kit has no scenario merges as before.
- AC-5: When every scenario is ok, `accept <id>` shall merge as before; when `accept <id> --reason "<why>"` runs with scenarios not ok, the system shall merge and record in the history `merged with <k> try checks not ok: <why>`; `--untried "<why>"` shall do the same.
- AC-6: When the human rejects a spec that has failed scenarios, the system shall add each failed scenario and its note to the rejection it records.
- AC-7: When the human runs `try <id>`, each scenario line shall show its mark (`✓`, `✗` with the note, `·` when untried); and `docs/stip3.md`, section `## Trying a PR`, shall explain `--ok`, `--failed`, `try.checks` and `accept --reason`.

## How it is tested
- AC-1: A scenario ticked ok shows in status --json
  1. A throwaway repository with a spec whose try kit has three scenarios, built to a PR.
  2. try alpha --ok 1.
  → try.checks has three items; the first is ok with a time, the two others untried.
- AC-2: A failed scenario keeps its note; a bad mark is refused
  1. try alpha --failed 2 --note "the next event was lost".
  2. try alpha --failed 3 with no note; try alpha --ok 9.
  → Scenario 2 is failed with its note; the two bad marks exit 1 and change nothing.
- AC-3: An agent cannot tick
  1. try alpha --ok 1 with STIP_AGENT set.
  → Refused, exit 1; scenario 1 stays untried.
- AC-4: accept refuses while a scenario is not ok
  1. Scenario 1 ok, 2 failed with a note, 3 untried; then accept alpha.
  2. A second spec with no scenario; accept beta.
  → alpha exits 1, its message names scenario 2 and its note, scenario 3, and --reason, and it stays a PR; beta, with nothing to tick, is merged.
- AC-5: all ok, or a reason, merges
  1. All three scenarios ok, accept alpha.
  2. Another spec with an untried scenario, accept --reason "checked on staging".
  3. A third one, accept --untried "no time".
  → All three are merged; the second and third histories hold the reason.
- AC-6: reject carries the failed scenarios
  1. Scenario 2 failed with a note, then reject alpha "not ready".
  → The recorded rejection holds "not ready", scenario 2's text and its note.
- AC-7: try shows the marks, the docs explain them
  1. One ok, one failed with a note, one untried; then try alpha.
  → The lines show ✓, ✗ with the note, and ·; the docs section names the options and the field.

## Builders' latitude
- Decide alone: where the marks live in the state, the wording of the messages, a mark kept tied to its scenario's text so a changed scenario is untried again.
- Park: a change to what accept does once it merges, anything that runs a scenario automatically.

## Risks and rollback
- The chat's and the cockpit's accept now refuse a PR whose scenarios are not all ok: the message says how to merge with a reason, so nothing is blocked. A spec with no scenario merges as before, which keeps the merged specs' acceptance tests (promote, verify-gate) green.
- Rollback: revert the merge; accept goes back to merging without the checklist and the marks stay unused in the state.
