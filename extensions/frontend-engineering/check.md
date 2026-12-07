# frontend-engineering — check

## Review lens

Look first at whether the user can complete the task in every specified state, at every supported width, with the keyboard alone. Then check that the results on screen match the latest input. Performance and motion come after that. Acceptable work renders the happy path. Good work has deliberate empty and error states with a next action, stays still while loading, lands focus where the user expects after navigation and dialogs, and animates in a way that can be interrupted and that respects reduced motion.

## Observations that count as evidence

- A render of each specified state, reached through a fixture, mock or route, captured in a real browser. Note the width, the browser and the revision.
- An integration test that queries by role and accessible name and fails when the feature breaks.
- A run with delayed and reordered responses, showing that the results displayed match the latest input.
- A keyboard-only run of the primary task, with focus visible throughout.
- A console free of hydration warnings and errors on the affected route.
- For performance: field data at p75 by device class when it exists. Lab runs are labelled as lab, with the device profile and throttling.
- For motion: a performance recording showing no layout or paint during the animation, and a run with reduced motion enabled.

Some observations look like evidence but are not. A green build or type check says nothing about what renders. A screenshot without its state, width and revision cannot be reproduced. A Lighthouse score is a lab diagnosis, not the user's experience. A test that queries class names or internal state can pass while the feature is broken.

## The failure path to exercise

The classic break: the build passes, but the browser shows an empty list, because a dependency is unavailable and its error was swallowed into the empty state. Make the dependency fail, by blocking the request in developer tools or in the test's network mock. Then observe that the error state appears, distinct from the empty state, with a way to retry.

The second break is the race. Type quickly into a search on a slowed network, and watch whether an earlier response replaces newer results.

## Candidate criteria

- Each specified state (loading, empty, error, partial, success) renders deliberate UI and can be reached through a named fixture or route. The empty and error states offer a next action.
- With responses delayed and reordered, the results shown always match the latest input.
- The primary task completes with the keyboard alone. Focus stays visible and returns to a sensible element after a dialog closes.
- The affected route renders without overlap or horizontal scrolling at the declared widths, in the declared browsers.
- The server rejects input that bypasses client validation.
- When progressive enhancement is in scope, the critical form submits and shows server errors before JavaScript loads.
- Animations on the affected surface change only compositor properties, reverse without a jump when interrupted, and switch to the reduced-motion variant when the user asks for it.
- When the project declares a budget, field p75 LCP, INP and CLS on the route meet it.

## Limits

An agent can run lab measurements, but field data exists only after real traffic. Field Core Web Vitals therefore stay unverified until they can be read, and the report should say when that will be. The following also stay unverified, each with its reason: use by people with their own assistive technology, browsers or devices the agent cannot launch, and how comfortable the motion feels to real users.
