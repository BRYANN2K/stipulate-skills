# accessibility — check

## Review lens

Start with the critical task by keyboard, then read the accessibility tree, then use a screen reader on the routes in scope. Acceptable work passes the scanner and the keyboard walkthrough. Good work also announces what changes, moves focus predictably, holds up under zoom, forced colours and reduced motion, and reports precisely what was and was not tested.

## Observations that count as evidence

- A keyboard walkthrough of the task, recording each step, where focus went and whether it was visible.
- Accessibility-tree snapshots per state, showing role, name and state.
- Automated scan results with tool, version, screen, state and date, and "needs review" items listed as manual work.
- Renders at high zoom and narrow width, in forced colours and with reduced motion enabled, each labelled with its setting.
- Contrast measurements per theme against the declared level.
- Screen-reader transcripts or recordings for the declared pairings, with versions.
- A matrix mapping each in-scope requirement to method, environment, date and result.

A green scanner on its own, a pattern-library component copied without testing, an overlay vendor's report, and a statement listing criteria nobody tested describe intentions, not access.

## The failure path to exercise

Accessibility breaks in dynamic moments. Open and close the dialog, trigger an error, change route, load results asynchronously, start an animation, and follow focus and announcements each time. The classic finding: the automated scan passes, but keyboard focus leaves the dialog and the task cannot be completed.

## Candidate criteria

Shapes the contract can adopt as `AC-n`:

- The main task can be completed with only a keyboard, in a logical order, with focus always visible, unobscured and never trapped.
- Every interactive element exposes a role, an accessible name containing its visible label, and its current state, captured for each state of the flow.
- Errors and status changes are announced and tied to their fields, and focus moves predictably when dialogs open and close.
- Text and interface components meet the contrast level declared in `spec.md` in every theme, and no information depends on colour alone.
- Content reflows at narrow widths and high zoom, text scales to the declared level, and native apps honour the system text size.
- Under the reduced-motion setting, interaction-triggered motion becomes a non-spatial or instant change with the same meaning; flashing stays within the declared standard's limit; auto-moving content can be paused.
- Targets meet the declared size or spacing, and every drag has a single-pointer alternative.
- A matrix maps each in-scope requirement to method, environment, date and result, and blocking defects on critical paths have verified fixes.
- Terminal output reads well through a screen reader: static progress text, status given in words, and tables available as lists.

## Limits

An agent can scan, walk by keyboard, snapshot the tree, emulate settings and sometimes drive a screen reader. It cannot stand in for disabled people: whether the task is usable for them needs participants through `user-research`, and one participant does not represent a disability. Assistive technologies the agent cannot run in its environment, and any independent audit the contract requires, stay `unverified` with that reason.
