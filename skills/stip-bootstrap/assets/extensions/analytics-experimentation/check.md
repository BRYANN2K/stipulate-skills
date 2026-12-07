# analytics-experimentation — check

## Review lens

The analyst reads the plumbing before the result. First: does each event fire once, on every path, with the right properties and identity? Then: was the plan dated before exposure, and does the analysis follow it? Acceptable work has events that arrive. Good work has a tracking-plan entry for every event, a dashboard that reconciles with raw counts, a sample-ratio check before any effect, and wording that separates causal claims from observational ones.

## Observations that count as evidence

- A unit test at the tracking seam asserting the event name and properties for the user action.
- The event observed arriving in a development project with the expected properties, then at a small production ramp.
- A dashboard figure reconciled with a raw event count for the same sample window.
- An experiment plan dated before exposure, a sample-ratio check result, and the primary metric and every guardrail reported with intervals.
- A sample payload showing no personal data beyond what the stated purpose needs.

Tracking code in the diff, a dashboard screenshot, a p-value without an interval, or an uplift read before the window closes does not show a measured effect.

## The failure path to exercise

Instrumentation usually breaks silently. An event fires twice on a re-render, never fires on the server error path or the mobile entry point, or splits one person into two at login. Trigger the action through each entry path in a development environment and count arrivals; sign in mid-flow and confirm that one person still counts as one user; block the client script and see whether server-side events still arrive. For an experiment, compare assignment counts with the configured split before reading any metric.

## Candidate criteria

Shapes the contract can adopt as `AC-n`:

- Each new or changed event has a tracking-plan entry with its name, trigger, properties, owner and the question it answers.
- <event> arrives exactly once per <action>, on every entry path, with the expected properties, in a development project.
- Event payloads contain none of <personal data the project excludes>, and collection follows the project's consent behaviour.
- The experiment plan (hypothesis, primary metric, guardrails, unit, MDE, duration, decision rule) is dated before exposure.
- The analysis opens with a sample-ratio check and reports effect sizes with intervals for the primary metric and every guardrail.
- A dashboard figure reconciles with raw event counts for a sample window.
- Before/after results are labelled as observational.

## Limits

Local tests verify the instrument, not the effect. Whether the change moved the metric needs production traffic over the declared window, so that criterion stays `unverified` until the window closes, with that reason. A result from simulated or seeded data shows that the pipeline works, not that users changed their behaviour.
