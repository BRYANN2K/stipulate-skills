# frontend-engineering — sources

Sources were accessed on 2026-12-06, and the motion sources on 2026-12-07. They inform the craft above. A threshold they publish becomes a requirement only when the project's contract adopts it.

## Performance and rendering

- [Web Vitals](https://web.dev/articles/vitals) — Philip Walton, Google. Thresholds, p75 by device class, field over lab.
- [Optimize Interaction to Next Paint](https://web.dev/articles/optimize-inp) — Jeremy Wagner, Philip Walton, Barry Pollard. Interaction phases, yielding, field data first.
- [Optimize Largest Contentful Paint](https://web.dev/articles/optimize-lcp) — Philip Walton, Barry Pollard. LCP subparts, discoverability, no lazy loading for the LCP image.
- [Optimize Cumulative Layout Shift](https://web.dev/articles/optimize-cls) — Addy Osmani, Barry Pollard. Causes of layout shift, the exclusion after user input.
- [Rendering on the Web](https://web.dev/articles/rendering-on-the-web) — Addy Osmani, Jason Miller. Costs of hydration, static rendering and SSR.
- [Back/forward cache](https://web.dev/articles/bfcache) — Philip Walton, Barry Pollard. bfcache blockers, `pagehide`.
- [Baseline](https://web.dev/baseline) — WebDX Community Group. Newly and widely available features.
- [Prevent unnecessary network requests with the HTTP Cache](https://web.dev/articles/http-cache) — Ilya Grigorik, Jeff Posnick. Fingerprinted assets, `no-cache` HTML.
- [The Performance Inequality Gap, 2024](https://infrequently.org/2024/01/performance-inequality-gap-2024/) — Alex Russell. Baseline devices, budgets, the hardware gap.
- [Skew Protection](https://vercel.com/docs/skew-protection) — Vercel (vendor documentation). Version skew and version locking.

## State, data and testing

- [Stop using isLoading booleans](https://kentcdodds.com/blog/stop-using-isloading-booleans) — Kent C. Dodds. A status value over booleans.
- [Testing Implementation Details](https://kentcdodds.com/blog/testing-implementation-details) — Kent C. Dodds. False positives and false negatives.
- [About Queries](https://testing-library.com/docs/queries/about/) — Testing Library. Query priority, role first.
- [Best Practices](https://playwright.dev/docs/best-practices) — Playwright. User-visible behaviour, web-first assertions.
- [You Might Not Need an Effect](https://react.dev/learn/you-might-not-need-an-effect) — React team. Derived state, race cleanup.
- [hydrateRoot](https://react.dev/reference/react-dom/client/hydrateRoot) — React team. Causes and effects of hydration mismatches.
- [form](https://react.dev/reference/react-dom/components/form) — React team. Forms that submit before JavaScript loads.
- [Does TanStack Query replace client state?](https://tanstack.com/query/latest/docs/framework/react/guides/does-this-replace-client-state) — TanStack. How little client state remains once server state is cached.

## Forms and semantics

- [Sign-in form best practices](https://web.dev/articles/sign-in-form-best-practices) — Sam Dutton. Form semantics, `autocomplete`, server validation.
- [Client-side form validation](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Form_validation) — MDN. Client validation is not security.
- [Using ARIA](https://www.w3.org/TR/using-aria/) — W3C. Native HTML first.
- [ARIA Authoring Practices Guide](https://www.w3.org/WAI/ARIA/apg/) — W3C. Widget patterns and their keyboard models.

## Motion implementation

- [Stick to compositor-only properties and manage layer count](https://web.dev/articles/stick-to-compositor-only-properties-and-manage-layer-count) — Paul Lewis. `transform` and `opacity`, the cost of promoted layers.
- [How to create high-performance CSS animations](https://web.dev/articles/animations-guide) — Kayce Basques, Rachel Andrew. Compositor properties, sparing use of `will-change`.
- [CSS Transitions Level 1](https://www.w3.org/TR/css-transitions-1/) — W3C. A changed target starts from the current value; faster reversing of interrupted transitions.
- [prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion) — MDN. Reducing or replacing motion at the user's request.

## Credit

The writing approach follows Stip's guide for agent-facing text, adapted from Matt Pocock's `writing-for-agents` skill ([mattpocock/skills](https://github.com/mattpocock/skills), MIT).

## The trade's words

- **Status union:** one value naming the current state, so that impossible combinations cannot exist.
- **Server state:** remote, shared data that the client caches and that can go stale.
- **Race condition:** an outcome that depends on the order in which async results arrive.
- **Hydration:** attaching client state and handlers to server-rendered HTML.
- **Progressive enhancement:** a working HTML baseline, improved where capabilities exist.
- **LCP / INP / CLS:** the Core Web Vitals for loading, responsiveness and visual stability.
- **Field data / lab data:** real-user measurement versus synthetic runs. Judge with the first, diagnose with the second.
- **p75:** the 75th-percentile page load, the Core Web Vitals reference.
- **Compositor-only property:** `transform` or `opacity`, which animate without layout or paint.
- **Version skew:** the client and the server running different deployments.
