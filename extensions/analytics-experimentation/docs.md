# analytics-experimentation — docs

## Readers and their needs

- **Analysts and engineers**: up-to-date tracking plan (event name, trigger, properties, owner, question answered, version history), plus where the tracking module lives and how to add events through it.
- **Decision-makers**: one-page experiment records in a searchable log (hypothesis, primary metric, guardrails, decision rule, dates, SRM check, effect + interval, decision, lesson) to avoid re-running failed tests.
- **Dashboard readers**: metric definitions beside the chart (numerator, denominator, window, filters, exclusions, definition-change dates) so definition shifts are not mistaken for behaviour shifts.
- **Privacy and support**: plain inventory of collected data, purpose, consent basis, and retention (feeding `privacy-engineering`).
- **On-call**: event-volume drop alerts and first-response checks.

Match wording to design: "caused" for randomised experiments; "followed" or "coincided with" for before/after comparisons.
