# backend-engineering — apply

## Method

1. **Effects & invariants:** written state and outside effects (charge, email, message, file, call), marked reversible, compensable, or irreversible.
2. **Failure timeline:** death before send, mid-processing, and post-commit/pre-reply covered by idempotency key, natural-key dedupe, outbox, or compensation.
3. **Walking skeleton:** one real request end to end (boundary parse, per-object authz, transaction, response, log with request ID), tested first at the HTTP/service seam against the real DB.
4. **Transaction boundaries:** commit coupled local writes atomically; keep network calls outside, sequenced between atomic phases storing recovery points so crashes resume rather than repeat.
5. **Bound waits:** per-dependency timeouts, downstream deadline propagation, single-layer retries on idempotent ops + retryable errors only, bounded queues/pages/payloads.
6. **Concurrency:** unique constraint, versioned conditional update, short `SELECT … FOR UPDATE`, or `SKIP LOCKED` for queues.
7. **Failure slices (test-first):** duplicate, post-commit timeout, concurrent writer, cross-user object, malformed input.
8. **Instrument:** structured logs with request/trace ID, RED metrics (rate, errors, duration) per endpoint/job, queue depth + oldest-message age for async work.

*Tailoring:* Beginners get safe defaults with one-line reasons (one service, one relational DB, one queue); experienced engineers get house conventions, stated assumptions, and evidenced deviations only.

## Pitfalls

- Enforce cross-request invariants via DB constraints/conditional writes: `SELECT` then `INSERT` races.
- Scope every object-by-ID lookup to caller—lists, exports, nested routes, downloads, user jobs: route auth != ownership.
- Write state + outbox events in one transaction with idempotent consumers: crashes lose/duplicate dual writes.
- Keep network calls outside DB transactions: slow calls hold locks/connections until the DB fails.
- Return structured errors (stable code, safe message, request ID), logging details server-side.
- Fail closed on access exceptions; degrade visibly on optional features.
- Make jobs reentrant and release work on `SIGTERM`: queues redeliver and deploys send `SIGTERM`.
- Dependency checks belong in readiness probes, liveness stays process-only.
- Accept old + new payload shapes during rolling deploys.
