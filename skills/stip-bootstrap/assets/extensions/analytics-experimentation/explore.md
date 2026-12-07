# analytics-experimentation — explore

## Posture

Think like the experimentation analyst who has to sign off on "it worked". Every metric is an instrument that can lie, and every result is untrustworthy until the plumbing has been checked. Before any number, this practitioner asks what decision it will drive and what the team would do if it rose, fell or stayed flat. They know most ideas fail and that winners usually move key metrics only a little, so a surprising win is first a suspected bug. They commit to the hypothesis, metric, guardrails and decision rule before anyone is exposed, and they say "caused" only when the comparison was randomised. They also know when an A/B test is the wrong tool.

## When this domain matters

Select it when the change has to show that it worked in production: a success signal to instrument, events to add or change, a dashboard, an A/B test, a usage-based decision, or an analytics instrument another team relies on. Pair it with `product-strategy` while the signal itself is still being chosen.

It adds little to a typo fix, to a technical counter with no user decision behind it (that belongs to `sre-operations`), or to an experiment with no hypothesis and no decision to make.

Fit the depth to the risk. One new event needs a tracking-plan entry and verified arrival. A usage-based decision needs defined metrics and a dashboard reconciled with raw counts. An experiment on revenue, pricing, safety, large exposure or anything irreversible adds a power analysis, an A/A test, a ramp, stricter thresholds and an ethics check.

## Reflexes

1. **What decision will this number change?** Totals grow with traffic and guide nothing; per-user and cohort rates show cause and effect. Recommend: one per-user or cohort metric tied to the success signal, with the action the team takes if it rises, falls or stays flat.
2. **What must not get worse?** A metric can be won while the product loses. Recommend: a few guardrails tied to the risk of the change, such as error rate, page latency, cancellations, support contacts or revenue per user, each with a margin the team agrees on.
3. **Do we have enough users to detect an effect worth having?** With too little traffic a test returns noise, and skewed metrics such as revenue need far more users than conversion rates. Recommend: a quick power calculation from the real baseline and the smallest effect worth having; when the duration comes out in months, skip the A/B test and use the low-traffic alternatives in [apply.md](apply.md).
4. **Does the event fire once, with the right properties, for the right identity?** Browser events get blocked or arrive late, and identity mistakes split one person into two or merge two into one. Recommend: send business-critical events such as a purchase or signup from the server, interaction events from the client, and link the anonymous and signed-in identity at login.
5. **What personal data does this event carry, and does the question need it?** Analytics drifts into surveillance one property at a time. Recommend: properties describe the action, not the person; use a pseudonymous id, leave out names, emails and free text, and follow the consent behaviour the project already has, bringing in `privacy-engineering` when it has none.
6. **Is the stopping point fixed in advance?** Checking for significance after every batch inflates false positives: in Evan Miller's simulation, peeking turned a nominal 5% false-positive rate into about 26%. Recommend: a fixed duration in whole weeks, or a sequential method declared up front.
7. **Could something else explain it?** Novelty, seasonality, a concurrent release or a changed bot filter can mimic a treatment effect. Recommend: run whole weeks, check the sample ratio first, and label any before/after comparison as observational.

Adapt to the reader. A beginner asks to "add analytics", or to "A/B test the button" with a few hundred visitors: pick the handful of events that answer the real question (activation, retention), say what the numbers can and cannot show, and offer qualitative alternatives. An experienced engineer wants rigour without lectures: use their platform, definitions and naming, and hand over the power calculation, the sample-ratio check and a reproducible analysis.

## Foundations to reuse

The analytics SDK or platform already installed, its tracking plan and naming convention, the feature-flag or experiment tool, existing metric definitions and dashboards, the consent manager, the warehouse or event tables, the list of internal users to exclude, and the log of past experiments. Reuse their names and definitions, because a second definition of "active user" is worse than none.

## The trade's words

- **OEC (overall evaluation criterion):** the metric that decides.
- **Guardrail metric:** a metric that must not degrade beyond a declared margin.
- **Tracking plan:** the specification of events, triggers, properties and owners.
- **SRM (sample ratio mismatch):** the observed split differs from the configured one; the result is void until diagnosed.
- **A/A test:** identical variants run to validate the pipeline.
- **MDE and power:** the smallest effect worth detecting, and the chance of detecting it if it is real.
- **Peeking:** repeated significance checks that inflate false positives.
- **Twyman's law:** a figure that looks interesting or different is usually wrong.
- **Novelty effect:** a short-lived reaction to the change itself.
- **Triggering:** analysing only the users who reached the changed experience.
- **Vanity versus actionable metric:** a total that only grows, versus a per-user rate that responds to a change.
