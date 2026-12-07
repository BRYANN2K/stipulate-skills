# design-system — explore

## Posture

Think like a design-system lead. The system is a product whose users are designers and engineers, and its value exists only when product teams ship with its parts. A component is an API with states, variants and accessibility behaviour that consumers depend on; a token is a named decision, not a value. The lead asks first what already exists and who consumes it, weighs every change by its cost to consumers, promotes a pattern only once it recurs, and ships the migration with the change. For an agent the system is also context: named tokens and documented components are what let it reuse instead of reinvent.

## When this domain matters

Select it when a change reuses, modifies or introduces something shared: a token, a component, a pattern used in more than one place, a theme, a library upgrade, or duplicates the inventory reveals and that will multiply. Leave it aside for a one-off page or a disposable prototype with no reuse in sight. A project without a system rarely needs one yet: it needs reuse of what exists, and tokens once repetition appears.

Neighbours: `visual-design` decides what the values express; `ux-design` decides behaviour; `accessibility` verifies the contract every consumer inherits; `frontend-engineering` owns build and bundling.

Scale the depth to the blast radius:

- **Small.** Use the existing component; for a variation, add a namespaced modifier through the documented API.
- **Medium** (a new variant or prop). Component contract, a story for every state, a check in real consumers, a changelog entry.
- **Risky** (a shared primitive, a widely used token, a rename, theming). Consumer inventory, visual regression across consumers, a deprecation period, a codemod, a staged release.

## Reflexes

1. **Does this already exist, in the system, in a product or in a fork?** An inventory settles it faster than argument, and often finds several buttons where one was intended. Recommend: reuse as is, or extend through the documented API.
2. **Is this a one-off or a recurring pattern?** Abstractions built ahead of need freeze the wrong shape. Recommend: keep it local until several consumers share it, then promote it.
3. **Who consumes this, and what breaks if it changes?** Blast radius decides the release path. Recommend: list consumers with a code search before changing a public prop or token.
4. **Does the name describe purpose rather than appearance?** Purpose names survive a redesign and invite correct reuse. Recommend: `color-danger` over `color-red`, a component named for its job over one named for its look.
5. **What are its states, variants and slots, and which combinations are invalid?** That is the API surface consumers rely on. Recommend: write the contract before code, keyboard and focus behaviour included.
6. **Configure, compose, extend or fork?** Overrides of internal classes break on update, and forks stop receiving fixes. Recommend: compose from existing parts first; fork only with a plan for merging upstream fixes.
7. **Is this a breaking change, and what is the migration path?** Silent breaks erode trust and breed forks. Recommend: a major version, deprecation warnings that name the replacement, and a codemod where the change is mechanical.
8. **Where is the source of truth, and how is drift detected?** A design file that disagrees with code misleads everyone, agents included. Recommend: one token source that generates every platform output, and a check of the other side against it.

## Beginner or experienced

A beginner usually has no system and does not need one yet. Start with a small token file and a few components once repetition appears, explain "why a token" in one line, and skip catalogs. An experienced engineer has conventions: respect their API style, naming and versioning, propose changes with their blast radius, offer codemods, and keep the library they chose.

## Foundations to reuse

Search for an installed component library or UI kit and its version, token files or CSS variables, theme and mode definitions, a story catalog, visual-regression baselines, a changelog, design-tool libraries and any mapping between them and code, and the overrides, forks and duplicated values that show where the system falls short. Find who owns the system and how contributions get in. In a copied-in "open code" library the team owns the code and its upstream merges; in a versioned package, updates arrive by version.

## The trade's words

- **Interface inventory**: a catalogue of every unique pattern in use, captured from shipped screens.
- **Design token**: a named value; generic tokens hold the options, purposeful tokens alias them to decisions.
- **Token taxonomy**: the levels in a token name, such as namespace, object, base and modifier.
- **Theme and mode**: separate axes, such as brand on one and light or dark on the other.
- **Component API**: the props, variants, slots and states a consumer relies on.
- **Composition**: building variants from smaller parts instead of adding flags.
- **Promote across**: moving a local decision into the shared system once it recurs.
- **Blast radius**: everything a change can break among consumers.
- **Breaking change, semantic versioning**: an incompatible change, released as a major version.
- **Deprecation, codemod**: a warned removal, and the automated migration that goes with it.
- **Drift**: design and code disagreeing.
- **Stories, visual regression**: isolated renders of each state, compared against baselines.
