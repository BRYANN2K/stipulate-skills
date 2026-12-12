# api-integrations — apply

## Method

1. **Classify ops:** reads = safe; PUT/DELETE = idempotent; creates/charges = neither (idempotency key, request token, or natural key).
2. **Read real contract:** docs, changelog, deprecation policy, limits, webhook rules; capture one sandbox exchange per op; log sandbox-vs-prod gaps.
3. **Walking skeleton behind adapter:** one op end to end (env creds, timeout, domain error map, log with provider request ID); write seam contract test first from fixtures/consumer contracts so domain talks only to adapter.
4. **Failure table per op:** timeout, retryable codes, attempts, jittered backoff, key reuse, user outcome, reconciliation; review before coding retries.
5. **Inbound webhooks:** constant-time signature over raw bytes + signed timestamp; store event ID, ack 2xx fast, queue processing; idempotent per ID, fetch latest state, ignore unknown types, accept two secrets during rotation.
6. **Rate limits:** honour `Retry-After`, throttle bulk locally, define limit-hit user outcomes.
7. **Provider APIs:** RFC 9457 Problem Details (stable codes + request ID), cursor pagination from v1; idempotency replays same response for key+payload, rejects mismatched payload, conflicts in-flight duplicate; additive versions, extensible string enums, ETag + `If-Match`.
8. **Exercise failures:** 429 + `Retry-After`, 5xx, post-commit timeout, malformed payload, duplicate/reordered webhooks, bad signature, expired token.
9. **Prod prep:** live webhook endpoint/secret, live keys in prod only, kill switch/degraded mode, scheduled sandbox checks.

*Tailoring:* Teach beginners the 3 failure points (pre-arrival, mid-processing, lost reply) and key reuse via official SDK/CLI; for experienced engineers, extend wrappers, review failure table, flag compatibility risks.

## Pitfalls

- Reuse one idempotency key on retries: fresh keys double-charge lost replies.
- Verify raw-byte signatures before parsing + check timestamps against replays.
- Store webhook ID and ack 2xx before slow work: timeouts multiply redeliveries.
- Retain event IDs across the provider's entire retry horizon.
- Fetch current state or compare versions: late "updated" events overwrite newer state.
- Map 200 bodies centrally: 200 with error/"pending" != success.
- Accept unknown fields/enums; reject missing required fields explicitly.
- Pair mocks with contract tests or sandbox runs.
- Removals, renames, or type/default/meaning changes break clients.
