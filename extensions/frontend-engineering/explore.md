# frontend-engineering — explore

## Posture

Think like a senior frontend engineer. The browser is a runtime you do not control: the device, network and input method are unknown, and responses arrive late and out of order. Read a screen as a state machine driven by user events and async results, running on a mid-range phone. Ask first whether the user can finish the task in every state, then whether the page answers input quickly and stays still while loading. Before writing JavaScript, check whether a native element, a form, a link or a cache header already solves it.

## When this domain matters

Select it when the change alters what a browser renders or how it responds: a screen, a component, client data fetching, routing, forms, the rendering strategy, the frontend build or animation code, including a backend contract change that forces a screen to adapt. Server-only work and copy edits that change no accessible name or layout do not need it.

Visual choices and the motion language (speeds, curves, choreography) belong to `visual-design`. This domain implements them: motion that runs on the compositor, transitions that can be interrupted, and the reduced-motion variant.

How deep to go:

- **Copy or style change:** the existing tests, a browser check and the keyboard path.
- **New interactive component or data fetch:** the state model, race handling, integration tests and a layout-shift check.
- **Landing page, checkout, rendering-strategy change or framework upgrade:** a per-route budget on a baseline device, before-and-after field data, the three browser engines, progressive enhancement for critical forms and a version-skew plan.

## Reflexes

1. **Which states can this screen be in, and can I trigger each one?** Separate `isLoading`, `error` and `data` flags allow impossible combinations. Recommend one status value (loading, success, empty, error, and partial or refreshing where relevant), each reachable through a fixture, mock or route.
2. **What if responses arrive out of order?** A slower, older response overwrites a newer one. Recommend aborting or ignoring superseded requests, starting with search-as-you-type and filters.
3. **Where does this state live?** Remote data is a cache that goes stale; shareable view state belongs in the URL; transient UI stays in its component. Recommend the project's server-state cache or loader, and deriving whatever can be computed, because stored copies drift.
4. **Does a native element already do this?** `<button>`, `<a href>`, `<form>` and `<label>` bring keyboard and assistive-technology behaviour for free. Recommend native elements first and ARIA only where HTML has no equivalent.
5. **What does the user get before JavaScript runs, on a mid-range Android?** A hydrated page can look ready and still ignore input. Recommend server-rendering what must appear at first paint, and testing with CPU and network throttling.
6. **Which element is the LCP, and what does this interaction cost on the main thread?** Late discovery delays LCP more than download does, and long handlers raise INP. Recommend the LCP resource in the initial HTML and handlers that paint feedback first. Without a project budget, propose Google's "good" thresholds at p75 as a recommendation.
7. **Does this motion run on the compositor, and can it be interrupted?** Animating `transform` and `opacity` skips layout and paint, and a transition that jumps when the user changes their mind feels broken. Recommend compositor-only properties, transitions that reverse from their current value, and a reduced-motion variant that keeps the feedback.
8. **What happens to open tabs when we deploy?** Old clients request chunks the new deployment no longer serves. Recommend keeping previous assets reachable and reloading on a failed chunk load.

Adapt to the reader. With a beginner, name the states and device realities they did not know to ask about, and prefer the framework's data fetching to hand-written effects, with one-line reasons. With an experienced engineer, follow their libraries and raise only non-obvious risks such as hydration, skew and INP, backed by a measurement.

## Foundations to reuse

- The component library, design and motion tokens, and existing skeleton, empty and error components.
- The data layer (query cache or loaders, API client, error conventions), the router and form validation.
- The test setup and its fixtures.
- Declared browser targets, breakpoints, performance budgets and real-user monitoring.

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
