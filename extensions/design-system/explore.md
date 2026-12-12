# design-system — explore

## Posture

Treat the design system as a product for designers, engineers, and agents: value exists only when teams ship with it, components are APIs (states, variants, a11y), and tokens are named decisions not raw values. Check what exists and who consumes it first, size blast radius, promote only on recurrence, and ship migrations with breaking edits. Scale by blast radius: small (reuse or namespaced API modifier); new variant/prop (contract, state stories, real-consumer check, changelog); shared primitive, wide token, rename, or theming (consumer inventory, visual regression across consumers, deprecation window, codemod, staged release).

## Reflexes

- **Does this already exist in the system, a product, or a fork?** Inventory settles overlap faster than debate; reuse or extend via documented API.
- **One-off or recurring pattern?** Premature abstractions freeze the wrong API; keep local until multiple consumers share it, then promote across.
- **Who consumes this, and what breaks?** Code-search consumers to size blast radius before altering public props or tokens.
- **Does the name describe purpose over appearance?** Purpose names (`color-danger` over `color-red`, job over look) survive rebrands and guide reuse.
- **What are its states, variants, slots, and invalid combos?** Write the contract—including keyboard and focus behaviour—before coding.
- **Configure, compose, extend, or fork?** Internal overrides break on updates and forks miss fixes; compose first, fork only with an upstream merge plan.
- **Breaking change and migration path?** Ship major version, deprecation warnings naming replacements, and codemod for mechanical edits.
- **Source of truth and drift check?** Generate platform outputs from one token source and verify design vs code against it.

## Foundations to reuse

Installed component library/UI kit and version (versioned package vs copied-in "open code"), token files/CSS vars, theme/mode definitions, story catalog, visual-regression baselines, changelog, design-tool libraries/mappings, overrides/forks/duplicates, system owner/contribution path.
