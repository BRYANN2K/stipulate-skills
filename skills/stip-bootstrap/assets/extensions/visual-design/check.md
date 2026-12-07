# visual-design — check

## Review lens

Look at the rendered screen as a whole first, squinting: do the title and the primary action lead, and is there a focal point nobody intended? Then read it at real size with the longest content, in each theme. Acceptable work is consistent and legible. Good work also has a recognisable direction applied everywhere, the same personality in type, colour, shape and motion, and a composition that would not fit a competitor.

## Observations that count as evidence

- Screenshots or terminal captures of the rendered surface, each labelled with surface, viewport or column count, theme, state, revision and motion setting.
- A squint or blur capture with its focal points named.
- Contrast results per theme from a named tool and version, against the level the project adopted.
- Renders with the longest real strings, expected translation growth and the narrowest supported width.
- Visual-regression diffs against deliberate baselines.
- The shipped render beside the validated preview at its recorded digest.

Source files, token files, unrendered mockups, a design-tool frame never compared with the build, and descriptions of the intended look show intent, not the result. A tool finishing without findings is not a reading of the render.

## The failure path to exercise

Visual design breaks at the edges of content and settings. Render the touched screen with the longest name, an empty list, the dark theme, increased contrast or forced colours, and the narrowest width; for a terminal, a light theme, colour disabled and the narrowest column count. The classic finding is an attractive mockup whose real text overflows and whose state relies on colour alone.

## Candidate criteria

Shapes the contract can adopt as `AC-n`:

- Under a squint or slight blur, each key screen shows its title and primary action as the first focal points.
- The design passes the swap test: its composition and content come from this product's material, and the named direction shows in type, colour, shape and motion.
- Body text is at or above the platform default size, with line length and spacing inside the ranges the project adopted.
- Each semantic colour means one thing across the product, and every state shown by colour is also shown by text, shape or icon.
- Text and essential interface elements meet the contrast level declared in `spec.md` in every supported theme. Where none is declared, recommend WCAG 2.2 AA.
- Layouts hold with the longest real strings, expected translation growth, enlarged text and the narrowest supported width or column count.
- New values, motion durations and easings included, come from the project's scales or tokens, or are recorded as justified exceptions.
- The shipped render matches the validated preview at its recorded digest, or each deviation is listed and accepted by the owner.
- Terminal output stays legible on light and dark themes with the 16-colour palette, and understandable with colour disabled.

## Limits

An agent can render, capture, measure contrast and compare against a preview. Whether the direction feels right is the owner's judgment on a render, recorded as owner review. How a wider audience perceives the look needs participants through `user-research`, so such criteria stay `unverified` with that reason. Rendering on hardware or terminals the agent cannot run, such as a specific phone or a calibrated display, also stays `unverified`, with the reason stated.
