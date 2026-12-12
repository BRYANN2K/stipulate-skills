# design-system — apply

## Method

1. **Inventory:** search imports, duplicates, overrides, forks; capture one instance per unique shipped pattern, group, agree names.
2. **Decide with blast radius:** reuse, extend via API, compose, namespaced local variant, fork with upstream merge plan, or promote.
3. **Contract before code:** purpose name, props, variants, states, slots, tokens, keyboard/focus, content guidance, invalid combos.
4. **Tokens on recurrence:** alias generic options with purposeful tokens, start local and promote across, separate theme/mode axes, prefer one W3C Design Tokens Community Group (2025 stable) source generating platform outputs.
5. **Isolate, test first, verify in consumers:** seam state/a11y tests, story per state, render in ≥2 real consumer contexts with real content.
6. **Distribution & tool mapping:** declare versioned package (central updates, less local control) vs copied-in "open code" (local ownership, manual merges), and define explicit design-to-code mapping (token export or Figma Code Connect) with one truth—else keep tokens, components, docs tool-agnostic in code.
7. **Release & monitor:** version, changelog, deprecation warnings naming replacements, migration guide/codemod, consumer note; track imports, overrides, forks.

Beginners without a system: start with small token file + few components on repetition, explain "why a token" in 1 line, skip catalogs; experienced teams: match API/naming/versioning, show blast radius, offer codemods, keep their library.

## Pitfalls

- Don't build catalogs ahead of need; build locally, promote on recurrence.
- Don't name by appearance; name by job.
- Don't confuse uniformity with consistency; keep behaviour/semantics consistent while presentation fits content.
- Don't ship silent breaks; include migrations against forks.
- Don't override internals or fork casually; use namespaced modifiers and fork only with merge plan.
- Don't defer primitive a11y; every consumer inherits it.
- Don't maintain manual parallel token sources; generate from one truth.
- Don't leave ownership unowned; name a central owner inviting participation (Nathan Curtis).
- Don't swap libraries for taste; extend unless consumer evidence + migration justify replacement.
