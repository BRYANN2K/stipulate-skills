# backend-engineering — docs

## Readers and their needs

- **The next developer** needs the invariants and where each is enforced, the list of effects with the mechanism that makes each one safe to repeat, the transaction boundaries, and the configuration each component reads (timeouts, pool sizes, retry settings) with where each value comes from. Keep this next to the code it governs, or in the service README, so it changes with the code.
- **The client developer** on the front end, the mobile app or another service needs the error format and its stable codes, which operations accept an idempotency key and how long a key is honoured, and which responses are safe to retry.
- **The operator on call** needs a runbook: how to replay or discard dead-lettered messages, how to switch the feature off, how to find and reconcile duplicate effects, and which signals show health (rate, errors, duration, queue depth, age of the oldest message). Each step gives the command and how to confirm it worked.
- **The future maintainer weighing a redesign** needs a short decision record whenever the change chose a consistency trade-off, such as an outbox over a direct publish, or at-least-once delivery with idempotent consumers. The record names the alternatives and why they lost.

Objectives and alerts belong to `sre-operations`, the delivery pipeline to `devops-delivery`, and the access model to `identity-access`. Point to the project's documents for those topics rather than restating them.
