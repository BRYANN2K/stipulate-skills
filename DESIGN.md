---
# Design tokens: the normative values. Code uses these names, never raw values.
colors:
  background: "#141414"
  selection: "#242424"
  line: "#333333"
  text: "#e1e1e1"
  soft: "#c8c8c8"
  dim: "#6c6c6c"
  faint: "#505058"
  amber: "#e0af68"
  blue: "#7aa2f7"
  red: "#e06c75"
  violet: "#a98bf5"
  green: "#5fd787"
typography:
  font: "the terminal's monospace font"
  bold: "titles, the selected item, the key of a decision"
spacing:
  gutter: "1 column inside a box, 3 between two boxes"
  diff_gutter: "2 columns: '− ', '+ ' or two spaces"
rounded:
  box: "╭ ╮ ╰ ╯ with ─ and │ in the line colour"
components: {}
---

# Design: stip-cockpit

The cockpit is the tech lead's terminal view of a Stip 3 project. These screens were reviewed in Diazo (canvas `pEGzW3aRqH`) on 2026-12-20: v2 for five screens, v3 for the revised contract. Specs cite them as `DESIGN.md#<screen>`.

## Overview

- The feeling: a quiet control room. Greys on near-black, one amber accent for what is moving, violet for what is proven or waits for you, red only for what is wrong.
- References: sbx-burner's TUI (same author, same palette and layout helpers), `git diff --color` for the revised contract, `lazygit` for one key per action.
- Avoid: emoji, more colours, a second accent, decoration that carries no state, any screen that hides a decision behind a menu.

## Colors

- `text` for content, `soft` for secondary content, `dim` for labels and section titles, `faint` for what is out of play (waiting, not tried, the version).
- `amber`: running, a spinner, a warning such as "the previous approval no longer holds", an inline comment marker.
- `violet`: proven, applied, a section heading inside a contract, the logo.
- `red`: failed, red CI, a removed line in a diff, the tech lead's "failed" note.
- `green`: an added line in a diff, and a criterion added by a revision. It is used nowhere else.
- `selection` is the background of the selected line; `line` draws the boxes.

## Typography

- One monospace font, the terminal's. Bold only for titles, the selected item and the key of a decision.
- Section titles are upper case in `dim`: `NEEDS YOU`, `ACCEPTANCE CRITERIA`, `YOUR COMMENTS`.
- Numbers: money as `$8.94`. Tokens as the plain number under 1,000, `186k` under a million (rounded), `2.41M` from a million (two decimals, trailing zero dropped: `1.1M`). Durations as `01:12` in a crumb, `28 min` in a detail.

## Layout

- Row 1 is the crumb: `stip › <spec> › <step>` on the left, the screen's facts on the right.
- Then one or two boxes. The last two rows are the key bar (`key action` pairs, `h help` always last) and the version, `stip 3.0.0-preview` in `faint`, right-aligned.
- Minimum 80×24. Under 120 columns, a two-box screen shows its right box below the left one.

## Elevation & Depth

- None, except the help: it is a box drawn over the current screen, whose content is dimmed to `faint`.

## Shapes

- Rounded boxes with shared borders between columns.

## Components

- Crumb: the path on the left, facts on the right (`$`, tokens, try n/m).
- Key bar: every action of the screen, one key each, `h help` last.
- Sign: `✓` proven, green, ok · `✗` failed, red · `◆` a PR to review, or "you" on a comment · `·` waiting or not tried · `❯` the cursor or the input prompt · braille spinner for work in progress. No other status glyph.
- Diff line: two-column gutter, `− ` in `red`, `+ ` in `green`, two spaces for an unchanged line in `soft`.
- Token line: `<in> in · <out> out · <cache> cache`, numbers in `soft`, words in `dim`.
- Checklist item: sign, scenario in `text`, its detail or the tech lead's note below it, indented.

## Do's and Don'ts

- Do give every decision one key, and say in the key bar what it does.
- Do show what the engine proved apart from what the human tried.
- Do keep the run's tokens and cost visible wherever money is spent: the home header, the spec detail, the live crumb, the revised contract.
- Don't add logic: everything shown comes from `stip.py status --json`, and everything done is a `stip.py` command.
- Don't use colour alone: the gutter signs and `✓ ✗ ·` carry the meaning without colour (`NO_COLOR`).

## Screens

### Home

![Home](design/screens/home.png)

- Purpose: see what waits for you, and open it.
- Header: the logo, then `stip · <project> › <base>`; `N need you` with its split (`2 PRs to review · 1 red CI`); `N building` with their ids; the proven bar (`41 %` proven, `0 % merged`, `9 specs`); the run line `run active · 01:12 · $8.94 · tokens 2.41M in 186k out 1.92M cache`, which totals the cost and tokens of every spec.
- List, left, one column in groups: `NEEDS YOU` (each item with its reason and PR number), `BUILDING` (spinner and step; a PR whose CI still runs shows `CI k/n`), `WAITING` (what it waits for, in the engine's words), `DRAFTS` (drafts not in `NEEDS YOU`, hidden when there is none), `MERGED` (latest first). An empty `NEEDS YOU` says `nothing waits for you`, another empty group `none`. `↑↓` move through every group and skip the group titles; there is no VIEW column.
- Detail, right, for the selected spec: title, PR number and size, one-line summary; then four state rows: criteria (`✓ 8/8 criteria proven by the engine on the last commit`), CI, review (`◆ review ok · 1 medium left for you · 4 low · 3 nit`), try (`· not tried 0/5 checks · p opens the checklist`, or `✓ tried 5/5 ok`, or `✗ 1 failed`); then `COST` (`$2.56 · try 1/6 · agents 21 min · total 38 min`: the agents' own time, CI fixes included, then the time from the start until the PR was ready, its CI green; an older engine shows `28 min` alone) and `TOKENS` (`612k in 41k out 498k cache`); then `ACCEPTANCE CRITERIA`, one line per criterion: sign, id, title.
- Keys: `enter` open · `c` contract · `p` PR · `l` live · `↑↓` move · `h` help · `q` quit.
- Empty: `No spec yet: write one with stip-define, then approve it.`
- Loading: the spinner and `reading the project…`.
- Error: the engine's message in `red`, `ctrl+r` retry.

### Contract comment

![Contract comment](design/screens/contract-comment.png)

- Purpose: read a draft contract beside its tests, comment on its lines, and send the comments to the LLM.
- Crumb right: `read 35 % · 2 comments · s sends them to the LLM`.
- Left, `CONTRACT`: the contract; a comment shows under its line as `◆ you <text>` in `amber`. `c` opens the input line under the selected line: `❯ <text>_`, then `comment on this line · enter saves · esc cancels`.
- Right, `HOW IT IS TESTED` with `N criteria · M tests`: for each criterion, `AC-n` and its title in bold, its numbered steps, then each expected result after `→`.
- Keys: `↑↓` line · `c` comment · `s` send to the LLM · `tab` contract ↔ tests · `a` approve · `esc` back · `h` help.
- Empty: a criterion without steps shows `no steps written` in `amber`.
- Loading: after `s`, the wait screen says `the LLM revises <id> from your N comments`.
- Error: the revision failed: the engine's words, the comments are kept, the draft is unchanged.

### Contract revised

![Contract revised](design/screens/contract-revised.png)

- Purpose: see exactly what the LLM changed, then approve this version, comment again or undo.
- Crumb right: `revised by the LLM · 2 comments applied · approve this version`.
- Left, `CONTRACT` with `N changes · n next change`: the whole base contract as a diff. A removed line is `− ` and `red`, an added line is `+ ` and `green`, the rest is unchanged in `soft`. The selected change has the `selection` background. The bottom says `↓ N more lines, unchanged`.
- Right, top, `ACCEPTANCE CRITERIA` with `N criteria · K new`: one line per criterion (id, title); a new or changed criterion is in `green` with `+`, its steps, its test name and `fails today, as it must`.
- Right, middle, `THE LLM`: `stip-define · 1 run · $0.42 · 2 min`, its tokens, then `the previous approval no longer holds` in `amber`.
- Right, bottom, `YOUR COMMENTS` with `N applied`: each comment as `✓ <section>, line <n>`, the quoted text, then `→ what the LLM did`. A comment the LLM did not apply shows `✗` and its reason in `amber`.
- Keys: `↑↓` line · `n` next change · `a` approve this version · `c` comment again · `u` undo · `esc` back · `h` help.
- Empty: no change: `The LLM changed nothing: see its reasons under your comments.`
- Error: `u` with nothing to undo says so in the status line.

### PR checklist

![PR checklist](design/screens/pr-checklist.png)

- Purpose: check a proven PR by hand, then merge it or send it back.
- Crumb right: `PR #8 · 517 lines · try 1/6 · $2.56 · 612k in · 41k out`.
- The PR on GitHub holds only its public description; the engine's notes (evidence, review, decisions, cost) live on this screen.
- Left: `PROVEN BY THE ENGINE` (each criterion, sign, id, title), then `EVIDENCE` with `on <commit>` (the first 10 characters): one line per command the engine ran, `✓` in `green` for exit 0 or `✗` in `red`, the command in `soft`, `→ exit <n>` in `dim`; a spec without a check shows `· no check` in `dim`; then each doc with `✓` or `✗ missing`; then one line per QA recipe of the spec, `QA <recipe> <state>` with ` · <p> passed · <f> failed · <b> blocked` and ` · <reason>` when there is one, signed `✓` in `green` (passed), `✗` in `red` (failed) or `·` in `dim` (unavailable, error). A spec with QA but no evidence still shows the block, with its QA lines. Then `CI`, `REVIEW` (the findings left for you, the medium ones in full, then the reviewer's note in `dim`), `WHAT THE BUILDER DECIDED` (each decision, its why under it in `dim`).
- Right, `TRY IT` with `k/N ok · f failed`: one item per try scenario of the spec. `✓` ok, `·` not tried, `✗` failed with `you: <note>` in `red`. The selected item shows the try command (`$ <command>`). `enter` runs it, `space` marks it ok, `x` marks it failed and asks for a note.
- Then `DECIDE`: `m` merge into `<base>`, `when all N are ok, or with a reason` (with an item not ok, or a QA recipe failed, `m` asks for the reason: `QA failed: <recipe>. Why merge <id> anyway? It stays in its history.`); `r` send it back, with the failed items and their notes; `d` the diff; `o` open on GitHub.
- Keys: `↑↓` check · `enter` run · `space` ok · `x` failed · `m` merge · `r` send back · `d` diff · `esc` back · `h` help.
- Empty: a spec without try scenarios shows `No try scenario to check.`; `m` merges it at once.
- Narrow: under 100 columns, one column: `TRY IT` and `DECIDE` first, then the left column's sections; `pgup`/`pgdn` scroll it, `↑↓` still move the checklist.
- Error: a merge the engine refuses stays on the wait screen with its reasons.

### Live

![Live](design/screens/live.png)

- Purpose: see what the agent is doing now.
- Crumb right: the step with its spinner, `try 1/6 · $3.52 · 17 min · 1.1M in · 64k out · 900k cache`.
- Left, `STEPS`: each step with its time and cost, the running one selected; then the steps still to come in `faint`.
- Right: `NOW` (what the engine does, how long), the step's log (`› Read`, `› Edit`, `› Run … ✓`, `› Commit`), `WHAT IT SAYS`, `WHAT IT DECIDED`.
- Keys: `↑↓` step · `tab` steps ↔ log · `f` follow · `p` PR · `c` contract · `esc` back · `h` help.

### Help

![Help](design/screens/help.png)

- Purpose: explain the current screen without leaving it.
- `h` on any screen draws a box over it; the screen behind is dimmed to `faint`; `h` or `esc` closes it.
- Content for the home: the list's groups, the signs, the header (`41 %`, `$ · tokens`: what was read (in), written (out), and read again from the cache), the keys. Every screen has its own help.

## Voice and tone

- English, short sentences, present tense, the tech lead as "you": `3 need you`, `the previous approval no longer holds`.
- Say what happened and what to do next. No jargon the engine does not use; no exclamation marks.

## Accessibility

- Keyboard only; every action has one key shown in the key bar.
- `NO_COLOR`, a dumb terminal or no terminal: no colour, the signs keep the meaning.
- Contrast: `text` and `soft` on `background` stay above 7:1; `dim` is only for labels.
