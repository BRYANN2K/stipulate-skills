# sre-operations — sources

Practitioner sources behind this extension, consulted on 2026-12-06. Google's pages describe team practices and examples, not a binding standard; the numbers they give are examples unless a project declares its own.

## Signals and alerting

- [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/), Google SRE book, ch. 6: golden signals, symptoms versus causes, rules for pages.
- [My Philosophy on Alerting](https://docs.google.com/document/d/199PqyG3UsyXlwieHaqbGiWVa8eMWi8zzAn0YfcApr8Q/mobilebasic), Rob Ewaschuk: urgent, actionable, real pages.
- [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/), Google SRE Workbook, ch. 5: burn-rate alerts, low-traffic options.
- [The RED Method](https://grafana.com/blog/the-red-method-how-to-instrument-your-services/), Tom Wilkie, Grafana Labs (2018), and [The USE Method](https://www.brendangregg.com/usemethod.html), Brendan Gregg.
- [Structured Events Are the Basis of Observability](https://www.honeycomb.io/blog/structured-events-basis-observability), Liz Fong-Jones, Honeycomb (2022): wide events, high cardinality.
- [Releases](https://docs.sentry.io/product/releases/), Sentry Docs: tagging errors with the release that introduced them.

## Health checks and recovery

- [Implementing health checks](https://builder.aws.com/content/3Ev53O39izHCtWLzp4XU6t8PC1O/implementing-health-checks), David Yanacek, AWS (2019): check depth, fail open, cascades.
- [Health Endpoint Monitoring pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/health-endpoint-monitoring), Microsoft: liveness and readiness.
- [Generic mitigations](https://www.oreilly.com/content/generic-mitigations/), Jennifer Mace (2020): mitigate before diagnosis.
- [Lessons Learned from Twenty Years of SRE](https://sre.google/resources/practices-and-processes/twenty-years-of-sre-lessons-learned/), Google: tested recovery, degraded modes, backup channels.
- [Service Control incident report](https://status.cloud.google.com/incidents/ow5i3PPK96RduMcb1SsW), Google Cloud (2025-06-12): herd effect without randomized backoff.

## Objectives

- [Service Level Objectives](https://sre.google/sre-book/service-level-objectives/), Google SRE book, ch. 4: choosing targets, percentiles, internal margins.
- [Implementing SLOs](https://sre.google/workbook/implementing-slos/), Google SRE Workbook, ch. 2: good and valid events, where to measure, agreement.
- [Error Budget Policy](https://sre.google/workbook/error-budget-policy/), Google SRE Workbook: an example policy.
- [Introduction](https://sre.google/sre-book/introduction/), Google SRE book: 100% is the wrong target; playbooks shorten recovery.

## Incidents and on-call

- [Managing Incidents](https://sre.google/sre-book/managing-incidents/), [Postmortem Culture](https://sre.google/sre-book/postmortem-culture/) and [Being On-Call](https://sre.google/sre-book/being-on-call/), Google SRE book, ch. 14, 15 and 11.
- [How Complex Systems Fail](https://how.complexsystems.fail/), Richard I. Cook (1998): several contributing factors, hindsight bias.
- [Postmortem of database outage of January 31](https://about.gitlab.com/blog/postmortem-of-database-outage-of-january-31/), GitLab (2017): alert emails that bounced.
- [Order 34-70694, Knight Capital](https://www.sec.gov/litigation/admin/2013/34-70694.pdf), U.S. SEC (2013): warning emails nobody read as alerts.

## The trade's words

- **Operability baseline:** the minimum signals that let you see a failure and respond to it.
- **SLI, SLO:** a ratio of good to valid events; the target for that ratio over a window.
- **Error budget:** one minus the SLO, spent on change and failure.
- **Burn rate:** how fast the budget is consumed relative to the window.
- **Golden signals:** latency, traffic, errors, saturation.
- **Symptom-based alerting:** paging on user-visible impact rather than on causes such as CPU.
- **Black-box probe:** a check from outside, reaching the service the way a user does.
- **Liveness, readiness:** "the process should keep running" versus "this instance can serve now".
- **Runbook:** per-alert notes on what it means and the first actions.
- **Generic mitigation:** a broad action, such as rollback or drain, usable before diagnosis.
- **Blameless review:** a review of contributing factors that changes the system rather than blaming a person.
