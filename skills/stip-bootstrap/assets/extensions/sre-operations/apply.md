# sre-operations — apply

## Method

Beginners: contrast "server up" vs. "users succeed", wire baseline with platform tools, add SLO terms only when targets matter; experienced engineers: plug into existing stack/routing/severity and propose SLO/alert diffs.

1. **Pick 1–2 critical journeys**; sketch request flow and dependencies to prioritize instrumentation.
2. **Lay baseline in walking skeleton**: release-tagged error tracking, request-ID structured logs, liveness/readiness endpoints, external main-journey probe, one alert; later slices extend it.
3. **Instrument each slice**: RED (rate, errors, duration) per endpoint; USE (utilization, saturation, errors) per resource against observed peak (saturation shows as latency before errors); tag events with version, flag state, request ID.
4. **Alert on symptoms**: page on total failure or fast burn, ticket on slow burn, link runbooks (e.g., Google workbook: 99.9% SLO pages at 14.4×/1h, tickets at 1×/3d; follow owner target).
5. **Prepare generic mitigations**: rollback, kill switch, drain, degraded mode—each as runbook commands.
6. **Exercise path first**: inject failure (test error, stopped dependency, failing probe) before wiring the alert to see it fail, then verify delivery and mitigation.
7. **Define SLO when needed**: measure SLI near users (LB, probe, client), state window/exclusions, agree target with owner, keep internal targets tighter than published.
8. **Prepare incident practice** where warranted: roles, live doc, timeline, blameless reviews with owned follow-ups.

## Pitfalls

- **Cause-based paging**: page on user symptoms, not CPU or internal causes.
- **Noisy alerts**: demote/delete false alarms (aim ~1 page per incident).
- **Mean latency**: use percentiles/histograms—means hide the tail.
- **Aspirational SLOs**: base on user need and baseline data with room for change.
- **Shared-dependency LB checks**: exclude from LB ejection or fail open.
- **Synchronized retries**: exponential backoff with jitter against thundering herds.
- **Untested routing**: send to a read channel and test (GitLab bounced emails; Knight Capital's 97 unread warnings).
- **Secrets/PII in logs**: log IDs and outcomes only.
- **Uncoordinated incident edits**: one person changes prod, logging every step in the live doc.
- **Blame/single root cause**: list contributing factors; fix high-leverage systemic causes.
