# visual-design — check

## Review lens

Squint at the rendered screen first—do title and primary action lead with no unintended focal points? Then inspect at real size with longest content across themes. Good work applies a recognizable direction across type, color, shape, and motion that would not fit a competitor.

## Observations that count as evidence

- Captures labeled with surface, viewport/columns, theme, state, revision, motion setting.
- Squint/blur capture naming focal points.
- Per-theme contrast results (named tool/version) against adopted level.
- Renders with longest strings, translation growth, narrowest width.
- Visual-regression diffs against deliberate baselines.
- Shipped render beside validated preview at recorded digest.
- **Not proof**: source/token files, unrendered mockups, frames unchecked against build, prose, clean tool runs replacing inspection.

## Failure path to exercise

Visual design breaks at content and settings edges. Render touched screens with longest name, empty list, dark theme, increased contrast/forced colors, and narrowest width (terminals: light theme, no color, narrowest columns)—catching mockups whose text overflows or states rely on color alone.

## Candidate criteria

- Squint/blur shows title and primary action as first focal points.
- Passes swap test: product-derived composition/content; named direction spans type, color, shape, motion.
- Body text meets/exceeds platform default with adopted measure/leading.
- Semantic colors have one meaning; color-coded states add text, shape, or icon.
- Text/essential UI meet `spec.md` contrast across themes (recommend WCAG 2.2 AA if undeclared).
- Layouts hold with longest strings, translation growth, enlarged text, narrowest width/columns.
- New values (including motion tokens) use scales/tokens or justified exceptions.
- Shipped render matches validated preview digest, or deviations are owner-accepted.
- Terminal output stays legible on light/dark 16-color palettes and clear without color.

## Limits

Agents render, capture, measure contrast, and diff previews; direction fit is owner review. Wider perception needs `user-research` participants; inaccessible hardware/terminals (specific phones, calibrated displays) stay `unverified` with reason.
