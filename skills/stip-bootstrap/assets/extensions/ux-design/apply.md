# ux-design — apply

## Method

1. **Frame the task.** Person, goal, trigger, frequency, success signal, in one paragraph.
2. **Map the flow and the state inventory before any screen.** For each asynchronous action, separate acknowledged, pending, confirmed and failed, and decide what the person sees and can do in each.
3. **Reuse conventions.** Host and platform first, project patterns next, invention only where the task is new.
4. **Compare alternatives only for a real trade-off** (inline or modal, one page or steps), side by side, because people shown a single design rate it higher and criticise it less.
5. **Prototype at the fidelity of the question.** Flow survives a wireframe; timing, gesture and feel need real code.
6. **Build a walking skeleton, then slices.** The first slice runs the main task end to end through real states, plain but true. Later slices add the unhappy paths, then polish. Where states map to a type or a reducer, write the transition tests first at that seam, failure and cancel included.
7. **Evaluate before recruiting.** A cognitive walkthrough of the main task, a heuristic pass on the rendered build with a severity per finding, then forced edges: empty, slow, failed, very long, offline. Record it as agent expert review.
8. **Put the owner in front of the build.** Hand over a rendered, interactive artefact at a recorded version (path and digest). Ask them to do the task while thinking aloud, stay quiet, and ask goal-tied questions rather than taste questions. Record it as owner review with one participant, or as a representative-user session when the owner belongs to the target segment.

## Host conventions

- **Terminal and TUI.** Keyboard first, visible key hints, host keys left to the host, a layout that fits the narrowest width, nothing animating while the person types. Output conventions such as `NO_COLOR` and plain output when not on a TTY belong to `cli-tooling`.
- **Desktop.** Menu bar, standard shortcuts, resizable windows, undo preferred to confirmation.
- **Mobile.** System gestures and back navigation, plus an on-screen alternative to every custom gesture.
- **Inside a host** (editor, plugin pane). Native host UI first, custom views only when the task needs them.

## Pitfalls, stated as practice

- When designing a flow, give unhappy paths the care of the happy path, because errors, empty states and edge data decide whether people recover, and a default-state screenshot proves nothing about them.
- When the agent judges usability, treat its reading as a hypothesis and tie every finding to a rendered location, because LLM audits produce many false positives and generated rationales often describe behaviour the build lacks.
- When an action is reversible, let it proceed and offer undo; when it is irreversible and costly, confirm with a dialog naming the object and labelling buttons by outcome, because routine confirmations train people to click through.
- When showing success, wait for the system to confirm it, because status must be true before it is pretty.
- When an error or timeout interrupts, keep what the person typed, because re-entering data is where people give up.
- When adding motion, give it a job (causality, continuity, feedback, orientation) and keep it interruptible, because held input feels slow. Its feel belongs to `visual-design`; its reduced-motion variant to `accessibility`.
- When a custom gesture or shortcut appears, pair it with a visible alternative, because hidden interactions reach only the people who already know them.
- Before shipping, test with production-like data (first run with nothing, large volumes, slow or failed network, real server errors mapped to recoverable messages), and stage risky interaction changes behind a flag with the old path still reachable.
