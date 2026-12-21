# cockpit-contract-v2: The cockpit comments a contract, sends it to the LLM and shows the revision as a diff

## Why
The contract screen shows a draft's contract beside the code of its tests, and the only action is approve. To change something, the tech lead leaves the cockpit for a chat, then rereads everything. In the Diazo review (2026-12-20, v2 then v3), Bryan chose: the tests in plain words beside the contract, comments on the contract's lines, one key that sends them to the LLM, then the whole contract as a diff with the criteria at the top right and what happened to each comment at the bottom right. The engine specs test-plan and revise provide the data and the commands; this spec draws the screens.

## Scope
- The contract screen: a line cursor on the contract; the right pane becomes `HOW IT IS TESTED` (each criterion's title, steps and expected results); comments show under their line; `c` comments the selected line, `s` sends the comments to the LLM.
- The revised screen, when the draft has a `revision`: the whole contract as a diff on the left; `ACCEPTANCE CRITERIA`, `THE LLM` and `YOUR COMMENTS` on the right; `n` next change, `a` approve this version, `c` comment again, `u` undo.
- `h` opens this screen's help. `packages/cockpit/README.md` documents both screens.

## Out of scope
- The engine's commands and fields (specs test-plan and revise).
- Editing the contract in the cockpit: `e` still opens the editor.
- The raw code of the tests: `e` on the tests folder, or the editor, shows it.

## Acceptance criteria (EARS)
- AC-1: When the human opens a contract, the right pane shall be titled `HOW IT IS TESTED` with the number of criteria, and show for each criterion its id and `title`, its numbered `steps`, then each `expect` after `→`; a criterion without steps shall show `no steps written`.
- AC-2: When the draft has `comments`, each open one shall show under its contract line as `◆ you <text>`, and the crumb shall say `<n> comment(s)` and that `s` sends them to the LLM.
- AC-3: When the human presses `c`, the cockpit shall open an input under the selected line, and `enter` shall run `stip.py comment <id> --line <n> "<text>"` with n the selected line of `contract.md`; `↑`/`↓` shall move the cursor to the previous or next non-blank line, starting on line 1; `esc` shall cancel without a command.
- AC-4: When the human presses `s`, the cockpit shall run `stip.py revise <id>`; if no comment is open, then it shall say so in the status line and run nothing.
- AC-5: When the draft or spec has a `revision`, the contract screen shall show the revised view: on the left `CONTRACT` with `<k> change(s) · n next change` and every `diff` line with a `− ` or `+ ` gutter (two spaces when unchanged); on the right `ACCEPTANCE CRITERIA` (a criterion whose line is added in the diff marked `+`), `THE LLM` with the revision's cost and tokens, `the previous approval no longer holds` when the spec is `changed`, then `YOUR COMMENTS` with `✓` and the outcome of each applied comment and `✗` and the outcome of each comment not applied.
- AC-6: On the revised view, `u` shall run `stip.py revise <id> --undo`, `a` shall run `stip.py approve <id>` once the diff was read to the end (`G` jumps there), and `c` shall comment as in AC-3.
- AC-7: When the human presses `h` on either view, the cockpit shall show the screen's help with a `Keys` section; and `packages/cockpit/README.md` shall document comments, `s` and the revised view.

## How it is tested
- AC-1: The tests in plain words
  1. A fake engine with a draft whose AC-1 has a title, two steps and a result, and AC-2 a title only.
  2. Keys c (open the contract).
  → HOW IT IS TESTED, 2 criteria, AC-1's title, steps and → result; AC-2 says no steps written.
- AC-2: Comments under their line
  1. The draft has one open comment on line 7 (AC-1).
  → ◆ you and its text show after the AC-1 line; the crumb says 1 comment and s.
- AC-3: c comments the selected line
  1. Keys c, c, say more, enter; then c, down, c, x, enter; then c, c, x, esc.
  → comment alpha --line 1 "say more"; then --line 3 (the next non-blank line); then no command.
- AC-4: s sends the comments
  1. Keys c, s with one open comment; then with none.
  → revise alpha; then no command and a status line about no comment.
- AC-5: The revised view
  1. A draft with a revision: $0.42, 38k in, 6k out, 31k cache, one change on the AC-1 line, c1 applied and c2 not applied.
  2. The same as an approved spec now changed.
  → The diff's − and + lines, 1 change, n next change; ACCEPTANCE CRITERIA; THE LLM with $0.42 and the tokens; YOUR COMMENTS with ✓ and ✗ and their outcomes; the changed spec adds the approval warning.
- AC-6: Keys on the revised view
  1. Keys c, u; then c, G, a.
  → revise alpha --undo; then approve alpha.
- AC-7: Help and README
  1. Keys c, h.
  → The screen's help with Keys; the README names comment, revise and the revised view.

## Builders' latitude
- Decide alone: the code structure, how a contract line maps to the rendered lines, the colours within DESIGN.md's tokens, the help's wording beyond `Keys`.
- Park: dropping the read-to-the-end rule before approval, any new engine command, a new dependency.

## Risks and rollback
- An engine older than the revise spec rejects `comment` and `revise`: the cockpit shows the engine's error on the wait screen, as for any failed command.
- Rollback: revert the merge; the contract screen goes back to the contract beside the tests' code.
