# api-integrations — check

## Review lens

Open the adapter: each op centralises classification, timeout, retry policy, and error map. Read webhook flow in order: verify, record ID, ack, process. Acceptable work calls the provider and handles one error; good work survives lost replies, duplicate/reordered events, forged requests, and rate limits, tracing logs to provider request IDs.

## Observations that count as evidence

- Replaying a write with same key yields one effect and identical response; as provider, mismatched payloads fail.
- Duplicate webhooks and reordered pairs reach correct state.
- Bad signatures or stale timestamps fail with zero side effects.
- On 429, client obeys `Retry-After` within quota; timeouts yield defined user outcomes.
- Contract tests pass against fixtures/consumer contracts matching a dated sandbox run.
- Exposed APIs pass CI breaking-change checks or ship a new version with migration notes.
- Secret-store creds have minimal scopes, sandbox/live keys differ, logs hold zero secrets.

*Does not count:* mocks alone, installed SDK, one sandbox 200, provider docs—only exercised exchanges prove behaviour.

## Failure path to exercise

Test **repeated/reordered webhooks**: resend a signed stored event (CLI or fixture) and deliver reversed pairs ("updated" before "created") confirming zero duplicates or stale overwrites. Test **lost write replies**: time out post-commit and retry with same key.

## Candidate criteria

- Delivering `[event]` twice or out of order with `[other event]` leaves one `[effect]` and right state.
- Invalid-signature or stale-timestamp webhooks fail with zero side effects.
- Retrying `[write]` post-timeout reuses key and creates one `[effect]`.
- On 429, client waits per `Retry-After`, shows `[user outcome]`, loses no requests.
- Contract tests for `[operations]` pass fixtures and sandbox on `[date]`.
- Live keys/webhook secrets exist only in prod; zero credentials in logs.

## Limits

Agents exercise sandboxes, fixtures, and replays, not live retries, prod quotas, outages, or live rotations; live-only criteria stay `unverified` with reason.
