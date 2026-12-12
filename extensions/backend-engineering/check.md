# backend-engineering — check

## Review lens

Start with effects: confirm what makes repeats harmless and bounds waits. Trace one object ID from request to query confirming caller ownership. Acceptable work passes happy path + one failure; good work proves tested outcomes for duplicates, races, slow dependencies, and cross-user access, with full request traceability.

## Observations that count as evidence

- Mutation replayed with same idempotency key (or redelivered message) counts one effect.
- Crash between commit and reply followed by retry loses and duplicates nothing.
- Concurrent requests contending for one invariant: one succeeds, loser gets typed conflict.
- Injected dependency delay yields bounded latency and defined error.
- Valid-session request for another user's object denied with no data across list, export, download routes.
- Malformed input returns structured error + stable code before business logic runs.
- Single correlation ID across every log line of a request/job; zero secrets logged.

*Does not count:* responding endpoint, happy-path tests alone, retry decorator in code, isolated log line—only exercised paths prove behaviour.

## Failure path to exercise

Test **lost reply**: fail post-commit via fixture, retry with same key, count effects. Test **object swap**: replay user A's request with user B's object ID across every loading route (lists, exports, downloads) and verify denial.

## Candidate criteria

- Replaying `[operation]` with same key creates one `[effect]` and equivalent response, verified by count.
- Requests for another user's `[object]` fail with no data on every loading route.
- Dependency timeout returns `[defined error]` with no partial state.
- Concurrent `[operations]` on `[resource]` preserve `[invariant]` and return conflict to loser.
- Schema-invalid input fails at boundary with `[code]`; request ID in response and logs.
- Shutdown-interrupted jobs redeliver and complete once.

## Limits

Live traffic, overload, and dependency outages stay `unverified` with reason until measured in prod (goodput, latency SLOs, incident recovery).
