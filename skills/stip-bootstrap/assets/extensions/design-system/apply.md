# design-system — apply

## Method

1. **Inventory.** Search code for component imports, duplicated values, overrides and forks; capture one instance of each unique pattern from shipped screens; group them and agree on names.
2. **Decide, and record the reason and blast radius.** Reuse as is, extend through the documented API, compose, keep a namespaced local variant, fork with an update plan, or promote to the system.
3. **Design the contract before code.** Purpose name, props, variants and states, slots, the tokens it consumes, keyboard and focus behaviour, content guidance, invalid combinations.
4. **Add tokens when repetition justifies them.** Generic values aliased by purposeful tokens; start local and promote across; theme and mode as separate axes. A single source in the Design Tokens Community Group format, stable since 2025, can feed every platform output.
5. **Build in isolation, test first at the component seam.** Write the state and accessibility expectations as tests, then a story for every state. Then verify in at least two real consumer contexts with realistic content, because isolation hides layout and content problems.
6. **Release.** Version, changelog, deprecation warnings naming the replacement, a migration guide or codemod, and a note to consumers.
7. **Watch adoption and exceptions** (import counts, overrides, forks) and feed them into the next decision.

## Distribution and tools

A versioned package centralises updates but limits local change. A copied-in "open code" library gives the team ownership, and with it the job of merging upstream fixes. Choose with the team's capacity in mind, and say which one the project uses.

When the project uses a design tool, decide explicitly how tokens and components map between it and code (a token export, a component mapping such as Figma Code Connect) and which side is the source of truth. Without that decision, keep the system tool-agnostic: tokens in a file, components in code, documentation beside them.

## Pitfalls, stated as practice

- When a pattern appears for the first time, build it locally and promote it once it recurs, because catalogs built ahead of need go unused and freeze the wrong abstraction.
- When naming, describe the job, because appearance names break on rebrand and invite misuse.
- When a team asks for consistency, keep behaviour and semantics consistent and let presentation vary where content differs, because consistency serves people while uniformity only serves the catalog.
- When a change breaks consumers, ship the migration with it, because a silent break erodes trust and breeds forks.
- When a consumer needs a variation, extend through documented modifiers and namespaces, and fork only knowingly, because overrides of internals break on update and forks stop receiving fixes.
- When building a primitive, bake accessibility into it, because every consumer inherits it, good or bad.
- When tokens live in both a design file and code, keep one source of truth and generate the other, because drift turns the design file into fiction.
- When the system has no owner, name one before inviting contributions, because, in Nathan Curtis's experience, a system everyone owns drifts, while a central owner who invites participation keeps decisions coherent.
- When a library is already in place, extend it, and propose a replacement only with consumer evidence and a migration, because swapping libraries for taste costs every consumer.
