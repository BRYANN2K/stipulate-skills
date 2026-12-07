# accessibility — apply

## Method

1. **Scope.** Critical tasks, surfaces, platforms, assistive-technology pairings, the declared standard and level, the legal context.
2. **Annotate at design time.** Headings, landmarks, focus order, accessible names, states, the keyboard model, motion alternatives. Choose native elements, or an APG pattern when none fits; APG is informative, so test its support before relying on it.
3. **Build a walking skeleton.** The first slice of the main task works by keyboard with correct names before any styling; later slices add states, announcements and polish. Where the stack allows, write tree expectations first as tests at the component seam (a snapshot per state), so regressions surface in CI.
4. **Build the details.** A label for every control; focus managed on open, close and route change; errors tied to fields and announced; targets large enough or well spaced; a single-pointer alternative to every drag; sign-in without a memory puzzle; no second request for data already given.
5. **Design reduced motion to keep meaning.** Under the setting, the element still arrives and the state still changes, by a fade or an instant change in place of travel, zoom, parallax or animated blur. Interaction-triggered motion stops, and auto-moving content can be paused. How the default motion feels belongs to `visual-design`; its implementation to `frontend-engineering`.
6. **Plan for forced colours.** Borders and outlines carry boundaries and focus, because shadows and background colours disappear.
7. **Verify without participants as you go.** An automated scan as triage, with "needs review" results treated as manual work; a keyboard walkthrough; tree snapshots; zoom and reflow; contrast per theme; reduced-motion and forced-colours emulation. Record tool, version, state and date.
8. **Verify with assistive technology** on critical paths when the contract names it: each screen reader with its usual browser or platform, navigated the way its users do, often by headings first.

## Surfaces

- **Terminal and TUI.** Screen readers speak text output, so a redrawn spinner becomes noise: prefer static progress text, prompts that read well aloud, and the 16-colour palette so the person's contrast settings apply. Tables are hard to follow by ear; offer a list form. Colour switches and plain output when not on a TTY follow `cli-tooling`.
- **Native apps.** Support the system screen reader, voice control and full keyboard access; let text grow with the system setting; leave system shortcuts to the system.

## Pitfalls, stated as practice

- When a native element can do the job, use it, and add ARIA only to fill a real gap, because every role promises behaviour, and pages with ARIA show more detected errors than pages without.
- When reviewing, fix the basics first (contrast, alternative text, labels, empty buttons), because they remain the most common failures year after year.
- When a scanner passes, treat it as triage, because automated tools catch only part of the barriers and cannot judge keyboard flow or announcement quality.
- When a toggle changes state, keep its label stable and expose the state through a state attribute, because changing both at once confuses people.
- When a navigation looks like a menu, give it the semantics of a list of links, because semantics should match what people expect to do, not how it looks.
- When stating conformance, claim only what was tested and how, because an overlay or an automated fix is not conformance, and false claims have drawn regulatory penalties.
- When a design-system or framework upgrade lands, rerun the checks on critical paths, because a regression in a shared part reaches every consumer.
