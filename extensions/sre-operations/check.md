# sre-operations — check

## Review lens

Ask what the on-call engineer sees if this breaks now. Good work goes beyond dashboards: an alert fires on a user-visible symptom, reaches a named person, links to a working first mitigation, and traces errors to a release in one query.

## Observations that count as evidence

- Deployed test error in tracker tagged with current release.
- Request structured logs retrieved by request ID with expected fields.
- Liveness/readiness answering as designed; readiness unready when unable to serve.
- External probe history showing checks against public URL.
- Injected failure firing alert to named person/channel within detection window, with working runbook step.
- Exercised rollback or kill switch with recorded mitigation time.
- For SLOs: SLI query, source, window, exclusions, and observed value over stated period.
- **Not proof**: dashboards alone, unfired alerts, untested runbooks, SLO docs without queries, attainment over shorter windows than declared.

## Failure path to exercise

Operations fail silently: unfired/unread alerts, unusable runbooks, health checks dropping the fleet, or errors unlinked to deploys. Exercise the chain—inject a fault, wait for the page, follow the runbook, mitigate, and confirm recovery via external probe.

## Candidate criteria

- Errors in `<environment>` appear in `<tracker>` tagged with `<release version>`.
- Request logs carry a request ID traceable across `<services>`.
- On `<dependency>` failure, readiness reports unready while liveness stays healthy.
- External probe checks `<journey>` on `<public URL>` at owner's interval.
- On `<symptom>`, `<alert>` reaches `<person/channel>` and links to a mitigating runbook step.
- SLI for `<journey>` is `good / valid` from `<source>`, meeting `<owner's target>` over `<window>` (99.5%/28d is illustrative until declared).

## Limits

SLO attainment, multi-week alert noise, live incident response, and on-call load need prod traffic and time—leave `unverified` with observation window. Agents wire pages but cannot commit humans to answer; record who agreed.
