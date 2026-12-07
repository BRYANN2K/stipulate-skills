# api-integrations — check

## Review lens

Open the adapter first. Each operation should show its classification, timeout, retry policy and error mapping in one place. Then read the webhook handler in order: verify, record the event, acknowledge, process. Acceptable work calls the provider successfully and handles one error. Good work survives the lost reply, the duplicate and reordered event, the forged request and the rate limit, and it can trace one user action from our logs to the provider's request ID.

## Observations that count as evidence

- Replaying a write with the same idempotency key yields one effect and the same response. As a provider, a different payload under that key is rejected.
- A duplicated webhook and a reordered pair of events reach the correct final state in a test.
- A webhook with a bad signature or a stale timestamp is rejected, and no side effect follows.
- Under 429 responses, the client waits as `Retry-After` asks and stays within quota, and a timeout produces a defined user outcome.
- The contract test runs against recorded fixtures or consumer contracts, and a dated run against the provider's sandbox agrees with them.
- When exposing an API, a breaking-change check on the spec passes in CI, or the change ships as a new version with migration notes.
- Credentials come from the secret store with minimal scopes, sandbox and live keys differ, and a search of the logs finds no secret.

A passing mock, an installed SDK, a single 200 from the sandbox or the provider's documentation do not establish the integration's behaviour. They show intent, and only an exercised exchange shows behaviour.

## The failure path to exercise

The usual break is the repeated webhook. The provider delivers the same event twice, or delivers "updated" before "created", and the handler applies the effect twice or keeps stale state. Exercise it by resending a stored event with a valid signature, using the provider's CLI or a signed fixture, and by delivering two events in reverse order. Then exercise the lost reply on a write: a fixture that times out after the provider committed, followed by a retry with the same key.

## Candidate criteria

Shapes the contract can adopt, filled in for the change:

- Delivering the [event] webhook twice, or out of order with [other event], leaves exactly one [effect] and the correct final state.
- A webhook with an invalid signature or a timestamp outside the provider's tolerance is rejected and causes no effect.
- Retrying [write] after a timeout reuses the idempotency key and produces one [effect] at the provider.
- When the provider returns 429, the client waits as instructed and [user outcome] is shown, with no request lost.
- The contract test for [operations] passes against recorded fixtures and against the sandbox on [date].
- Live keys and the live webhook secret exist only in the production environment, and no credential appears in logs.

## Limits

An agent can exercise the sandbox, recorded fixtures and local replays. It cannot observe live retry behaviour, production rate limits, the provider's outages or a rotation of live credentials. Criteria that depend on them stay `unverified` until someone observes them in production, with that reason recorded.
