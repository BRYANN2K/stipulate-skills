# api-integrations — docs

## Readers and their needs

- **Integration maintainers**: provider and pinned API version, adapter location, per-operation failure table, sandbox-vs-prod differences, how to run contract tests and sandbox checks, and anonymised exercised request/response examples.
- **API consumers (for exposed APIs)**: spec-generated reference, error format and stable codes, pagination and idempotency rules, versioning/deprecation policy, changelog, and exercised examples only.
- **On-call operators**: per-provider runbook covering kill switch/degraded mode, zero-downtime key and webhook-secret rotation, replaying missed events, record reconciliation, and health signals (rate, errors by code, latency, 429s, webhook backlog)—each step with exact command and verification.
- **Future maintainers**: tracked provider deprecation dates and decision records for polling vs. webhooks, thin vs. full events, or direct calls vs. queues.

Keep credentials, secrets, and personal data out of every example.
