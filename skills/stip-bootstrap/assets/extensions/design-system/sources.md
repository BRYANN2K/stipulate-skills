# design-system — sources

Accessed 2026-12-06. Primary sources unless marked secondary.

- [A design system isn't a project, it's a product serving products](https://medium.com/@nathanacurtis/a-design-system-isn-t-a-project-it-s-a-product-serving-products-74dcfffef935) — Nathan Curtis, 2016. Value comes when products ship with system parts.
- [The fallacy of federated design systems](https://nathanacurtis.substack.com/p/the-fallacy-of-federated-design-systems-23b9a9a05542) — Nathan Curtis, 2024. A central team is essential; participation added gradually.
- [Naming tokens in design systems](https://nathanacurtis.substack.com/p/naming-tokens-in-design-systems-9e86c7444676) — Nathan Curtis, 2020. Token levels, generic versus purposeful, promote across, theme is not mode.
- [Atomic Design, chapter 4](https://atomicdesign.bradfrost.com/chapter-4/) and [chapter 5](https://atomicdesign.bradfrost.com/chapter-5/) — Brad Frost. Interface inventory; makers and users, governance, versioning.
- [Contribution criteria](https://design-system.service.gov.uk/community/contribution-criteria/) — GOV.UK Design System. Useful, unique, usable, consistent, versatile.
- [Extending and modifying components](https://design-system.service.gov.uk/get-started/extending-and-modifying-components/) — GOV.UK Design System. Overrides break on update; namespaces; forks lose updates.
- [Button](https://design-system.service.gov.uk/components/button/) — GOV.UK Design System. Documentation anatomy: when to use, how it works, research.
- [The language of modular design](https://alistapart.com/article/language-of-modular-design/) — Alla Kholmatova, 2015. Name by function. See also her book Design Systems (Smashing, 2017; secondary) on functional and perceptual patterns.
- [Component Driven User Interfaces](https://www.componentdriven.org/) — Chromatic and community. Isolated components with defined states.
- [Component lifecycle](https://primer.style/guides/component-lifecycle) — GitHub Primer. Secondary (search summary). Breaking changes take a major version and a migration path.
- [Design tokens specification reaches first stable version](https://w3.org/community/design-tokens/2025/10/28/design-tokens-specification-reaches-first-stable-version/) — W3C Design Tokens Community Group, 2025.
- [Guide to the Dev Mode MCP Server](https://help.figma.com/hc/en-us/articles/32132100833559-Guide-to-the-Dev-Mode-MCP-Server) — Figma. Agents read components and variables; reuse depends on code mappings.
- [shadcn/ui documentation](https://ui.shadcn.com/docs) — The open-code distribution model.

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
