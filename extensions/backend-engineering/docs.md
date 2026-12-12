# backend-engineering — docs

## Readers and their needs

- **Next developers**: invariants and enforcement points, effects with repeat-safety mechanisms, transaction boundaries, and configuration sources (timeouts, pool sizes, retry settings)—kept next to code or in the service README.
- **Client developers** (frontend, mobile, peer services): error format and stable codes, idempotency-key support and retention window, and retry-safe responses.
- **On-call operators**: runbook for replaying/discarding dead-lettered messages, disabling features, reconciling duplicate effects, and reading health signals (rate, errors, duration, queue depth, oldest-message age)—with exact commands and confirmation checks.
- **Future maintainers**: concise decision records for consistency trade-offs (e.g., transactional outbox vs. direct publish, at-least-once + idempotent consumers) naming rejected alternatives and why.

Link to `sre-operations` (objectives/alerts), `devops-delivery` (pipelines), and `identity-access` (access model) rather than duplicating them.
