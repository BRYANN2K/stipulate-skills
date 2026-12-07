# visual-design — apply

## Method

1. **Inventory.** Tokens, type scale, colour roles, components, brand assets, and the current render of each touched screen in every supported theme and size.
2. **Brief, when the direction is open.** Audience, subject world, a few adjectives, platform and host constraints. Name the direction in one line, for example "quiet ledger, ink on paper", and test each later choice against it.
3. **Make it visible early.** A style tile, an element collage or one real screen with real content says more than a description. Offer two or three options only along a real trade-off, each saying what it optimises; otherwise show one direction with its rationale.
4. **Build in order.** Hierarchy in greyscale first, then type, spacing, colour, depth and motion, because detail cannot rescue a weak hierarchy. The first slice renders one real screen end to end with real tokens in each theme; later slices add states and surfaces.
5. **Read the render before measuring.** Squint, view at real size, load the longest content, switch themes. Then run contrast checks and visual-regression tools, so a score does not anchor the reading.
6. **Bind the preview.** The owner validates a render, not a description. Record the preview's path and digest in the contract, compare the shipped render against it, and list each deviation for the owner.

## Motion as visual language

Treat motion like colour: a small family of duration and easing tokens shared across the product. Duration follows distance and importance, so small, near changes resolve quickly and large or distant ones take longer. Spatial movement may overshoot when a gesture with momentum drives it; colour and opacity settle without overshoot. Choreograph related elements: the element the person acted on leads, and followers trail in one consistent order. Use productive motion for frequent work and keep expressive motion for the rare moment that deserves it. Design the reduced-motion variant alongside the default so it keeps the same meaning; `accessibility` verifies it and `frontend-engineering` implements it.

## Surfaces

- **Terminal and TUI.** Design with the 4-bit ANSI palette so the person's theme applies. Carry meaning with weight, symbols and position as well as colour, and build hierarchy from alignment, spacing and emphasis, since type size is fixed. Render on light and dark themes, with colour disabled, and from the narrowest to the widest supported width.
- **Native and desktop.** System fonts and colours feel at home and follow dark mode and increased contrast. Font choice depends on context: a brand or document surface can carry its own typeface, while a native interface usually reads best in the system font.
- **Host panels** (an editor webview, a plugin pane). Use the host's theme tokens on every element, so the panel follows the host when it changes theme.

## Pitfalls, stated as practice

- When output looks like a template, return to priority and content before style, because generic results usually mean styling arrived before a hierarchy decision.
- When choosing type, colour or layout, derive it from the product's own material (data, domain objects, vocabulary, audience) and the person's references, because models sample the most common choices, and banning one default only moves the pull to the next.
- When using a reference, take its principle and adapt it: observation, principle, adaptation, and what stays behind. Check licence and originality separately, because permission to reuse does not make a direction original.
- When a value is needed, take it from a scale or token, or record a local exception with its reason, because consistency then costs nothing and each new value becomes a visible decision.
- When colour shows a state, add text, shape or an icon, because colour alone fails colour-blind readers, forced colours and terminals.
- When the person's settings differ from the design (text size, dark mode, increased contrast, forced colours, terminal theme), let them win, because they are how people make the interface usable. In forced colours, borders and outlines carry boundaries and focus.
- When a familiar device tempts (a card, a gradient, a popular typeface), judge it in context, because a choice can be right in one product and generic in another; the test is whether it serves this content and hierarchy.
- Before shipping, confirm font licences cover the real distribution (web embedding, app bundle, desktop install), record image and icon provenance, label synthetic content, and set visual-regression baselines on key screens and states.
