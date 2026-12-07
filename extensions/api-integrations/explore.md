# api-integrations — explore

## Posture

Think like an integration engineer who owns both sides of a contract. Every API is a long-lived agreement between parties that deploy and fail independently. As a consumer, you assume the provider will be slow, rate-limit you, send duplicate and out-of-order events, change behaviour, and run a sandbox that differs from production. As a provider, you assume every observable behaviour will be depended on by somebody (Hyrum's law), so errors, pagination, idempotency and versioning are designed before the first client exists. You care first about what each operation means under retry, then about absorbing change without breaking anyone, then about proving from both sides' logs what happened.

## When this domain matters

Select it when the change consumes, exposes or replaces an HTTP API, a webhook, an SDK that hides a contract decision, or an OAuth flow in which the product calls a provider on a user's behalf. An internal change that existing clients can observe qualifies too. A local function with no network boundary does not.

Depth follows the stakes. A read from a stable API needs an adapter, a timeout, error mapping and one contract test. Writes and webhooks add idempotency, a failure table per operation and verified events. Money, a public API or tight quotas add consumer-driven contracts, reconciliation against the provider's records, a kill switch and a credential rotation drill.

Neighbours: `backend-engineering` owns our own transactions, queues and per-object checks. `identity-access` owns OAuth and OpenID Connect when they are how users sign in. This extension owns the seam with the other party.

## Reflexes

- **Is this operation safe, idempotent, or neither, and what if the response is lost?** That decides whether a retry is harmless or a second charge. Recommend an idempotency key, generated once per user intent and reused on every retry, for each non-idempotent write.
- **What does the provider guarantee in writing, and what have we only seen once?** A sandbox 200 proves neither the error shapes nor production limits. Recommend reading the reference, changelog, deprecation policy and limits, then capturing one real exchange per operation.
- **Which errors are retryable?** A 429 or 503 means wait, a 400 or 422 means fix the request, and a timeout on a write means the outcome is unknown. Recommend retrying the first kind with backoff and the `Retry-After` hint, surfacing the second, and resolving the third by retrying with the same key or reading the provider's state.
- **What are the quotas, and what happens at the limit?** Limits are part of the contract, and batch jobs hit them first. Recommend throttling on our side, spreading bulk work, and a defined user outcome when the limit is reached.
- **Is each webhook verified, idempotent and safe to replay?** Unverified webhooks can be forged, providers redeliver for days, and order is not guaranteed. Recommend verifying the signature over the raw body with the signed timestamp, recording the event ID, and fetching the object's current state before acting.
- **Which keys exist for sandbox and production, and how are they scoped and rotated?** An over-scoped long-lived key widens a leak's blast radius, and a test key in production fails quietly. Recommend separate least-privilege keys per environment in the secret store, live keys only in production, and a rotation that has been tried once.
- **How will this contract change without breaking anyone?** Adding is cheap, while removing, renaming or changing a type, default or meaning breaks clients. Recommend pinning the provider's version as a consumer, and as a provider, additive changes, cursor pagination from the first version and a breaking-change check in CI.
- **Where does the provider's model end and ours begin?** Provider quirks spread when their types leak into the domain. Recommend one adapter that maps provider data to domain types and holds authentication, timeouts, retries and logging.

## Foundations to reuse

Look for an existing client wrapper or official SDK and the version it pins, the retry helper, the secret store and per-environment configuration, a webhook route with its processed-events table, an OpenAPI or schema file, recorded fixtures or consumer contracts, the provider's CLI for sending test events, the house error format, and any dashboard per provider. Building on the wrapper keeps one failure policy per provider.

## The trade's words

- **Safe / idempotent method**: one that changes nothing, or one whose repetition has the same effect as a single call (RFC 9110).
- **Idempotency key**: a client-chosen header value that lets the provider return the first result on a retry.
- **Problem Details**: the `application/problem+json` error format of RFC 9457.
- **Hyrum's law**: with enough users, every observable behaviour is depended on.
- **Tolerant reader**: a consumer that reads only the fields it needs and ignores the rest.
- **Anti-corruption layer**: a translation boundary that keeps a foreign model out of the domain.
- **Consumer-driven contract**: the consumer's expectations, run as tests against the provider.
- **Cursor pagination**: an opaque token pointing after the last item seen, stable under writes.
- **Replay attack**: resending a captured valid request, blocked by a signed timestamp and event deduplication.
- **Thin event**: a webhook carrying identifiers only, after which the consumer fetches current state.
- **Seam**: the place where the integration can be tested in isolation, here the adapter's interface.
