# sre-operations — apply

## Method

1. **Pick one or two critical journeys** and sketch the request flow and its dependencies. They decide what to instrument first.
2. **Lay the baseline in the walking skeleton.** The first slice that runs anywhere carries error tracking initialized with the release version, structured logging with a request-id middleware, liveness and readiness endpoints, an external probe on the main journey, and one alert. Each later slice adds its own signals to this skeleton, so observability grows with the product rather than as a separate project.
3. **Instrument each slice.** Rate, errors and duration per endpoint; utilization, saturation and errors per resource when capacity matters, with headroom read against the observed peak, because saturation shows up as latency before it shows up as errors; events carrying version, flag state and request id.
4. **Alert on symptoms.** Page on total failure and on fast consumption of the error budget, open a ticket on slow consumption, and put a runbook link on every page. As an example of the shape, Google's workbook pages a 99.9% SLO at a 14.4× burn rate over one hour and tickets at 1× over three days; the real numbers follow the owner's target.
5. **Prepare mitigations.** Rollback, kill switch, drain, degraded mode. Write each as a runbook step with its command.
6. **Exercise the path first.** This domain's test is an injected failure: throw a test error, stop a dependency, or point the probe at a failing route, then watch the alert fire, reach a person, and lead to a runbook step that works. Write that exercise before wiring the alert, and see it fail.
7. **Define the SLO when it matters.** Measure the SLI as close to the user as practical (load balancer, probe, client), state the window and exclusions, agree the target with the owner, and keep an internal target tighter than any published one.
8. **Prepare incident practice** where the service warrants it: roles, a live document, a timeline, blameless reviews with owned follow-ups.

## Pitfalls, stated as practice

- When choosing what to page on, pick symptoms users feel, because cause alerts such as high CPU wake people for things that may not matter.
- When an alert is often wrong, demote or delete it, because responders learn to ignore a noisy pager; aim for about one page per incident.
- When reporting latency, use percentiles or histograms, because the mean hides the tail where unhappy users are.
- When setting a target, start from user need and current data rather than from today's best day, and leave room for change.
- When a health check depends on a shared dependency, keep that check out of the load balancer's decision or make it fail open, because a dependency blip would otherwise remove every instance at once.
- When clients or workers retry, use exponential backoff with jitter, because synchronized retries form a thundering herd that keeps a recovering dependency down.
- When routing alerts, send them where someone reads and test delivery, because GitLab's backup-failure emails bounced unnoticed and Knight Capital's 97 warning emails were never designed as alerts.
- When logging, record identifiers and outcomes and keep secrets and personal data out, because logs reach more people and systems than the database does.
- During an incident, let one person change production and record every action in the live document, because uncoordinated fixes make a bad situation worse.
- After an incident, list several contributing factors, then act on those with the most leverage, because blame makes people hide what they saw and single root causes are rare in complex systems.
