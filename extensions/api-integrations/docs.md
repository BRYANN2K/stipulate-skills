# api-integrations — docs

## Readers and their needs

- **The developer who maintains the integration** needs the provider and pinned API version, where the adapter lives, the failure table per operation, the known differences between sandbox and production, and how to run the contract test and the sandbox check. Keep anonymised request and response examples that were actually exercised.
- **The client developer of an API we expose** needs a reference generated from the spec, the error format with its stable codes, the pagination and idempotency rules, the versioning and deprecation policy, and a changelog. Every example in it should be one that ran.
- **The operator on call** needs a runbook per provider: how to switch the integration off or into degraded mode, how to rotate API keys and webhook secrets without downtime, how to replay missed events from the provider, how to reconcile our records with theirs, and which signals show health (rate, errors by code, latency, 429s, webhook backlog). Each step gives the command and how to confirm it worked.
- **The future maintainer** needs the provider's deprecation dates tracked where the team will see them, and a decision record when the change chose between polling and webhooks, a thin or full event, or a direct call and a queue.

Credentials, secrets and personal data stay out of every example.
