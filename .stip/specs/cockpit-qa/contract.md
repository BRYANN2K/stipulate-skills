# cockpit-qa: show each spec's QA results in the cockpit

## Why
qa-run gives each spec with `qa` in its spec.json a list of QA results in `status --json`: the recipe, its state (`passed`, `failed`, `unavailable`, `error`), the counts and the reason. The tech lead decides on the PR screen, and Bryan wants the engine's evidence there, not in the PR body. Today the cockpit shows none of it. Merging from the cockpit also hits the engine's refusal when a QA recipe failed, with no prompt for the reason. The result is a surprise at the last step.

## Scope
- The cockpit reads `qa` from each spec of `status --json`: a list of `{"recipe", "state", "passed", "failed", "blocked", "runs", "report", "reason"}`. An absent or empty `qa` means no QA.
- On the PR screen, the EVIDENCE block gains one line per QA recipe after the docs:
  - `<sign> QA <recipe> <state>`, then ` · <p> passed · <f> failed · <b> blocked` for `passed` and `failed`;
  - then ` · <reason>` when there is a reason;
  - the sign is `✓` in `green` for passed, `✗` in `red` for failed, and `·` in `dim` for unavailable or error.
  - A spec with QA but no evidence shows the EVIDENCE block with its QA lines only.
- Lines wrap inside the column like the other evidence lines.
- `m` (merge) on a spec with a recipe in state `failed` asks for a reason first, even when every try scenario is ok. The prompt names the failed recipes: `QA failed: <recipe>[, <recipe>]. Why merge <id> anyway? It stays in its history.`. Enter runs `accept <id> --reason <text>`. When try scenarios are also not ok, one prompt is enough and names both.
- The PR screen's help line for EVIDENCE mentions the QA lines.
- DESIGN.md#pr-checklist (written by the tech lead before the build) describes the QA lines and the merge prompt; the cockpit follows it.

## Out of scope
- Opening the QA report from the cockpit.
- Showing QA on the home screen or in NEEDS YOU.
- Running QA from the cockpit (`stip.py qa <id>` stays a command).
- Promotion QA.

## Acceptance criteria (EARS)
- AC-1: When a spec's `qa` has a passed recipe, the PR screen's EVIDENCE block shall show `✓ QA qa/scenarios passed · 3 passed · 0 failed · 1 blocked` after the docs.
- AC-2: When a recipe failed, the line shall start with `✗` and show its counts. When a recipe is unavailable or in error, the line shall start with `·` and show its reason.
- AC-3: When a spec has `qa` but no evidence, the PR screen shall show an EVIDENCE block with its QA lines.
- AC-4: When the human presses `m` on a spec with a failed QA recipe and every try scenario ok, the cockpit shall ask for a reason naming the recipe, then run `accept <id> --reason <text>`. A spec whose QA passed and whose scenarios are all ok shall merge at once with `accept <id>`.
- AC-5: When a spec has no `qa` (an older engine), the EVIDENCE block shall be as today.
- AC-6: When a reader opens DESIGN.md, the PR checklist section shall describe the QA lines and the merge prompt.

## Builders' latitude
- Decide alone: internal names, the Go types, the wrapping code, Go unit tests next to the code.
- Park: any change to the engine, to the other evidence lines, or to an acceptance test.

## Risks and rollback
- A long reason can crowd the column: it wraps like a long command.
- Rollback: revert the merge; the engine is unchanged.
