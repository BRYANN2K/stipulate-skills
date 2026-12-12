# visual-design — apply

## Method

Beginners: ask for 2–3 admired products/adjectives, show rendered options, recommend one with one-line reasons; experienced engineers: inherit tokens/components, edit tokens, speak in scale steps.

1. **Inventory**: tokens, type scale, color roles, components, brand assets, current renders across themes/sizes.
2. **Brief (open direction)**: audience, subject world, adjectives, platform/host constraints, one-line named direction (e.g., "quiet ledger, ink on paper") to test choices against.
3. **Make visible early**: style tile, collage, or real screen with real content; show 2–3 options only along a real trade-off stating what each optimizes, else one direction with rationale.
4. **Build in order**: grayscale hierarchy, then type, spacing, color, depth, motion; first slice renders one real screen end to end with real tokens across themes, later slices add states/surfaces.
5. **Motion language and surfaces**: shared duration/easing tokens scaled by distance/importance (gesture spatial motion may overshoot; color/opacity never); acted-on element leads followers; productive for routine work, expressive for rare moments; reduced-motion variants keep meaning (`accessibility` verifies, `frontend-engineering` implements). **Terminal/TUI**: 4-bit ANSI palette, alignment/spacing/weight/symbol hierarchy, tested light/dark/no-color/narrow-to-wide. **Native/desktop**: system fonts/colors following dark mode/increased contrast (custom fonts on brand/doc surfaces). **Host panels**: host theme tokens everywhere.
6. **Read render before measuring**: squint, inspect at real size with longest content across themes, then run contrast/visual-regression tools.
7. **Bind preview**: owner validates a render—record path/digest, diff shipped render, list deviations.

## Pitfalls

- **Template look**: return to priority and content before style.
- **Model convergence**: derive from product material and user references—banning one default shifts to the next.
- **Copying references**: extract observation → principle → adaptation (what stays behind); check license and originality separately.
- **Off-scale values**: use scales/tokens or record justified exceptions.
- **Color-only states**: pair with text, shape, or icon.
- **Fighting user settings**: let text size, dark mode, increased contrast, forced colors (borders/outlines for boundaries/focus), and terminal themes win.
- **Context-free judgments**: judge cards, gradients, or fonts by whether they serve content and hierarchy.
- **Unverified assets/baselines**: verify font distribution licenses (web, app, desktop), log image/icon provenance, label synthetic content, lock visual-regression baselines.
