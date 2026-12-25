# criteria-view: show the criteria check in the cockpit

## Why
With `criteria-check`, a spec can be held back because a criterion is not held. The cockpit shows it as any parked question, in one block of text, and only `a` answers it. The tech lead decides in the cockpit in the morning: they need the verdicts at a glance, and one key for each way out.

## Scope
Everything comes from `criteria_check` in `status --json`.
- The PR screen gets a block `CRITERIA CHECK`, before `PROVEN BY THE ENGINE`, with `on <commit>` (first 10 characters). One line per criterion: its sign, its id and its verdict, then ` · “<quote>”` when there is one. The sign is `✓` for held, `✗` for not held, `?` for unclear and not proven. Under a criterion that is not held: its readings and its evidence. Then the notes. For red tests, the block shows the reason. For a pull request opened anyway, it shows the reason given.
- A held spec says `held back: no pull request` in the header of the PR screen and `held back` in the home's detail, not `parked`. The question block of a builder is not shown for refused criteria: the new block says the same.
- Keys of the PR screen on a held spec, each asking for one line of text, with `esc` to cancel:
  - `a` answers, as today: `answer <id> "<text>"`;
  - `s`, fine as it is: `answer <id> "<text>" --as-is`. It does nothing when the tests are red;
  - `o`, open the pull request anyway: `open <id> "<text>"`. On any other spec `o` still opens it on GitHub.
  - The key bar shows the ones that apply.
- `m` on a pull request whose criteria are not all held asks for a reason and names them, as it does for a failed QA. It does not ask when the pull request was opened anyway: the tech lead already said why.
- `label` in `status --json` is `held` for a held spec, so the simple monitor shows it.
- The help of the PR screen and packages/cockpit/README.md explain the block and the keys.

## Out of scope
- DESIGN.md: a project input, which no builder may change. Alt updates it after the merge.
- The Live and Spec screens, and the counts of the home's header.
- Any rule: the engine decides, the cockpit shows.

## Acceptance criteria (EARS)
- AC-1: When a spec has a criteria check, the PR screen shall show each criterion with its sign and verdict, the quote, readings and evidence of each one that is not held, the checked commit and the notes.
- AC-2: While a spec is held back, the cockpit shall say `held back` on the home and `held back: no pull request` on the PR screen; for red tests the block shall show the reason.
- AC-3: When the tech lead presses `o` on a held spec and types a reason, the cockpit shall run `open <id> "<reason>"`; without a text, or after `esc`, it shall run nothing.
- AC-4: When the tech lead presses `s` on a spec held back by its criteria and types why, the cockpit shall run `answer` with `--as-is`; if the tests are red, then it shall not.
- AC-5: When the tech lead presses `m` on a pull request whose criteria are not all held, the cockpit shall name them and ask for a reason before `accept`.
- AC-6: When a pull request was opened anyway, the block shall show the reason, and `m` shall not ask for another one.
- AC-7: If a spec has no criteria check, then the PR screen and the key `o` shall be as today.
- AC-8: When the tech lead opens the help or the cockpit's README, they shall find the held spec and its keys.
- AC-9: While a spec is held back, `status --json` shall give it the label `held`, and the simple monitor shall show it.

## How it is tested
The cockpit is built once and replays keys on a fixed `status --json`; a fake engine records the commands it gets.
- AC-1: the verdicts
  1. Open the PR screen of a spec with one criterion of each verdict and a note.
  → The commit, `✓ AC-1 held`, `✗ AC-2 not held · “exit 2”` with its evidence, `? AC-3 unclear` with both readings, `? AC-4 not proven` with what it needs, the note.
- AC-2: held back
  1. Open the home and the PR screen of a held spec, then one held for red tests.
  → The words above, no `the builder parked`, and the reason of the red tests.
- AC-3: open anyway
  1. Press `o`, type a reason, `enter`; then without a text, and with `esc`.
  → `open alpha "<reason>"` once; nothing the other times.
- AC-4: fine as it is
  1. Press `s`, type why, `enter`; press `a` and answer; press `s` with red tests.
  → `answer` with `--as-is`; `answer` without it; no `--as-is`. The key bar shows `answer` and `open anyway`.
- AC-5: merge after a CI fix that broke a criterion
  1. Press `m`, then type a reason.
  → No command and AC-2 named; then `accept alpha --reason "<reason>"`.
- AC-6: opened anyway
  1. Open its PR screen, press `m`.
  → The reason is shown; `accept alpha` at once.
- AC-7: without a check
  1. Open a spec without the field and one with `null`; press `o` on a spec a builder parked.
  → No block; the builder's question as today; no `open` command.
- AC-8: help
  1. Press `h` on the PR screen; read the README.
  → `open the PR anyway` and `held back`.
- AC-9: the engine's label
  1. Two parked specs, one of them held back: read `status --json` and `cockpit --simple --once`.
  → `held` for that one only, and on its line in the monitor.

## Builders' latitude
- Decide alone: colours within DESIGN.md, wrapping, the wording of the prompts, names in the code, Go unit tests.
- Park: a new screen, a new key on the home, a change to DESIGN.md, a new field in `status --json`, any change to a locked acceptance test.

## Risks and rollback
- `o` means two things: on a held spec there is no pull request to open on GitHub, so it asks for a reason first and `esc` cancels.
- Rollback: revert the merge. The engine's commands still settle a held spec.
