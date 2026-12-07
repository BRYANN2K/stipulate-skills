# sre-operations — docs

## Readers and their needs

- **The person on call:** one runbook entry per alert, in this order: what it means for users, how to confirm it, the first mitigation with its exact command, how to verify recovery, and whom to escalate to. Mitigation comes before diagnosis because that is the order of work during an incident.
- **Developers:** how to log (the fields, the request id, what stays out of logs), how to add a metric or an alert, and where errors appear with their release tag.
- **The owner:** the state of the operability baseline, the SLO and its window if one exists, who receives pages and what happens at night, and the open follow-ups.
- **The team after an incident:** a blameless review with the timeline, user impact, contributing factors, what helped, and follow-ups with owners and dates.
- **The ship step:** the signals that say "working" after a deploy (error groups, latency, probe status) and the thresholds that trigger a rollback.
- **Future maintainers:** a decision record for an SLO target, an error-budget policy or an on-call arrangement, because each is a product commitment with a cost.
