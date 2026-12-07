# backend-engineering — apply

## Method

1. **List effects and invariants.** Name the state the change writes and every outside effect: charge, email, message, file, call. Mark each one reversible, compensable or irreversible. The list tells you where idempotency and ordering matter.
2. **Draw the failure timeline for each effect.** Ask what happens if the process dies before the send, mid-processing, and after commit but before the reply. Answer each point with an idempotency key, natural-key deduplication, an outbox or a compensating action.
3. **Build the walking skeleton.** Send one request through the real path: parsing at the boundary, the per-object access check, the transaction, the response, and a log line carrying the request ID. Write its test first at the seam the project already uses, usually an HTTP-level or service-level test against the real database engine.
4. **Set transaction boundaries.** Local writes that must hold together commit in one transaction. Network calls stay outside it, sequenced between atomic phases that each record a recovery point, so a crash resumes instead of repeating.
5. **Bound every wait.** Give each outbound call a timeout, pass the remaining deadline downstream, retry only idempotent operations on retryable errors in a single layer, and bound queues, pages and payloads.
6. **Make concurrency explicit.** Use a unique constraint, a conditional update on a version, a short `SELECT … FOR UPDATE`, or `SKIP LOCKED` for job queues, whichever the store supports.
7. **Add one slice per failure.** After the happy path, add the duplicate, the timeout after commit, the concurrent writer, another user's object and malformed input. Each arrives as a test that fails before the fix.
8. **Instrument the path.** Emit structured logs with the request or trace ID, rate, errors and duration per endpoint and job, and for asynchronous work the queue depth and the age of the oldest message.

For a beginner, apply the framework's safe defaults and explain each in one sentence: why the key, why the timeout. Prefer one service, one relational database and one job queue. For an experienced engineer, read the house conventions first and extend them, list assumptions, and raise only deviations, with evidence.

## Pitfalls, stated as practice

- When an invariant spans requests, enforce it with a constraint or a conditional write, because a `SELECT` followed by an `INSERT` races.
- When code loads an object by ID, scope the query to the caller or check ownership before using it, because authentication at the route says nothing about this object. Cover lists, exports, nested routes, file downloads and jobs acting for a user, which bypass the handler's check most often.
- When a state change must emit an event, write both in one transaction, publish from the outbox and make consumers idempotent, because a crash between commit and publish loses or duplicates the message.
- When a transaction would wrap a network call, move the call outside, because a slow dependency then holds locks and connections until the database becomes the outage.
- When an error leaves the service, return a structured error with a stable code, a safe message and the request ID, and log the detail server-side, because clients branch on codes and stack traces leak internals.
- When an exception interrupts an access decision, deny, and when it interrupts an optional feature, degrade visibly, because an error path that skips the check grants access.
- When a worker can die mid-job, make the job reentrant and return it to the queue on shutdown, because queues redeliver and every deploy sends SIGTERM.
- When a health check tests dependencies, put them in the readiness probe and keep liveness to the process, because a database blip would otherwise restart every instance at once.
- When a rolling deploy runs two versions side by side, accept both payload shapes until the old version is gone, because both versions share the queue and the database.
