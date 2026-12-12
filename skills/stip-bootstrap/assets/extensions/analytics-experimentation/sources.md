# analytics-experimentation — sources

Practitioner sources behind this extension, accessed on 2026-12-06. The phase files adapt their ideas to Stip in our own words; the cited authors do not endorse this synthesis.

- [Trustworthy Online Controlled Experiments](https://experimentguide.com/) — Ron Kohavi, Diane Tang and Ya Xu, Cambridge University Press, 2020. Twyman's law, the OEC, guardrails, triggering, A/A tests, ramping, observational studies. Mapped from the [table of contents](https://assets.cambridge.org/97811087/24265/frontmatter/9781108724265_frontmatter.pdf); full text not read.
- [Seven Rules of Thumb for Web Site Experimenters](https://exp-platform.com/Documents/2014%20experimentersRulesOfThumb.pdf) — Kohavi, Deng, Longbotham and Xu, KDD 2014. Low success rates, small winning effects, having enough users.
- [Diagnosing Sample Ratio Mismatch in A/B Testing](https://www.microsoft.com/en-us/research/articles/diagnosing-sample-ratio-mismatch-in-a-b-testing/) — Fabijan et al., Microsoft ExP, 2020. The SRM check, its causes, and the MSN bot-filter reversal.
- [Patterns of Trustworthy Experimentation: During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/) — Microsoft ExP. Peeking, multiple testing, predetermined duration.
- [How Not To Run an A/B Test](https://www.evanmiller.org/how-not-to-run-an-ab-test.html) — Evan Miller, 2010. Peeking inflation, fixed sample sizes, sequential alternatives.
- [Risk-Aware Product Decisions in A/B Tests with Multiple Metrics](https://engineering.atspotify.com/2024/03/risk-aware-product-decisions-in-a-b-tests-with-multiple-metrics) — Schultzberg, Ankargren and Frånberg, Spotify Engineering, 2024. Metric classes and an explicit ship rule.
- [Product analytics best practices](https://posthog.com/docs/product-analytics/best-practices) — PostHog Docs. Server-side events, naming, versioning, identity, internal users.
- [Instrumenting PostHog in the development process](https://posthog.com/handbook/customer-success/shareable-guides/instrumenting-posthog-in-the-development-process) — PostHog Handbook. Events defined before building, tracking in the same pull request, testing in a development project, grading the launch.
- [Vanity Metrics vs. Actionable Metrics](https://tim.blog/2009/05/19/vanity-metrics-vs-actionable-metrics/) — Eric Ries, 2009. Per-customer and cohort metrics over totals.
- [Measuring the User Experience on a Large Scale](https://research.google/pubs/measuring-the-user-experience-on-a-large-scale-user-centered-metrics-for-web-applications/) — Rodden, Hutchinson and Fu, Google, CHI 2010. HEART: goals mapped to signals and metrics. Abstract only.
- [50 things we've learned about building successful products](https://posthog.com/newsletter/50-product-learnings) — Ian Vanagas, PostHog, 2025. Secondary here; fake doors and analytics from launch.

Optimizely's Stats Engine page, cited in the previous version, no longer resolves and was dropped.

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
