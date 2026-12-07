# design-system — check

## Review lens

Look at the consumers before the component. Does every existing consumer still build, pass its tests and look as it did? Then the contract: does the component render every documented state, and does its name say what it is for? Acceptable work adds a part that works. Good work reuses before adding, leaves no duplicate decision behind, and ships the change with its migration.

## Observations that count as evidence

- An inventory record: the search performed, similar components found, the decision and its blast radius.
- Stories or renders of every state and variant in isolation, and renders in at least two real consumer contexts with realistic content.
- Consumer builds, tests and visual-regression diffs from before and after the change.
- A keyboard pass and an accessibility-tree snapshot of the component in context.
- A token diff showing that no new global token duplicates an existing decision.
- Deprecation warnings observed at use, and a codemod run on a representative consumer.

A component passing in isolation while a consumer breaks, documentation describing accessibility nobody verified, and a token file no consumer reads show work done, not a working system.

## The failure path to exercise

Design systems break at the consumer. Change the API or a token, then build and render the real consumers, including the oldest one and the one with the most overrides. The classic finding: the isolated component passes its tests, but an existing consumer breaks on the new API.

## Candidate criteria

Shapes the contract can adopt as `AC-n`:

- The inventory records where similar components exist, and justifies reuse, extension, local creation, fork or promotion with usage evidence and blast radius.
- The component renders every documented state and variant in isolation, and in at least two real consumer contexts with realistic content.
- Every existing consumer still builds and passes its tests and visual baselines, or the change ships as breaking with a migration path.
- Names describe purpose and follow the system's taxonomy, and no new global token duplicates an existing decision.
- Accessibility behaviour (role, name, keyboard, focus, states) is verified in context.
- Documentation states when to use the component, how it works and its accessibility behaviour, with a real-content example, and names its owner, version and where to report issues.
- Deprecated APIs warn at use and name their replacement, and the changelog records the change.
- A fresh agent session given only the docs and tokens builds a sample screen from the system's components, with no raw values.

## Limits

An agent can search, build, render and diff the consumers it can reach. Consumers in other repositories or teams stay `unverified` unless their builds can run, and adoption over time needs a later observation rather than a check at merge. Whether designers and engineers find the system useful is a question for its users; when the contract makes it a criterion, it stays `unverified` until they are asked.
