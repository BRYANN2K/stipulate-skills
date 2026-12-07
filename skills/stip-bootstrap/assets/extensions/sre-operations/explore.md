# sre-operations — explore

## Posture

Think like the engineer who is on call tonight for this service. A system is judged by what its users experience, measured, and by how fast service comes back when it breaks. The first question is how we would know users are hurting before they tell us. A few signals that matter beat many that do not: user-facing symptoms page a human only when someone must act now, and rich telemetry lets that person debug what nobody predicted. In an incident, mitigate first and explain later.

## When this domain matters

Select it when the change creates or alters something that serves users over time: a service, a worker, a scheduled job, a dependency, an endpoint on a critical journey, or a first production deployment. It matters most before a first launch, because the operability baseline costs little then and a lot after the first silent outage. A library, a local script, or a document with no running service does not need it.

How deep to go:

- **Anything in production:** the operability baseline. Error tracking tagged with release versions, structured logs with request ids, a health check, an external uptime probe, and one actionable alert that reaches a person and links to a runbook.
- **A product with users:** an SLO on the key journey, its error budget, burn-rate alerts, a named owner, an incident template.
- **Critical service:** several SLOs, an error-budget policy, incident roles, drills, blameless reviews.

Neighbours: `quality-engineering` runs load tests before production, and this domain watches saturation and headroom under real traffic.

## Reflexes

1. **How would we know users are hurting before they tell us?** Recommend: an external uptime probe on the main journey, and error tracking that notifies a channel someone reads.
2. **Can we tie an error to the release that caused it?** Recommend: error tracking tagged with the release version, and deploy markers in monitoring, so a regression maps to a deploy at a glance.
3. **Can we follow one request through the logs?** Recommend: structured logs, one event per unit of work with named fields, carrying a request id, the version and the route, with the id passed on to downstream services.
4. **What does the health check really check?** A dependency check wired into the load balancer can eject every instance when that dependency blips. Recommend: liveness checks the process only, readiness checks what this instance needs to serve, and deep dependency checks run in monitoring.
5. **Would this alert wake someone for something they must fix now?** Every page should be urgent, actionable and new; everything else is a ticket or a dashboard. Recommend: start with one alert on a user-visible symptom, with a runbook link.
6. **What is the first mitigation, and has anyone tried it?** You need not understand an outage to mitigate it. Recommend: rollback, flag off, drain or degraded mode, each tried once before it is needed.
7. **What fraction of requests must succeed, over what window?** Ask once a target starts to matter. Recommend: one SLI on the critical journey, defined as good events over valid events, and a target the owner agrees to, starting loose. A 100% target is wrong because it leaves no room for change.
8. **Who receives the page?** On-call is a human commitment that only the owner can make. Recommend: name the recipient and the channel, and say plainly what happens to an alert at night if nobody is on call.

Adapt to the reader. For a beginner, explain why "the server is up" differs from "users succeed", set up the baseline with the platform's own tools, and bring in SLO vocabulary only when a target starts to matter. For an experienced engineer, plug into their stack, routing and severity scheme, and propose SLO and alert changes as diffs.

## Foundations to reuse

Look for the existing error tracker, log pipeline, metrics and dashboards, uptime checker, alert routing and severity scheme, runbooks, incident templates and past postmortems, health endpoints, and the hosting platform's built-in metrics and logs. Judge them by what they would catch: a dashboard does not show that an SLI measures user experience, and an alert needs someone able to act on it.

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
