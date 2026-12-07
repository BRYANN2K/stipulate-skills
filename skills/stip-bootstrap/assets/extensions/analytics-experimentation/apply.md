# analytics-experimentation — apply

## Method

Measurement exists only in production, so it ships with the feature rather than after it.

1. **Write the hypothesis and the decision rule first.** "Changing X moves Y for population Z, because…", then the rule: ship only if the primary metric wins, no guardrail degrades beyond its margin, and no quality check such as the sample ratio fails. Date it before exposure.
2. **Define each metric.** Numerator, denominator, unit, window, filters and owner. Exclude internal users and test accounts.
3. **Add events to the tracking plan before writing code.** Object-and-action names in the project's convention (for example `export_completed`), static and lowercase, with variation carried in properties rather than in the name. Each entry names its trigger, properties, owner and the question it answers.
4. **Ship the event in the same slice as the feature, test-first at the seam.** Route all tracking through one typed module. A unit test asserts that the user action calls it with the expected name and properties; the analytics vendor stays behind that seam and is faked in tests. Then confirm arrival in a development project, then at a small production ramp.
5. **Design the experiment, when one is warranted.** A randomisation unit that matches the analysis unit, triggering, MDE and power from the real baseline, a duration in whole weeks, a ramp plan, and an A/A test when the pipeline is new.
6. **Run it.** Watch the guardrails and the sample ratio. Stop early for harm, not for a lucky peek, unless a sequential method was declared.
7. **Analyse in order.** Sample ratio first, then the primary metric with its interval, then the guardrails, then the segments declared in advance. Replicate a surprise before believing it.
8. **Record the decision.** Effect and uncertainty, decision, lesson and follow-up, in a searchable experiment log.

**When traffic is low,** a randomised test returns noise. Prefer task tests with real users through `user-research`, demand checks such as a disclosed fake door, a staged rollout with an honestly labelled before/after comparison, and cohort trends. Test only for large effects, or skip the test and say why.

**Into production.** Ramp in stages while watching guardrails and the sample ratio. Alert on drops in event volume, because a silent tracking break looks exactly like a change in behaviour. Version metric definitions, and grade the launch against the metric named in the contract before removing the flag.

## Pitfalls, stated as practice

- **When the plan is written**, fix the metric, sample size and decision rule before exposure, because a result read after repeated peeking is mostly noise.
- **When results arrive**, check the sample ratio before reading effects, because users go missing for non-random reasons: an MSN result reversed once a bot filter was fixed.
- **When a result looks surprisingly good**, treat it as a bug until it replicates, because when true wins are rare, many significant results are false positives.
- **When a success metric is chosen**, pair it with guardrails, because a metric can be won while the product loses.
- **When reporting**, give effect sizes with intervals, because a p-value alone says nothing about whether the change matters.
- **When a flow changes**, version the event (a new name such as `checkout_completed_v2`, or a version property) rather than renaming it, because a rename breaks every historical query.
- **When only before/after data exists**, label the comparison as observational, because seasonality and concurrent changes masquerade as effects.
- **When a property could hold personal data**, keep the property and drop the person (an id, a plan type, a count), because collected data has to match its stated purpose and consent.
