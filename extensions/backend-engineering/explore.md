# backend-engineering — explore

## Posture

Read features as state changes that stay correct when networks drop, processes crash mid-request, requests race, or dependencies stall. Focus first on invariants (e.g., never double-crediting), then effect boundaries (what commits together vs. cannot roll back), then slow dependencies—favouring boring, explicit mechanisms (unique constraints, idempotency keys, bounded queues). Scale depth: **read endpoint** (boundary parse, per-object authz, structured logs, one failure test); **mutation/job** (failure timeline, idempotency, timeout/retry policy, concurrency test); **money/irreversible/high load/many consumers** (transactional outbox, load test past breaking point, reconciliation, runbook).

## Reflexes

- **Invariant and enforcer?** App checks race; enforce with DB constraints or conditional writes, keeping code checks for friendly errors only.
- **Arrives twice, or crashes post-commit before reply?** Retries, double-clicks, and at-least-once queues make duplicates normal; add idempotency keys or natural-key dedupe on external-effect mutations (beginners: "Should double-clicking charge twice?").
- **Shared transaction vs. external effects?** Network calls cannot roll back and commit-then-publish dual writes split on crashes; commit local writes together, move network calls outside, use a transactional outbox for state-coupled events.
- **Timeout per call, and which single layer retries?** Stacked retries explode load (3 attempts across 5 layers = 243 calls); set latency-derived timeouts and retry in one layer only with capped exponential backoff, jitter, and retry budget.
- **May caller act on this object?** BOLA tops OWASP API Top 10 (route login != ownership of invoice 42); scope queries to caller or enforce ownership centrally on every access.
- **Where does untrusted input become trusted?** Parse once at the boundary into invalid-state-proof types; reject invalid input with structured errors.
- **10x load or 10x slower dependency?** Bound queues, pools, and pages; shed excess load early.
- **End-to-end traceability?** Emit structured logs carrying a correlation/trace ID everywhere, excluding secrets.

## Foundations to reuse

House error type/format, HTTP client wrapper/retry helper, job framework (retries/DLQ), authz policy layer, validation/schema library, logger/standard fields, tracing, health endpoints, existing idempotency table or outbox—never split one policy across two helpers.
