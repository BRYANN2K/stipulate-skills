# backend-engineering — check

## Review lens

Start with the effects. For each write or outside call, find what makes a repeat harmless and what bounds the wait. Then follow one object ID from the request to the query, and confirm that the caller's ownership is checked on the way. Acceptable work passes the happy path and one failure. Good work shows the duplicate, the race, the slow dependency and another user's object each producing a defined, tested outcome, and one request can be followed through the logs.

## Observations that count as evidence

- A test replays a mutation with the same idempotency key, or redelivers a message, and counts exactly one effect.
- A test fails the process between commit and reply, retries, and finds nothing lost or duplicated.
- Two concurrent requests contend for one invariant: one succeeds and the other receives a typed conflict.
- An injected delay on a dependency yields a bounded response time and a defined error.
- A request with a valid session for another user's object returns the project's denial and no data. The same test covers list, export and download routes.
- Malformed input returns a structured error with a stable code before it reaches the business logic.
- One correlation ID appears on every log line of a request or job, and a search of the logs finds no secret.

A responding endpoint, a green happy-path test, a retry decorator in the code or an isolated log line do not establish idempotency, recovery or authorization. Reading code supports a finding, and an exercised path proves the behaviour.

## The failure path to exercise

The usual break is the lost reply. The server commits, the response never arrives, the client retries, and the effect happens twice. Exercise it with a fixture that fails after commit and a retry carrying the same key, then count the effects. The second usual break is the object swap. Replay a request made by user A with the ID of an object owned by user B, on every route that loads that object, and observe the denial.

## Candidate criteria

Shapes the contract can adopt, filled in for the change:

- Replaying [operation] with the same idempotency key produces one [effect] and an equivalent response, shown by a test that counts effects.
- A request by one user for another user's [object] is denied and returns no data, on every route that loads it.
- When [dependency] does not answer within its configured timeout, [operation] returns [defined error] and leaves no partial state.
- Two concurrent [operations] on the same [resource] keep [invariant] true, and the losing request receives a conflict error.
- Input that violates [schema] is rejected at the boundary with error code [code], and the request ID appears in both the response and the logs.
- A job interrupted by shutdown is delivered again and completes exactly once.

## Limits

An agent can exercise these paths in tests and in a local or staging environment. It cannot observe real production traffic, real overload or a real dependency outage. Criteria about goodput under load, latency objectives or recovery during an incident stay `unverified` until someone measures them in the target environment, with that reason recorded.
