# accessibility — explore

## Posture

One interface serves keyboard-only, screen-reader, high-zoom, voice-control, switch, reduced-motion, forced-colours, fatigued, and sunlit users. Judge by critical-task completion per route—not a green scanner—preferring native semantics over ARIA (a role is a promise), fixing mundane basics first (contrast, labels, alt text, empty buttons), separating conformance from disabled-user usability, and defaulting to WCAG 2.2 AA when `spec.md` declares none. Scale depth: **small** (keyboard, names, contrast, scan); **medium** (full keyboard model, AT smoke test, zoom/reflow, reduced motion, forced colours); **risky** (public/regulated, payments, health, shared components: AT matrix, disabled participants, audit, ACR/statement).

## Reflexes

- **Keyboard-only task completion with visible focus?** Walk the main task by keyboard first; focus stays visible, unobscured, and trap-free.
- **What does the accessibility tree expose?** AT reads role, name, and state—not pixels; snapshot the tree per flow state.
- **Native element available?** ARIA adds neither keyboard behaviour nor styling; use `<button>`, `<a>`, `<input>`, `<dialog>`, and APG patterns only when nothing native fits.
- **Focus on open, close, or route change?** Move focus into dialogs on open, back to trigger on close, and to new heading on route change.
- **Status and errors announced without stealing focus?** Use polite live regions for status; tie errors to their fields.
- **Can users stop motion, flashing, auto-play, or timeouts?** Pair defaults with reduced-motion variants keeping meaning via fades/instant swaps instead of travel, zoom, parallax, or animated blur.
- **High zoom, large text, narrow widths?** Reflow without 2D scrolling; honour system text size in native apps.
- **Which AT pairings are in scope?** Name exact screen-reader + browser/platform pairings in the contract; exclude untested ones from claims.

## Foundations to reuse

Existing accessibility statement/audits, open a11y issues, CI scanner, tree/rule tests, component-library keyboard/ARIA docs (copied ARIA proves nothing untested), reduced-motion/forced-colours styles, focus utilities, and supported browser/AT matrix.
