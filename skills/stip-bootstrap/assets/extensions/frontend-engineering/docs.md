# frontend-engineering — docs

## Readers and their needs

- **Screen maintainers:** States table (each state, trigger, rendered UI), state ownership (URL, component, server cache), data contract and error shapes, and commands for tests/fixtures.
- **Reviewers & QA:** Supported browsers/widths, keyboard path through the task, and reproduction steps for empty and error states.
- **Performance owners:** Declared per-route budget, lab baseline device profile, and where field RUM data is read.
- **Release/deploy owners:** Caching rules for HTML vs. fingerprinted assets and open-tab version-skew behaviour during deploys.
- **Designers:** Where motion tokens live in code and how `prefers-reduced-motion` is implemented, keeping `visual-design` and code aligned.

If a component workbench (e.g., Storybook) exists, capture states as live stories/fixtures rather than prose so documentation cannot drift from code.
