# sre-operations — explore

## Posture

Think like tonight's on-call engineer: judge systems by measured user experience and recovery speed, detect pain before users report it, page only on urgent actionable user-facing symptoms, keep rich telemetry for surprises, and mitigate first before explaining. Scale depth to criticality: operability baseline for any prod service (release-tagged error tracking, request-ID structured logs, health check, external uptime probe, one actionable alert with runbook); SLO, error budget, burn-rate alerts, named owner, and incident template for user-facing products; multiple SLOs, error-budget policy, incident roles, drills, and blameless reviews for critical services (`quality-engineering` handles pre-prod load tests; this domain watches live saturation/headroom).

## Reflexes

- **How do we know users hurt before they tell us?** External uptime probe on the main journey plus error tracking notifying a read channel.
- **Can we tie errors to the causing release?** Tag errors with release versions and emit deploy markers.
- **Can we trace one request through logs?** Emit structured logs (one event per unit of work) carrying request ID, version, and route, propagating the ID downstream.
- **What does the health check check?** LB dependency checks can eject the whole fleet—liveness checks process only, readiness checks instance servability, deep checks stay in monitoring.
- **Would this alert wake someone for action now?** Pages must be urgent, actionable, and new (else ticket/dashboard)—start with one symptom alert linking a runbook.
- **What is the first mitigation, and was it tried?** Rehearse rollback, flag-off, drain, or degraded mode before needed.
- **What fraction must succeed over what window?** Once targets matter, define one critical-journey SLI (`good / valid`) with a loose owner-agreed target—never 100% (leaves no room for change).
- **Who gets paged?** On-call is an owner commitment—name recipient, channel, and overnight behavior if nobody is on call.

## Foundations to reuse

Error tracker, log pipeline, metrics/dashboards, uptime checker, alert routing/severity scheme, runbooks, incident templates/postmortems, health endpoints, hosting platform metrics/logs (judged by what they catch and who can act).
