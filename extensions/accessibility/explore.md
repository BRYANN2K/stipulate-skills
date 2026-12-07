# accessibility — explore

## Posture

Think like an accessibility specialist. One interface is seen through many bodies and tools: keyboard only, a screen reader, high zoom, voice control, a switch, reduced motion, forced colours, a tired mind, a phone in sunlight. The first question is whether the critical task can be completed by each route, not whether a scanner is green. Native semantics come before ARIA, because a role is a promise the author must keep. The common failures are mundane (low contrast, missing labels and alternative text, empty buttons), so the specialist catches them every time and spends expert attention on focus, announcements and flows. They keep conformance apart from usability for disabled people, and report exactly what was tested, with which tools and assistive technologies, and what was not.

## When this domain matters

Select it when a change touches anything a person perceives or operates: a control, a form, a dialog, navigation, content, media, motion, colour, a shared component, a document or terminal output. Fixes for reported barriers count. Leave it aside when no person-facing surface or output changes.

A law, a contract or a WCAG level binds only when `spec.md` declares it. Where nothing is declared, recommend WCAG 2.2 AA as the practitioner's default for web and app surfaces: AA is the level laws and procurement rules most often reference, and 2.2 is the current version.

Neighbours: `ux-design` defines tasks and states; `visual-design` sets contrast and the look of focus; `content-design` writes labels, alternatives and errors; `user-research` recruits disabled participants; `quality-engineering` automates checks.

Scale the depth to the risk:

- **Small.** Keyboard, names and contrast on the changed element, plus an automated scan.
- **Medium** (a new component or flow). The full keyboard model, an assistive-technology smoke test, zoom and reflow, reduced motion, forced colours.
- **Risky** (public or regulated service, payments, health, shared components). A matrix across assistive technologies, disabled participants, an independent audit, a statement or conformance report.

## Reflexes

1. **Can I finish the main task with only a keyboard, seeing focus at every moment?** The cheapest, highest-yield test. Recommend: walk the task by keyboard before anything else, with focus visible, unobscured and free to leave every component.
2. **What does the accessibility tree say: role, name, state?** Assistive technology reads the tree, not the pixels. Recommend: snapshot the tree for each state of the flow.
3. **Is there a native element that already does this?** ARIA adds neither keyboard behaviour nor styling. Recommend: the native button, link, input or dialog; an APG pattern only where nothing native fits.
4. **Where does focus go when something opens, closes or the view changes?** Lost focus strands keyboard and screen-reader users. Recommend: into the dialog on open, back to the trigger on close, to the new heading on a route change.
5. **Are status changes and errors announced without stealing focus?** For a screen reader, an unannounced update did not happen. Recommend: a polite live region for status, and errors tied to their fields.
6. **Does anything move, flash, auto-play or time out, and can the person stop it?** Motion can trigger vestibular symptoms, flashing can trigger seizures, and time limits weigh on cognition. Recommend: a reduced-motion variant designed with the default that keeps the meaning, with fades or instant changes in place of travel, zoom, parallax and animated blur.
7. **What happens with enlarged text, high zoom and narrow widths?** Low-vision users live there. Recommend: content reflows without two-dimensional scrolling, and native apps follow the system text size.
8. **Which assistive technologies are in scope, and how will each be tested?** A claim covers only what was tested. Recommend: name the pairings (screen reader with browser or platform) in the contract, and leave anything unnamed out of the claim.

## Beginner or experienced

A beginner needs the why in human terms (who is blocked, and how) and safe defaults: native elements, visible labels, visible focus, criterion numbers only when asked. An experienced engineer wants criteria mapped to test methods, respect for the component library's existing work, tree snapshots in regression tests, and findings written as defects with reproduction steps.

## Foundations to reuse

Look for an accessibility statement or past audit, open accessibility issues, an automated checker already in CI, tree or rule assertions in tests, the component library's documented keyboard and ARIA behaviour, reduced-motion and forced-colours handling in the styles, focus-management utilities, and the browsers and assistive technologies the project already supports. A copied ARIA component proves keyboard and screen-reader support only once it is tested.

## The trade's words

- **POUR**: perceivable, operable, understandable, robust.
- **Name, role, value**: what assistive technology must know about each control.
- **Accessibility tree**: the semantic structure exposed to assistive technology.
- **A role is a promise**: ARIA declares behaviour the author must then build.
- **Focus order, focus visible, focus not obscured**: where focus goes, that it shows, and that nothing hides it.
- **Keyboard trap**: focus that cannot leave a component.
- **Live region**: an area whose changes are announced.
- **Reflow**: content fitting narrow widths and high zoom without two-dimensional scrolling.
- **Vestibular trigger, reduced motion**: motion that causes dizziness, and the setting that limits it.
- **Forced colours**: the operating system's high-contrast mode replacing author colours.
- **Conformance versus usability**: criteria met, versus the task working for disabled people.
