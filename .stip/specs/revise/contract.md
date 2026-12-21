# revise: The tech lead comments a draft, the LLM revises it, and the change shows as a diff

## Why
Today, to change a draft contract, the tech lead asks stip-define in a chat, the LLM rewrites the files, and nobody can see what changed: the tech lead rereads the whole contract and its tests, or approves without rereading. In the Diazo review of the cockpit (2026-12-20), Bryan chose a loop: comment the contract's lines, send the comments to the LLM, then read the whole contract as a diff with what happened to each comment, and approve that version, comment again, or undo. The engine must hold the comments, run the revision, and keep the version before it.

## Scope
- `stip.py comment <id> --line <n> "<text>"` adds a comment on line n of the draft's `contract.md`; `comment <id> --delete <comment-id>` removes an open one.
- `stip.py revise <id>` keeps a copy of the draft (contract, spec.json, tests), runs the define agent with the contract, the tests and the open comments, then records what happened to each comment and what the revision cost.
- `stip.py revise <id> --undo` puts the copy back and opens the comments again.
- `status --json` shows `comments` and `revision` (with the contract's diff) on drafts and on specs that have not started.
- The define agent is `agents.define` in `.stip/config.json`, else `agents.builder`.
- `comment` and `revise` join the deny rules the engine gives every agent it starts, like `approve`.
- `docs/stip3.md` gets a section `## Revising a draft`; the stip-define skill points to it.

## Out of scope
- The cockpit's screens (spec cockpit-contract-v2).
- Comments on a spec that has started (building, parked, error, a PR, merged): its contract is locked.
- Comments on the tests' code, or on spec.json: comments are on the contract's lines.
- Several revisions kept in history: undo goes back one revision.

## Acceptance criteria (EARS)
- AC-1: When the human runs `comment <id> --line <n> "<text>"`, the system shall store the comment, and `status --json` shall show it in the draft's `comments` with `id` (`c1`, `c2`… in order), `line`, `section` (the `##` heading above the line), `quote` (the line's text), `text`, `state` `open` and `at`; if n is not a line of the contract, then the system shall exit 1 and store nothing.
- AC-2: If an agent (`STIP_AGENT` set) runs `comment` or `revise`, or the spec has started (any status other than a draft, `approved`, `changed` or `rejected`), then the system shall refuse it with exit 1 and change nothing.
- AC-3: When the human runs `revise <id>` with open comments, the system shall run the define agent (`agents.define`, else `agents.builder`) from the project root with a prompt that holds the contract, the tests and each open comment with its id, line and quote; keep the agent's changes to the draft; and set each comment to `applied` or `not_applied` with the `outcome` the agent gave for it (`not_applied` when it gave none).
- AC-4: When a revision has run, `status --json` shall show on the draft `revision` with `n`, `at`, `cost_usd`, `seconds`, `tokens` (`in`, `out`, `cache`), `changes` (the number of changed blocks) and `diff`: every line of the contract before and after, each as `{"op": " " | "-" | "+", "text"}`.
- AC-5: If the revised spec was approved, then `status --json` shall show it `changed` with its `revision`, and it shall not build until the human approves it again.
- AC-6: When the human runs `revise <id> --undo`, the system shall restore the contract, spec.json and tests as they were before the last revision, open its comments again and drop the revision; if there is no revision, then the system shall exit 1 and change nothing.
- AC-7: If `revise` finds no open comment, or the agent fails (exit code not 0, or no answer the engine can read), then the system shall exit 1 with the reason, leave the draft and the comments as they were, and record no revision; if the agent created or changed a file outside the draft that was clean before, then the system shall restore it and name it.
- AC-8: When a reader opens `docs/stip3.md`, a section `## Revising a draft` shall explain `comment`, `revise`, `revise --undo`, `agents.define` and the `comments` and `revision` fields; `skills/stip-define/SKILL.md` shall point to it.

## How it is tested
- AC-1: A comment is stored with its place in the contract
  1. A throwaway repository with a draft; comment on its AC-1 line, then on a line of Why.
  2. comment on line 999.
  → status --json shows c1 under Acceptance criteria with the line's text, c2 under Why, both open; line 999 exits 1 and adds nothing.
- AC-2: Agents and locked contracts are refused
  1. comment and revise with STIP_AGENT set.
  2. A spec built to a PR, then comment on it.
  → All exit 1; no comment is stored.
- AC-3: revise runs the define agent and records each comment's fate
  1. A fake define agent that rewrites the AC-1 line, adds a test file, applies c1 and gives no answer for c2.
  2. Two comments, then revise.
  → The agent's prompt held the contract, the tests and both comments; the draft has the new line and test; c1 is applied with its outcome, c2 not applied.
- AC-4: The revision and its diff show in status --json
  1. The same revision, with a usage of 38k in, 6k out, 31k cache and $0.42.
  → revision has n 1, the cost, the seconds, the tokens, 1 change, and a diff where the old AC-1 line is − and the new one +, the rest unchanged.
- AC-5: An approved spec needs a new approval
  1. Approve the draft, comment, revise, then run.
  → status shows it changed with its revision; the run does not build it.
- AC-6: undo restores the draft
  1. After a revision, revise --undo; then revise --undo again.
  → The contract, spec.json and tests are back as before, the comments open, no revision; the second undo exits 1.
- AC-7: A failed or empty revision changes nothing
  1. revise with no comment; then a define agent that exits 3; then one that also writes src/oops.py.
  → The first two exit 1 with the reason and leave the draft as it was; the third keeps its draft changes, removes src/oops.py and names it.
- AC-8: The docs and the skill explain it
  → The section names the commands, agents.define and the two fields; SKILL.md mentions revise.

## Builders' latitude
- Decide alone: where the comments, the copy and the revision live under `.stip/drafts/<id>/`, the prompt's wording, the diff algorithm, how a changed outside file is detected.
- Park: anything that lets an agent approve, a change to the approval hash, a revision that touches files outside the draft on purpose.

## Risks and rollback
- The define agent runs in the main checkout, where the tech lead may have work in progress: only files that were clean before are restored, so their own changes are never touched.
- A revision costs money with no budget: one revision per command, and its cost shows on the draft.
- Rollback: revert the merge; comments and revisions stay as unused files in the drafts.
