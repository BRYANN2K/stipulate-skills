# cockpit-ci: The cockpit shows each PR's CI and the red ones that need you

## Why
The tech lead watches the project from the cockpit's home, and it says nothing about a PR's CI: on 2026-12-20, sbx-burner PR #32 showed "proven" while its required `commitlint` check was red on GitHub. Spec `ci-fix` makes the engine follow the CI and publish it in `status --json` (`ci` on each spec, a `needs_you` item of kind `ci` when a red CI waits for the human). The cockpit has no logic of its own, so it must show what the engine publishes: green, pending or red, which checks failed, how many reruns and fixes it took, and the red ones that need the tech lead.

## Scope
- **The CI row.** In the home's detail panel, a spec whose `ci.state` is not `none` gets a row labelled `CI`, after the `PR` row:
  - `pass`: `✓`, the count of required checks passing (`2/2`), and each failing optional check by name, marked `optional`.
  - `pending`: the word `pending` and the count of required checks done (`1/2`).
  - `fail`: `✗`, the names of the required checks that failed (never a passing one), and the reruns and fixes so far (`rerun 1`, `fix 1`).
  A spec with `ci.state` `none` (or without `ci`) gets no CI row, and the screen says nothing about CI.
- **Needs you.** The header's "needs you" line counts the `ci` items as "red CI" ("1 red CI", "2 red CIs"). In the SPEC column, a `ci` item is marked `✗` with the label `CI red`.
- **Model.** The cockpit reads `ci` from `status --json` (`state`, `checks` with `name`, `bucket`, `required`, `link`, `reruns`, `fixes`), with `schema_version` 1 unchanged.
- **Docs.** The cockpit section of `docs/stip3.md` says that the detail shows the PR's CI, and that a red CI the engine could not fix shows in "needs you" as a red CI.
- Symbols: text only (`✓ ✗ ·`), no emoji, as everywhere in the cockpit.

## Out of scope
- The PR screen: it shows nothing new.
- A key that sends a PR back for a CI fix: the engine fixes on its own within the budget (spec `ci-fix`).
- Opening a check's log from the cockpit.
- The curses monitor (`stip.py tui`).

## Acceptance criteria (EARS)
- AC-1: When the selected spec's CI is red, the home's detail shall show a `CI` row with `✗`, the failed required checks by name, and the fixes so far, and shall not list a passing check as failed.
- AC-2: When the selected spec's CI is green, the `CI` row shall show `✓` and the count of required checks passing.
- AC-3: When an optional check fails on a green CI, the `CI` row shall name it and mark it `optional`.
- AC-4: While the selected spec's CI is pending, the `CI` row shall say `pending` with the count of required checks done.
- AC-5: When a spec has no CI (`ci.state` `none`), the home shall show no CI row and no mention of CI.
- AC-6: When `needs_you` holds items of kind `ci`, the header shall count them as "red CI" ("1 red CI", "2 red CIs"), and the SPEC column shall mark each of those specs `CI red`.
- AC-7: When a reader opens the cockpit section of `docs/stip3.md`, it shall describe the CI row and the red CI in "needs you".

## Builders' latitude
- Decide alone: the exact layout of the CI row beyond the words and counts above, the colours (red for `✗`, green or dim for `✓`, amber for pending), how long check lists are shortened, Go unit tests in `packages/cockpit`.
- Park: any change to the engine or to `status --json`, any new key or screen, any change to an acceptance test.

## Risks and rollback
- A long list of failed checks overflows the detail: the builders shorten it, the names stay readable.
- The engine's `ci` field is missing on an older engine: the cockpit shows no CI row, as for `none`.
- Rollback: revert the merge.
