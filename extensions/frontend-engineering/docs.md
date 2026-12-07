# frontend-engineering — docs

## Readers and their needs

- **Developers who maintain the screen** need a states table: each state, how to trigger it, and what renders. They also need to know where each piece of state lives (URL, component, server cache), the data contract and its errors, and how to run the tests and fixtures.
- **Reviewers and QA** need the supported browsers and widths, the keyboard path through the task, and how to reproduce the empty and error states.
- **Whoever owns performance** needs the per-route budget if one was declared, the baseline device used for lab runs, and where field data can be read.
- **Whoever deploys** needs the caching rules for HTML and assets, and what happens to open tabs during a deploy.
- **Designers** need to know where the motion tokens are implemented and how reduced motion is handled, so that the motion language in `visual-design` and the code stay in step.

Where the project already has a component workbench such as Storybook, record each state as a story or fixture rather than describing it in prose. A live state cannot drift from the code the way a description does.
