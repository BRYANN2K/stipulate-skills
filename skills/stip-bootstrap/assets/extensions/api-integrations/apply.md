# api-integrations — apply

## Method

1. **Classify each operation.** Reads are safe, PUT and DELETE are idempotent, and creates and charges are neither. Give every non-idempotent write an idempotency key, a request token or a natural key.
2. **Read the real contract.** Check the reference, changelog, deprecation policy, rate limits and webhook rules. Capture one real exchange per operation in the sandbox, and note where the sandbox and production differ.
3. **Build the walking skeleton behind an adapter.** One operation end to end: credentials from the environment, a timeout, error mapping to domain outcomes, and a log line carrying the provider's request ID. Write the contract test first at the adapter's seam, from recorded fixtures or a consumer contract, so the domain code talks only to the adapter.
4. **Write a failure table per operation.** For each, record the timeout, the retryable codes, the number of attempts, backoff with jitter, key reuse, the user's outcome, and how a doubtful result is reconciled. Review it with the user before coding the retries.
5. **Handle inbound events.** Verify the signature over the raw body with a constant-time comparison and the signed timestamp. Store the event ID, return 2xx quickly and process from a queue. Keep handlers idempotent per event ID, fetch the latest object state, ignore unknown event types, and accept two secrets during a rotation.
6. **Respect rate limits.** Honour `Retry-After`, throttle bulk work on our side, and make the user-facing outcome at the limit explicit.
7. **Design as a provider when exposing an API.** Use Problem Details errors with stable codes and a request ID, and cursor pagination from the first version. For idempotency, the same key and payload return the same response, a different payload under that key is rejected, and an in-flight duplicate gets a conflict. Version additively, treat enums as extensible strings, and use ETag with `If-Match` against lost updates.
8. **Exercise failure.** Cover a 429 with `Retry-After`, a 5xx, a timeout after the provider committed, a malformed payload, a duplicated webhook, a reordered pair of events, a bad signature and an expired token.
9. **Prepare production.** Register the live webhook endpoint with its own secret, load live keys only in production, add a kill switch or degraded mode, and schedule a sandbox check that runs the contract against the real provider.

For a beginner who starts from an SDK snippet, explain the three failure points of a call (before it arrives, mid-processing, reply lost) and why an automatic retry needs a key. Use the official SDK, its webhook verification helper and the provider's CLI for test events. For an experienced engineer, extend the existing wrapper and error taxonomy, present the failure table for review, and flag only compatibility risks.

## Pitfalls, stated as practice

- When a write may be retried, reuse the same idempotency key on every attempt, because a fresh key per attempt turns the lost-response case into a double charge.
- When verifying a signature, compute it over the unmodified raw bytes before any parsing, because re-serialised JSON no longer matches, and check the signed timestamp so a captured request cannot be replayed later.
- When a webhook arrives, record its ID and acknowledge before slow work, because senders time out and redeliver, and a slow handler multiplies deliveries.
- When keeping processed event IDs, retain them for the provider's whole retry horizon, because redeliveries can arrive days later.
- When events may arrive out of order, read the object's current state or compare versions, because a late "updated" event can overwrite a newer one.
- When the provider answers 200, map the body to a domain outcome in one place, because a 200 carrying an error or a "pending" status is not success.
- When reading responses, accept unknown fields and enum values and reject missing required fields explicitly, because providers add fields without notice and silent defaults hide broken contracts.
- When testing, pair fast mocks with a contract test or a scheduled sandbox run against the real provider, because mocks encode our own assumptions.
- When exposing an API, treat a removal, a rename, or a change of type, default or meaning as breaking, because wire compatibility does not guarantee semantic compatibility.
