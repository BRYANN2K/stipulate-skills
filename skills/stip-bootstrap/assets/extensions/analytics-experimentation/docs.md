# analytics-experimentation — docs

## Readers and their needs

- **Analysts and engineers adding events** need the tracking plan kept current: each event's name, trigger, properties, owner, the question it answers and its version history. They also need to know where the tracking module lives and how to add an event through it.
- **Decision-makers** need each experiment on one page: hypothesis, primary metric, guardrails, decision rule, dates, the sample-ratio check, the effect with its interval, the decision and the lesson. A searchable experiment log stops the team re-running a test that already failed.
- **Anyone reading a dashboard later** needs the metric definitions beside it: numerator, denominator, window, filters, exclusions, and the date a definition changed. A changed definition without a note looks like a change in behaviour.
- **Privacy and support readers** need a plain statement of what is collected, for what purpose, under which consent, and for how long. `privacy-engineering` owns the detail; analytics owes it an accurate list.
- **Whoever is on call** needs the event-volume alert and what to check first when it fires.

Write results in words that match the design: "caused" for a randomised comparison, "followed" or "coincided with" for a before/after view.
