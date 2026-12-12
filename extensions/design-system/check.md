# design-system — check

## Review lens

Check consumers first: do existing consumers still build, pass tests, and match visual baselines? Then check the contract—purpose-led naming, every state rendered, no duplicate decisions. Acceptable work adds a working part; good work reuses first, avoids duplicates, and ships migrations.

## Observations that count as evidence

- Inventory record: search run, similar components, decision, blast radius.
- Isolated stories/renders of every state/variant plus ≥2 real consumer contexts with realistic content.
- Before/after consumer builds, tests, visual-regression diffs.
- Keyboard pass and accessibility-tree snapshot in context.
- Token diff: zero new global tokens duplicating existing decisions.
- Deprecation warnings observed at call sites; codemod run on representative consumer.

Not evidence: isolated pass while consumers break, unverified a11y docs, unconsumed token files.

## Failure path to exercise

Alter the API or token, then build and render real consumers—including the oldest consumer and most-overridden one—catching isolated passes that break live consumers.

## Candidate criteria

- Inventory records similar components and justifies reuse, extension, local creation, fork, or promotion with usage and blast radius.
- Component renders every state/variant in isolation and ≥2 real consumer contexts with realistic content.
- Existing consumers build and pass tests/visual baselines, or breaking changes ship with migration.
- Purpose-led taxonomy names; zero duplicate global tokens.
- Accessibility (role, name, keyboard, focus, states) verified in context.
- Docs state when to use, how it works, a11y, real-content example, owner, version, issue route.
- Deprecated APIs warn naming replacements; changelog records change.
- Fresh agent session given only docs and tokens builds a sample screen using system components with zero raw values.

## Limits

Unreachable external repos/teams, post-merge adoption, and designer/engineer usefulness stay `unverified` until builds run or users are surveyed.
