# api-integrations — explore

## Posture

Own both sides of a long-lived contract between parties deploying and failing independently. As consumer, expect slow calls, rate limits, duplicate/out-of-order events, drift, and sandbox-vs-prod gaps; as provider, assume Hyrum's law and design errors, pagination, idempotency, and versioning upfront. Prioritise retry semantics, backwards-compatible change, and cross-side log traceability. Scale depth: **stable read** (adapter, timeout, error mapping, one contract test); **writes/webhooks** (idempotency, failure table, verified events); **money/public API/tight quotas** (consumer-driven contracts, reconciliation, kill switch, rotation drill).

## Reflexes

- **Safe, idempotent, or neither—and what if the reply is lost?** Reuse one idempotency key per user intent across retries on every non-idempotent write to avoid double charges.
- **Guaranteed in writing vs. seen once?** A sandbox 200 proves neither error shapes nor prod limits; read docs, changelog, deprecation policy, and limits, then capture one real exchange per op.
- **Which errors are retryable?** 429/503 = back off with `Retry-After`; 400/422 = fix request; write timeout = unknown outcome—retry with the same key or read provider state.
- **Quotas and limit outcomes?** Batch jobs hit limits first; throttle locally, spread bulk work, define user outcomes at the cap.
- **Webhook verified, idempotent, replay-safe?** Verify signature over raw bytes + signed timestamp, store event ID, fetch current object state before acting.
- **Sandbox vs. prod keys scoped and rotated?** Isolate least-privilege keys per env in secret store, restrict live keys to prod, rehearse rotation once.
- **How does this contract evolve safely?** Pin provider version as consumer; as provider ship additive changes, cursor pagination from v1, and CI breaking-change checks.
- **Where does provider's model end and ours begin?** Keep auth, timeouts, retries, logging, and translation inside one anti-corruption adapter.

## Foundations to reuse

Existing client wrapper or pinned official SDK (one failure policy per provider), retry helper, secret store/env config, webhook route + processed-events table, OpenAPI/schemas, recorded fixtures or consumer contracts, provider CLI, house error format, and per-provider dashboards.
