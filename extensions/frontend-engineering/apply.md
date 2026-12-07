# frontend-engineering — apply

## Method

1. **Trace the flow.** Follow event → state → request → render through the existing code. Reuse the component library, data layer, router and test setup rather than adding parallel ones.
2. **Stand up the walking skeleton.** Get the route rendering real or fixture data end to end, with the build passing, before any polish. A walking skeleton is the thinnest version that runs through every layer.
3. **Model the states.** Write the status union, including empty, partial or refreshing where they apply. Decide what lives in the URL, in component state and in the server cache. Make each state reachable from a fixture, mock or route, so that you and the reviewer can see it.
4. **Write the test at the seam users touch.** Start with an integration test that finds controls by role and accessible name and asserts on visible output, then make it pass. Keep one end-to-end test on the critical path. Tests on internals break on refactors and miss real failures.
5. **Build HTML-first, then enhance.** Use semantic structure, real links and real forms. Render server-side whatever must appear at first paint.
6. **Handle async deliberately.** Cancel superseded requests, retry only safe reads, roll back optimistic updates that fail, and give every error a next action.
7. **Add motion once the behaviour works.** Implement the curves and durations that `visual-design` or the design system defines, on compositor properties, with a reduced-motion variant.
8. **Exercise it in a real browser.** Open the running app at the project's declared breakpoints, or at least the narrowest supported width, a middle width and a wide desktop. Try long strings, zero items and many items. Throttle the CPU and network, and finish the task with the keyboard only.
9. **Measure when performance is in scope.** Diagnose with lab tools, and judge with field data at p75, split by device class, when it exists.

Each further slice repeats steps 3 to 8 for one user-visible behaviour.

## Pitfalls, stated as practice

### State and data

- When a screen loads async data, model it as one status value, so that stale data never shows beside a hidden error.
- When input triggers requests, abort or ignore the superseded ones, because otherwise the older, slower response wins.
- When a value can be computed from props or server data, derive it during render, because copies synced through effects render stale first and then drift.

### Rendering and performance

- When markup renders on the server, keep the first client render identical, and read `window`, clocks and locale after hydration. A mismatch costs time or attaches handlers to the wrong nodes.
- When an image is the LCP element, put it in the HTML with high fetch priority and without lazy loading, because late discovery delays the metric users feel most.
- When media or late content arrives, reserve its space and tune the fallback font, because shifts the user did not cause count against CLS.
- When a handler does heavy work, paint the visual response first and yield before the rest, so that the interaction stays responsive.

### Interaction and forms

- When building a custom widget, rebuild its keyboard model from the matching ARIA Authoring Practices pattern, because a role without keys promises behaviour that is not there.
- When a form collects data, set input types and `autocomplete` tokens, and validate again on the server. Autofill then works, and client validation is a convenience rather than a security control.

### Motion

- When animating, change `transform` and `opacity`, because other properties trigger layout or paint on every frame. Add `will-change` only where profiling shows a need, because each promoted layer costs memory.
- When an element can be toggled mid-animation, use a CSS transition or the Web Animations API rather than restarting keyframes, because a transition reverses from its current value when the user changes their mind.
- When the user sets `prefers-reduced-motion: reduce`, replace movement and scaling with a fade or an instant change, and keep the feedback itself.

### Shipping

- When a page listens for the user leaving, use `pagehide` rather than `unload`, so that the page stays eligible for the bfcache, the back/forward cache that restores it instantly.
- When deploying, serve fingerprinted assets with a long cache lifetime and HTML with `no-cache`, so that each deploy reaches users without a stale shell. Plan for version skew: keep earlier assets reachable, and reload on a failed chunk load.
