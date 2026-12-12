# frontend-engineering — explore

## Posture

The browser is an uncontrolled runtime—unknown device, network, input, and out-of-order responses. Treat screens as state machines on mid-range phones: finish tasks in every state, respond fast, stay visually stable, and prefer native HTML/forms/links/cache headers before JS (`visual-design` owns visual/motion language; this domain implements compositor-safe, interruptible, reduced-motion execution). Scale depth: copy/style edits get tests, browser, keyboard check; interactive components/fetches add state model, race handling, integration tests, CLS check; landing/checkout/rendering/framework changes add baseline-device budgets, field data, three engines, progressive enhancement, version-skew plan.

## Reflexes

- **States & triggers?** One status union (loading, success, empty, error, partial/refreshing) over `isLoading`/`error`/`data` flags; every state reachable via fixture, mock, or route.
- **Out-of-order responses?** Abort/ignore superseded requests (search-as-you-type, filters) so slow older responses never overwrite newer ones.
- **State location?** Server-state cache/loaders for remote data, URL for shareable view state, local for transient UI; derive computable values to prevent drift.
- **Native HTML first?** Use `<button>`, `<a href>`, `<form>`, `<label>` for built-in keyboard/AT support; ARIA only without native equivalents.
- **Pre-JS on mid-range Android?** SSR first-paint essentials so hydrated pages don't ignore input; test with CPU/network throttling.
- **LCP & main-thread cost?** Put LCP resource in initial HTML, paint feedback first for INP; propose Google's p75 "good" thresholds if unbudgeted.
- **Compositor & interruptible motion?** Animate `transform`/`opacity` only, reverse transitions from current values, keep feedback under reduced motion.
- **Open tabs on deploy?** Keep prior assets reachable and reload on failed chunks for version skew.

*Calibration:* Name states/device realities and prefer framework fetching for beginners; for experts, raise measured hydration, skew, and INP risks.

## Foundations to reuse

Component library, design/motion tokens, skeleton/empty/error UI, data layer (cache/loaders, API client, errors), router, form validation, test fixtures, browser targets, breakpoints, budgets, RUM.
