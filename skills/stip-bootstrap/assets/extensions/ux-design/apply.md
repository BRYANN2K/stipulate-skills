# ux-design — apply

## Method

Beginners (unaware states exist): name unasked decisions with one default/reason, show a render, have them try the task; experienced engineers: inherit components, map state inventories to types, focus review on edges/recovery.

1. **Frame task**: person, goal, trigger, frequency, success signal in one paragraph.
2. **Map flow and state inventory first**: separate acknowledged, pending, confirmed, failed per async action—what users see and can do.
3. **Reuse host/project conventions** (invent only when genuinely new): **Terminal/TUI**—keyboard-first, visible hints, preserve host keys, narrowest width, no animation while typing (`NO_COLOR`/non-TTY in `cli-tooling`); **Desktop**—menu bar, shortcuts, resizable windows, undo over confirmation; **Mobile**—system gestures/back nav plus on-screen alternatives; **Host panels**—native host UI first.
4. **Compare alternatives side by side** only for real trade-offs (inline vs. modal, single page vs. steps)—single designs draw inflated praise.
5. **Prototype at question fidelity**: wireframes test flow; timing, gesture, feel need code.
6. **Walking skeleton, then slices**: main task end to end through real states, then unhappy paths, then polish; write transition tests first at type/reducer seam (failure/cancel included).
7. **Evaluate before recruiting**: cognitive walkthrough, rendered heuristic pass with severities, forced edges (empty, slow, failed, long, offline) as agent expert review.
8. **Owner review on build**: interactive render at recorded path/digest, silent think-aloud, goal-tied (not taste) questions; log as 1-participant owner review (or representative session if target segment).

## Pitfalls

- **Neglecting unhappy paths**: treat errors, empty states, edge data like the happy path—default screenshots prove nothing.
- **Uncritical LLM audits**: treat findings as hypotheses tied to rendered locations (high false-positive rate).
- **Routine confirmations**: undo reversible actions; confirm only irreversible, costly ones with object and outcome-labeled buttons.
- **Premature success**: wait for system confirmation—truth before polish.
- **Losing typed input**: preserve entered data across errors/timeouts.
- **Blocking/decorative motion**: give motion a job (causality, continuity, feedback, orientation), keep interruptible (`visual-design` feel, `accessibility` reduced motion).
- **Hidden gestures/shortcuts**: pair every custom gesture/shortcut with a visible alternative.
- **Untested real edges**: test empty first-run, large volumes, slow/failed networks, mapped server errors; flag risky changes with old path reachable.
