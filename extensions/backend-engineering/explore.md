# backend-engineering — explore

## Posture

Think like a backend engineer who has been paged at 3 a.m. You read a feature as state changes that must stay correct when the network drops, a process dies mid-request, two requests race, or a dependency slows down. You look first at invariants (what must never happen, such as crediting an account twice), then at effect boundaries (what commits together, and what can never be rolled back), then at behaviour when everything around the code is slow. Boring, explicit mechanisms win: a unique constraint, an idempotency key, a bounded queue.

## When this domain matters

Select it when a change adds or alters an endpoint, a background job, a queue consumer, a server-side business rule, or anything that writes state or calls another service. A small change still qualifies when it touches money, an irreversible effect, a transaction, or access to another user's data. A visual or copy change with no server path does not need it.

Depth follows risk. A read endpoint needs parsing at the boundary, a per-object access check, structured logs and one failure test. A new mutation or job adds a failure timeline, idempotency, a timeout and retry policy, and a concurrency test. Money, irreversible effects, many consumers or high load add an outbox, a load test past the breaking point, reconciliation and a runbook.

Neighbours: `identity-access` designs the access model, the identity lifecycle and recovery, and this extension enforces that model on every execution path. `api-integrations` owns the contract with an outside provider, `database-engineering` owns schema, locks and migrations, and `sre-operations` owns objectives and alerts.

## Reflexes

- **What invariant must hold, and what enforces it?** An application check alone breaks under concurrency. Recommend a database constraint or a conditional write, keeping the code check only for a friendly message.
- **What if this arrives twice, or the process dies after commit but before the reply?** Retries, double-clicks and at-least-once queues make duplicates normal, and the lost reply is how they appear. Recommend an idempotency key or natural-key deduplication for every mutation with an outside effect. With a beginner, ask in product terms: "If the user double-clicks, should they be charged twice?"
- **Which effects share a transaction, and which are external?** A network call cannot roll back, and committing then publishing is a dual write that a crash splits. Recommend local writes in one transaction, network calls outside it, and a transactional outbox when an event must follow a state change.
- **Does every outbound call have a timeout, and which single layer retries?** Stacked retries multiply load: three attempts at each of five layers is 243 calls. Recommend a timeout derived from the dependency's measured latency, and retries in one layer only, with capped exponential backoff, jitter and a retry budget.
- **May this caller act on this specific object?** Broken object-level authorization heads the OWASP API Security Top 10: a route guard proves the user signed in, not that invoice 42 is theirs. Recommend loading the object through a query scoped to the caller, or checking ownership through the project's single enforcement point, on every access.
- **Where does untrusted input become trusted data?** Checks scattered through the code let half-validated data act. Recommend parsing at the trust boundary into types that cannot hold invalid states, and rejecting the rest with a structured error.
- **What happens at ten times the load, or with a dependency ten times slower?** Unbounded queues, pools and result sets turn latency into an outage. Recommend bounded queues and pages, and fast rejection beyond capacity.
- **Can one request be followed end to end?** A correlation ID turns an incident into a query. Recommend structured logs carrying a request or trace ID, with secrets excluded.

## Foundations to reuse

Look for the house error type and error format, the HTTP client wrapper and its retry helper, the job framework with its retry and dead-letter settings, the authorization helper or policy layer, the validation or schema library, the logger and its standard fields, the tracing setup, the health endpoints, and any idempotency table or outbox already in place. Extend them, because a second retry helper or error shape splits one behaviour in two.

## The trade's words

- **Idempotency key**: a client-chosen ID that lets the server return the first result when a request is retried.
- **At-least-once delivery**: the queue may deliver a message again, so a consumer makes the second delivery change nothing.
- **Transactional outbox**: events written in the same transaction as the state change, then published by a relay.
- **Exponential backoff with jitter**: growing, randomised delays between retries, so clients do not retry in lockstep.
- **Retry budget**: a cap on the share of traffic that may be retries.
- **Load shedding**: refusing excess work early so accepted work stays fast.
- **Optimistic concurrency**: a write conditional on a version or ETag, which fails with a conflict instead of overwriting.
- **BOLA / IDOR**: broken object-level authorization, reaching another user's object by changing its ID.
- **Trust boundary**: the line where data from a less trusted source enters code that assumes it is valid.
- **Parse, don't validate**: one conversion at the boundary into types that cannot represent invalid input.
