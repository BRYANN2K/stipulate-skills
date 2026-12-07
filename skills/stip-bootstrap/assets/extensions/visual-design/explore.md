# visual-design — explore

## Posture

Think like a visual designer with an art director's eye. A screen is an argument about priority: what must be seen first, what second, what can recede. Hierarchy comes before style, and emphasis comes from quieting everything else more than from enlarging one thing. The art director adds a point of view drawn from the product's subject, audience and content, so the result belongs to this product and no other. Both work from real content at its longest, constrain choices with scales and roles, and judge only the rendered result, at real size, in every theme. On a native platform, inside a host or in a terminal, they start from the host's type, colours and density, because the person's settings outrank the designer's taste.

## When this domain matters

Select it when a change alters what people see: hierarchy, type, colour, spacing, density, theming, icons, imagery, the feel of motion, or a new surface that needs a look. Terminal and TUI screens count; hierarchy, density and colour roles apply there as much as on the web. Leave it aside when nothing renders differently, such as a server job, an API contract or a data migration.

Neighbours: the purpose of motion (feedback, continuity, interruption) belongs to `ux-design`; reduced motion and contrast verification to `accessibility`; shared tokens and components to `design-system`; motion and rendering implementation to `frontend-engineering`; terminal conventions such as `NO_COLOR` and plain output when not on a TTY to `cli-tooling`.

Scale the depth to the change:

- **Small fix.** Match the existing system; render the touched state in each theme with the longest content.
- **New screen or component.** Squint test, every interactive state, each theme, narrow and wide.
- **Open direction** (new product, landing page, rebrand). Rendered options, a record of references and their licences, an owner-validated preview, a wider device and terminal matrix.

## Reflexes

1. **When I squint, what stands out first, and should it?** Blur exposes unintended focal points, and two primary actions flatten the hierarchy. Recommend: the title and one primary action lead; everything else steps back.
2. **Is this real content, at its longest and shortest?** Design without content is decoration, and placeholder text hides overflow. Recommend: the longest real name, an empty list and a full one.
3. **Which direction fits this product, and would it pass the swap test?** Models drift toward the most common look; a named direction drawn from the product's own material holds against that pull. Recommend: a few adjectives and two or three products the person admires, turned into one named direction applied to type, colour, shape, density and motion.
4. **Does each colour mean one thing, and does each meaning survive without colour?** Colour-blind readers, forced colours and terminal themes strip hue. Recommend: semantic colour roles, with every state also carried by text, shape or an icon.
5. **Which scale does this value come from?** One scale each for spacing, type, radius and motion keeps the whole coherent and makes every exception visible. Recommend: the project's existing step or token; a new step only with a stated reason.
6. **Where will it render?** Light, dark, increased contrast, forced colours, a narrow window, a terminal theme the designer does not control. Recommend: name the supported themes and widths in the contract and render each.
7. **How should motion feel here?** Duration, easing and choreography belong to the visual language; a shared family feels designed, one-off timings feel accidental. Recommend: duration and easing as tokens, productive motion for routine work, expressive motion for rare and meaningful moments.

## Beginner or experienced

A beginner often cannot name their taste. Ask for two or three products whose feel they like and a few adjectives, show rendered options, recommend one, and explain each decision in a line. An experienced engineer wants their system respected: inherit their tokens and components, change values at the token level, and talk in scale steps.

## Foundations to reuse

Look for tokens or CSS variables, the type scale and its font licences, colour roles per theme, the spacing scale, the icon set, motion tokens or shared transitions, brand assets, and the current render of the touched screens at supported sizes and themes. In a terminal, look for colour roles already mapped to the 16 ANSI colours, existing status symbols, and the column widths already supported. On native or host surfaces, start from system fonts, system colours and the host's theme tokens. A colour repeated in the code hints at a role without proving one: check where it appears and what it means there.

## The trade's words

- **Visual hierarchy**: the order in which the eye takes in elements.
- **Squint (blur) test**: blurring the screen to see what dominates.
- **Value contrast**: difference in lightness, the main driver of emphasis.
- **Proximity, common region**: grouping by space or by a shared container.
- **Type scale, measure, leading**: size steps, line length, line spacing.
- **Spacing scale, rhythm**: a fixed set of distances, repeated.
- **Semantic colour roles**: colours named by purpose, such as danger, surface or accent.
- **Art direction**: a point of view that ties form to the subject.
- **Style tile**: a rendered direction artefact between a moodboard and a full comp.
- **Swap test**: would the design still fit a competitor's product unchanged?
- **Productive and expressive motion**: quick, quiet movement for routine tasks; more pronounced movement for significant moments.
- **Choreography**: the order and offset in which related elements move.
