# analytics-experimentation — check

## Review lens

Check plumbing before numbers: does each event fire once across all paths with right properties and identity, was the plan dated pre-exposure, and does analysis follow it? Acceptable work delivers arriving events; good work adds tracking-plan entries, raw-count reconciliation, SRM checks before effects, and causal-vs-observational wording.

## Observations that count as evidence

- Seam unit test asserting event name and properties.
- Event arriving with expected properties in dev, then small prod ramp.
- Dashboard figure reconciled against raw event counts for the same window.
- Pre-exposure dated experiment plan, SRM result, primary metric + guardrails with intervals.
- Sample payload free of excluded personal data and matching consent.

*Does not count:* tracking code in diff, dashboard screenshot alone, p-value without interval, uplift read before window close.

## Failure path to exercise

Instrumentation breaks silently: double-firing on re-render, missing on server-error/mobile paths, or splitting identity at login. Trigger every entry path in dev and count arrivals; sign in mid-flow to verify identity stitching; block client scripts to verify server events arrive; compare assignment counts to configured split before reading metrics.

## Candidate criteria

- New/changed events have tracking-plan entries (name, trigger, properties, owner, question).
- `<event>` arrives once per `<action>` across all entry paths with expected properties in dev.
- Payloads omit excluded PII and obey consent.
- Experiment plan (hypothesis, primary, guardrails, unit, MDE, duration, ship rule) dated pre-exposure.
- Analysis opens with SRM check; reports effect sizes + intervals for primary and guardrails.
- Dashboard figures reconcile with raw counts over a sample window.
- Before/after comparisons labelled observational.

## Limits

Local tests verify the instrument, not user impact; real metric movement requires live traffic over the declared window and stays `unverified` until close. Seeded data proves pipeline health only.
