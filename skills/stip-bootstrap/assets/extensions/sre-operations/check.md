# sre-operations — check

## Review lens

Ask what the person on call would see if this broke now. Acceptable work has dashboards and logs. Good work has an alert that fires on a user-visible symptom, reaches a named person, and points to a first step that works, plus errors that trace to a release in one query.

## Observations that count as evidence

- A test error raised in the deployed environment appears in the error tracker, tagged with the current release.
- One request's log events, found by its request id, with the expected fields.
- Liveness and readiness endpoints answering as designed, including readiness reporting unready when the instance cannot serve.
- The external probe's history showing it ran against the public URL.
- An injected failure firing the expected alert, delivered to the named person or channel within the detection time the owner expects, with a runbook link whose first step works.
- A rollback or kill switch exercised, with its time to mitigate.
- For an SLO: the SLI query, its source, window and exclusions, and its value over a stated period.

What does not count: a dashboard, an alert rule that has never fired, a runbook nobody followed, an SLO document without a query, or an attainment figure computed over a shorter window than the one declared.

## The failure path to exercise

Operations usually fail silently. The alert never fires, fires into a channel nobody reads, or fires without a usable next step; a health check takes the fleet down with a dependency; errors cannot be tied to a deploy. Exercise the whole chain: break something on purpose, wait for the page, follow the runbook, mitigate, and confirm recovery through the external probe.

## Candidate criteria

Shapes the contract can adopt as `AC-n`:

- An error raised in <environment> appears in <tracker>, tagged with <release version>.
- Every request log carries a request id, and one request can be followed across <services>.
- When <dependency> fails, readiness reports unready while liveness stays healthy.
- An external probe checks <journey> on <public URL> at an interval the owner chose.
- When <symptom> occurs, <alert> reaches <person or channel> and links to a runbook whose first step mitigates it.
- The SLI for <journey> is good events over valid events from <source>, with <owner's target> over <window>. A target such as 99.5% over 28 days is only an example until the owner declares one.

## Limits

SLO attainment, alert noise over weeks, real incident response and on-call load need production traffic and time. Report them as `unverified` with the observation period they need. An agent can wire a page but cannot commit a person to answer it; record who agreed to receive it.
