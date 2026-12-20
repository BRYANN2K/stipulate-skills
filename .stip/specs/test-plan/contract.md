# test-plan: Contracts say how each criterion is tested, and status --json shows it

## Why
A contract's acceptance criteria are EARS sentences, and the tests that prove them are code. To approve a contract, the tech lead has to read the code of the tests to know what they really check. In the Diazo review of the cockpit (2026-12-20), Bryan asked for the screen that shows a contract beside its tests in plain words: each criterion with a short title, the steps of its test and the results it expects. The cockpit can only show that if the contract says it and `status --json` gives it.

## Scope
- A new contract section, `## How it is tested`: one entry per criterion, written by stip-define, in this form:

  ```
  ## How it is tested
  - AC-1: <a short title>
    1. <a step>
    2. <a step>
    → <an expected result>
  ```

- `status --json` adds to each criterion, on specs and on drafts, `title`, `steps`, `expect` and `tests` (the acceptance tests named after it).
- `stip.py new` writes the section in the template; `draft-test` names the criteria that have no entry.
- The stip-define skill tells how to write the section; `docs/stip3.md` documents the fields.

## Out of scope
- The cockpit's screen (spec cockpit-contract-v2).
- Refusing an approval for a missing entry: the cockpit shows `no steps written` instead.
- Checking that the steps match the code of the tests.

## Acceptance criteria (EARS)
- AC-1: When a contract has a `## How it is tested` section, the system shall show on each criterion of `status --json`, for specs and for drafts, `title` (the text after `AC-n:` in the section), `steps` (the numbered lines, in order, without their numbers) and `expect` (the `→` lines, in order, without the arrow).
- AC-2: When a step or an expected result goes on over indented lines, the system shall join them into one string with single spaces.
- AC-3: If a criterion has no entry in the section, or the contract has no section, then the system shall show `title` as `""`, `steps` and `expect` as `[]`, and keep `id`, `text` and the other fields unchanged; an entry in the section never adds a criterion that the acceptance criteria do not list.
- AC-4: When a spec's tests folder holds tests named after a criterion (`test_ac13_...`, `TestAC13...` or a name starting with `AC-13`), the system shall list their names on that criterion as `tests`, for drafts and for specs.
- AC-5: When `stip.py new` creates a draft, its `contract.md` shall hold a `## How it is tested` section with one example entry, and `draft-test` shall print one line for each criterion without an entry, such as `AC-2 has no entry in How it is tested`.
- AC-6: When a reader opens `skills/stip-define/SKILL.md`, it shall tell to write one `How it is tested` entry per criterion (a title, the steps, the expected results); and `docs/stip3.md`, section `## For tools and bots`, shall document `title`, `steps`, `expect` and `tests`.

## How it is tested
- AC-1: status --json shows each criterion's title, steps and expected results
  1. A throwaway repository with a draft whose section has two entries, AC-1 with two steps and one result, AC-2 with one step and two results.
  2. Read status --json before approving it, then after.
  → The draft's criteria, then the spec's, carry the titles, the steps without numbers and the results without arrows.
- AC-2: A wrapped line is joined
  1. A step written over two indented lines.
  → The step is one string, the two parts joined by one space.
- AC-3: A missing entry is empty, never invented
  1. A contract whose section covers AC-1 only, and names an AC-9 the criteria do not list.
  → AC-2 has an empty title, steps and results; there is no AC-9; a contract with no section shows empty fields too.
- AC-4: The tests named after a criterion are listed
  1. A draft whose tests folder holds test_ac1_returns_42, test_ac2_rejects_nothing and a helper.
  → AC-1 lists test_ac1_returns_42, AC-2 lists test_ac2_rejects_nothing, the helper is on none.
- AC-5: The template has the section, draft-test names the gaps
  1. stip.py new, then a contract with two criteria and an entry for AC-1 only, then draft-test.
  → The new contract has the section; draft-test prints that AC-2 has no entry.
- AC-6: The skill and the docs explain it
  → SKILL.md and the docs section name the section and the four fields.

## Builders' latitude
- Decide alone: the parser's structure, the exact wording of the template's example, where the docs paragraph goes in its section.
- Park: a change to how criteria are read from the acceptance criteria list, any field renamed or removed in `status --json`.

## Risks and rollback
- A contract whose section is badly indented: the parser takes what it can read and leaves the rest empty, never failing the status.
- Rollback: revert the merge; contracts keep the section as plain text and nothing reads it.
