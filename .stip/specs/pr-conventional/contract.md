# pr-conventional: open conventional PRs and keep the engine's notes private

## Why
The engine's PRs do not follow the conventions developers expect. The title is `<spec id>: <long sentence>`, not a Conventional Commits title. The body is the engine's own notes: evidence, decisions, review, cost and the whole contract. The merge lands on the base as `Merge pull request #N from <branch>`. A reviewer who does not use Stip cannot tell from the PR what changes, why, or how to test it, and the history on the base says nothing. The tech lead chose (2026-12-20) the usual format: a `type(scope): summary` title, a body with Why, What changes, How to test and Risk, and a conventional merge subject. The engine's notes stay private, in the state and in the cockpit.

## Scope
- The PR title is `<type>(<scope>): <title>`, with `!` before the colon when the spec has a breaking change. `type`, `scope` and `breaking` are new fields of spec.json.
- The PR body, and the local PR.md, holds Why, What changes, Breaking change (only when there is one), How to test and Risk, taken from the contract and the spec, then a footer that links the spec and the PR it is stacked on.
- The engine's notes (evidence, decisions with their why, fresh review, try kit, cost and contract) go to `.stip/state/<id>/notes.md`. `status --json` gives the spec's `notes_path` and its last `evidence`.
- `accept` merges with a conventional subject: `<PR title> (#N)` on GitHub, the PR title for a local merge.
- `new` writes `type`, `scope` and `breaking`. `approve` refuses an unknown type, a bad scope, or a PR title over 72 characters.
- `.github/pull_request_template.md` gives the same sections to PRs written by hand.
- `docs/stip3.md` explains it in a new section `## The PR`, and `skills/stip-define/SKILL.md` tells the spec author to set `type`, `scope` and a short imperative title.

## Out of scope
- The cockpit's evidence block (spec cockpit-pr-evidence).
- The promotion PR of `promote` keeps its title and body.
- A CI check that lints PR titles.
- The commits the builders make on the spec's branch.

## Acceptance criteria (EARS)
- AC-1: When the engine opens a PR for a spec, the system shall title it `<type>(<scope>): <title>` from spec.json, with `type` `feat` when absent, `scope` the spec id when absent or empty, `!` before the colon when `breaking` is not empty, and no `[NOT PROVEN]` prefix.
- AC-2: When the engine opens a PR, the body shall hold, in this order, `## Why` (the contract's Why), `## What changes` (the contract's Scope), `## Breaking change` (spec.json's `breaking`, only when it is not empty), `## How to test` (the try kit's command and its numbered scenarios, then the acceptance command), `## Risk` (spec.json's `risk` and the contract's Risks and rollback), then a footer with `Spec: .stip/specs/<id>/contract.md`, and `Stacked on #<n>` when the base is the branch of another spec's PR; a contract section that is missing shall be left out; and the body shall not hold `## Evidence`, `## Decisions made without you`, `## Fresh review`, `## Cost` or `## Contract`.
- AC-3: If the spec is not proven, then the body shall start with `> **NOT PROVEN**:` and the reason, and the title shall stay as AC-1 says.
- AC-4: When the engine opens a PR, it shall write the notes the body used to hold (evidence, decisions with their why, fresh review, try kit, cost and contract) to `.stip/state/<id>/notes.md`, and `status --json` shall show on the spec `notes_path` and `evidence`: `head`, `acceptance` (`cmd`, `code`), `check` (`cmd`, `code`, or null when there is no check) and `docs` (a list of `path` and `ok`).
- AC-5: When the human accepts a spec whose PR is on GitHub with the `merge` or `squash` method, the system shall call `gh pr merge` with `--subject "<PR title> (#<n>)"` and `--body` the contract's Why; with `rebase` it shall pass neither; for a local PR, the merge commit's subject shall be the PR title.
- AC-6: When the human runs `new`, spec.json shall hold `"type": "feat"`, `"scope": ""` and `"breaking": ""`; if `type` is not one of feat, fix, perf, refactor, docs, test, build, ci, chore, revert, or `scope` holds anything but lowercase letters, digits and dashes, or the PR title would be over 72 characters, then `approve` shall exit 1, name the problem, and approve nothing.
- AC-7: `.github/pull_request_template.md` shall hold the sections Why, What changes, How to test and Risk; `docs/stip3.md`, section `## The PR`, shall explain `type`, `scope`, `breaking`, `notes.md` and the merge subject; and `skills/stip-define/SKILL.md` shall tell the author to set `type`, `scope` and a short imperative title.

## How it is tested
- AC-1: The title follows Conventional Commits
  1. A throwaway repository on a fake GitHub. Spec alpha has type fix, scope api and title "return 42 from answer"; spec beta has no type and no scope; spec gamma has a breaking change.
  2. Run the engine.
  → The PRs are titled "fix(api): return 42 from answer", "feat(beta): answer beta" and "fix(api)!: return 42 from answer".
- AC-2: The body is the public description
  1. Spec alpha with a try kit of two scenarios and a contract with Why, Scope and Risks and rollback; spec beta depends on alpha.
  2. Run the engine; read each PR body.
  → alpha's body has Why, What changes, How to test, Risk and the Spec line, in order, with the contract's words and the scenarios numbered; it has none of the engine's notes. beta's body says "Stacked on #1".
- AC-3: A spec that is not proven says so first
  1. Spec alpha whose builder never gets the tests green.
  → The body starts with "> **NOT PROVEN**:"; the title has no "[NOT PROVEN]".
- AC-4: The notes stay private, in the state
  1. Build spec alpha.
  → notes.md holds the decision and its why, the review verdict and the cost; status --json shows notes_path and the evidence: the head commit, the acceptance command and exit 0, the check (null here) and the docs.
- AC-5: The merge subject is conventional
  1. Accept alpha on the fake GitHub with the merge method, then with rebase; accept a local PR.
  → gh pr merge gets --subject "fix(api): return 42 from answer (#1)" and the Why as --body; with rebase, no --subject; the local merge commit's subject is the PR title.
- AC-6: new writes the fields, approve checks them
  1. Run new; then approve drafts with type "feature", scope "API", and a title too long.
  → spec.json has type feat, an empty scope and breaking; each bad draft is refused with its problem named.
- AC-7: The template, the docs and the skill
  1. Read the PR template, the docs section The PR and the define skill.
  → Each holds the words the criterion lists.

## Builders' latitude
- Decide alone: how the contract's sections are read, the exact wording of the footer and of notes.md, where the title is built.
- Park: a change to promote, a change to how specs are scheduled, a new dependency.

## Risks and rollback
- An existing spec without `type` or `scope` gets `feat(<id>)`, and its long title may go over 72 characters: approve checks only new approvals, so such a PR opens anyway.
- Rollback: revert the merge; specs keep working, since the new fields are optional when building.
