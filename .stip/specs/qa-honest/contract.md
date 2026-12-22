# qa-honest: give no verdict on a QA that checked nothing

## Why
The first real promotion QA (`promote staging --qa` on a lab repository, 2026-12-21) wrote `qa/scenarios | passed` on the promotion pull request. burner's own report said the opposite: "No scenarios were found, so nothing was played". Stip reads "no failure" as "passed". The same happens when every scenario is blocked, and when `qa/a11y` gets notes it cannot read and reports five zeros. The tech lead merges to staging on that line, so a green on nothing is worse than a red.

The promotion also had nothing to play: nobody hands it the scenarios of the specs it promotes. And its body shows report paths of the tech lead's machine, on what can be a public repository.

## Scope
- A QA run has a verdict only when it checked something. When its report.json says it checked nothing, its state is `error`, never `passed`:
  - it counts scenarios (`metrics.scenarios_passed`, `scenarios_failed` or `scenarios_blocked` is there), and none passed and none failed: the reason holds `no scenario was played`, then ` (<n> blocked)` when some were blocked;
  - it has other numbers in `metrics` (`cost_usd` apart), all of them 0, and no finding: the reason holds `burner reports nothing checked`.
- A report without such numbers keeps today's rule, and so does a run that played at least one scenario: 2 passed and 1 blocked is `passed`, with its counts.
- The rule is the same for a spec's QA, `qa <id>` and `promote <target> --qa`. This `error` is like the others: it keeps the counts and the report, is not run again, does not block, and `qa <id>` exits 1.
- The promotion QA plays what it promotes. `promote <target> --qa` writes `.stip/state/promotions/<target>/try.json`, `{"command": <qa_promote.command>, "scenarios": [...], "pages": [...]}`, and gives it to each `qa/` recipe as one more `--prompt-file`, after PRODUCT.md and DESIGN.md:
  - `scenarios`: those of every promoted spec whose `try` has a `port` (a web app) in its spec.json at the promoted commit, in the order of the table, each one starting with its spec: `<id>: <scenario>`;
  - `pages`: `qa_promote.pages` when it is set, else the `try.pages` of those specs, each page once, else `["/"]`.
  - With no scenario and no page set anywhere, there is no such file: the recipes get what they get today. A `ux/` recipe never gets it.
- `pages`, for `qa/a11y`: a new optional list of paths starting with `/`, in a spec's `try` and in `qa_promote`. A spec's QA hands it to its recipes in the try block it already writes; without it, the block says `["/"]`.
- A `pages` that is not a list of paths starting with `/` is refused where `qa` and `qa_promote` already are: `approve` for a spec with `qa`, `promote --qa` before anything runs.
- In a pull request body, a report's path is relative to the repository. The state and `--json` keep the path burner gave.
- docs/stip3.md explains when a QA has no verdict, `pages`, and what the promotion QA plays. skills/stip-define/SKILL.md tells the define agent to set `try.pages` with `qa/a11y`.

## Out of scope
- The recipes of sbx-burner: they already report these counts.
- Blocking a merge on a QA without a verdict.
- Showing in the cockpit how much a QA checked.

## Acceptance criteria (EARS)
- AC-1: When a QA run counts scenarios and none passed and none failed, its state shall be `error` with a reason that holds `no scenario was played`, and ` (<n> blocked)` when some were blocked; the spec shall still open its PR, and `qa <id>` shall exit 1.
- AC-2: When the numbers of a QA report other than `cost_usd` are all 0 and it has no finding, its state shall be `error` with a reason that holds `burner reports nothing checked`; with one of them over 0, or without any, it shall be `passed`.
- AC-3: When `promote <target> --qa` promotes specs with a web try, each `qa/` recipe shall get a `--prompt-file` whose JSON holds their scenarios, each starting with `<id>: `, in the order of the table, and a `ux/` recipe shall not get it.
- AC-4: When no promoted spec has a web try and no page is set, the recipes of `promote --qa` shall get the same files as today.
- AC-5: When a spec's `try` or `qa_promote` has `pages`, the JSON given to its `qa/` recipes shall hold them as `pages`; without them, `pages` shall be the pages of the promoted specs, each once, else `["/"]`.
- AC-6: If `pages` is not a list of paths starting with `/`, then `approve` (a spec with `qa`) and `promote --qa` shall exit 1 with a message that names `pages`, and `promote --qa` shall call no burner.
- AC-7: The promotion body shall give each report's path relative to the repository and hold no absolute path of the machine.
- AC-8: When a reader opens docs/stip3.md and skills/stip-define/SKILL.md, they shall find `pages` and, in docs/stip3.md, that a QA that checked nothing has no verdict.

## How it is tested
- AC-1: nothing was played
  1. A spec with `qa`, and a fake burner whose report counts 0 scenarios; run, then `qa <id>`.
  → `error`, `no scenario was played`, the PR is open, one burner run; `qa <id>` exits 1.
  2. The same with 3 blocked scenarios.
  → `error`, `(3 blocked)`, and 3 in the counts.
- AC-2: nothing was checked
  1. `qa/a11y` reports five zeros and a cost.
  → `error`, `burner reports nothing checked`.
  2. The same report with one page checked; then a report without metrics.
  → `passed`, twice.
- AC-3: the promotion plays the scenarios
  1. Merge two specs with a web try and one without; `promote staging --qa --dry-run` with `qa/scenarios` and `ux/persona-walkthrough`, and a PRODUCT.md.
  → `qa/scenarios` gets PRODUCT.md and the JSON with the scenarios of the two web specs, each with its id; `ux/persona-walkthrough` gets PRODUCT.md alone.
- AC-4: nothing to add
  1. The same promotion with one spec without a web try.
  → Each recipe gets PRODUCT.md alone.
- AC-5: the pages
  1. A spec with `qa/a11y` and `try.pages`, and one without.
  → The JSON holds the pages, then `["/"]`.
  2. `promote --qa` with `qa_promote.pages`, then without it, then with no page anywhere.
  → Those pages; the pages of the promoted specs, each once; `["/"]`.
- AC-6: bad pages
  1. `approve` with `try.pages` = `["stats"]`, then `promote --qa` with `qa_promote.pages` = `"/"`.
  → Exit 1 twice, `pages` in the message, no burner run.
- AC-7: no path of the machine
  1. `promote staging --qa --dry-run`.
  → The body has `.stip/state/promotions/staging/runs/…/report.md`, and not the folder of the repository.
- AC-8: the docs
  1. Read docs/stip3.md and skills/stip-define/SKILL.md.
  → `pages` in both, and what a QA without a verdict is.

## Builders' latitude
- Decide alone: function names, the exact wording around the quoted parts, where the rule lives, unit tests under `tests/`.
- Park: a new QA state, any change to what blocks a merge, any change to an accepted test.

## Risks and rollback
- A future recipe that reports only counts of problems would show `error` when it finds none. It then has to report how much it checked: the docs say so.
- More scenarios at promotion mean a longer and dearer run: it only runs with `--qa`.
- Rollback: revert the merge commit.
