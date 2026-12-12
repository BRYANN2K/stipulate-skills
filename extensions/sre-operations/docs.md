# sre-operations — docs

## Readers and their needs

- **On-call**: one runbook entry per alert ordered by incident workflow—user impact, confirmation check, first mitigation with exact command (mitigation before diagnosis), recovery check, and escalation path.
- **Developers**: logging conventions (fields, request ID, prohibited secrets/PII), how to add metrics or alerts, and where release-tagged errors appear.
- **Owner**: operability baseline status, SLO and window if defined, who receives pages and overnight coverage policy, and open follow-ups.
- **Team post-incident**: blameless review with timeline, user impact, contributing factors, what helped, and follow-ups with owners and dates.
- **Ship step**: post-deploy health signals (error groups, latency, probe status) and rollback thresholds.
- **Future maintainers**: decision records for SLO targets, error-budget policies, or on-call arrangements, since each is a product commitment with a cost.
