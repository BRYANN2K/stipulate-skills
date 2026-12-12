# accessibility — check

## Review lens

Walk the critical task by keyboard, inspect the accessibility tree, then run in-scope screen readers. Acceptable work passes scans and keyboard flow; good work announces updates, moves focus predictably, holds up under zoom, forced colours, and reduced motion, and states exact test scope and gaps.

## Observations that count as evidence

- Keyboard walkthrough logging steps, focus target, and visibility.
- Per-state accessibility-tree snapshots (role, name, state).
- Scan results (tool, version, screen, state, date) with "needs review" triaged manually.
- Labelled renders at high zoom/narrow width, forced colours, reduced motion.
- Per-theme contrast measurements against declared level.
- Screen-reader transcripts/recordings for declared pairings with versions.
- Matrix mapping requirements to method, env, date, result.

*Does not count:* green scan alone, untested copied components, overlay reports, untested conformance claims.

## Failure path to exercise

Test dynamic moments: open/close dialogs, trigger errors, change routes, load async results, run animations while tracking focus and announcements. Classic failure: scan passes while focus escapes a dialog and blocks completion.

## Candidate criteria

- Main task finishes keyboard-only in logical order; focus visible, unobscured, trap-free.
- Controls expose role, accessible name containing visible label, and current state per state.
- Errors/status announce without stealing focus; errors tie to fields; dialogs move focus predictably.
- Text/UI meet `spec.md` contrast per theme; no colour-only cues.
- Reflows at narrow widths/high zoom; text scales; native apps honour system text size.
- Reduced motion uses non-spatial/instant swaps keeping meaning; flashing within limits; auto-motion pauses.
- Targets meet size/spacing; drags have single-pointer alternatives.
- Matrix maps requirements to method, env, date, result; critical blockers verified fixed.
- Terminal output uses static progress text, verbal status, list form for tables.

## Limits

Agents cannot replace disabled participants (`user-research`; one person never represents a disability). Unavailable AT pairings and required audits stay `unverified` with reason.
