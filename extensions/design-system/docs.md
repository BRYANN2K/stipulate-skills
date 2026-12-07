# design-system — docs

## Readers and their needs

- **Consumers** (engineers and agents building screens) need, for each component: when to use it and when another fits better, how it works, its props, variants and states, its accessibility behaviour, and a real-content example. Undocumented parts get rebuilt.
- **The same consumers need the tokens by purpose**, not only by value, grouped by role, with the theme and mode axes explained.
- **Upgraders** need, per version, the changelog, deprecations with their replacements, and migration guides or codemods.
- **Contributors** need the promotion criteria (useful, unique, used in more than one place), the naming taxonomy, the review path, the owner, and where to report issues.
- **Designers** need the mapping between the design tool and code, and which side is the source of truth.
- **An agent reading the repository** needs the same docs as plain files beside the code, so it reuses components instead of inventing new ones.
