# cloud-engineering — check

## Review lens

Look at what survives a bad day: a deleted table, a leaked key, a runaway loop, a lost zone. Acceptable work provisions the resources. Good work provisions them from code without drift, grants narrow identities, restores data within the agreed RTO and RPO, caps cost, and can tear everything down.

## Observations that count as evidence

- Backup settings read from the live resources (point-in-time recovery, retention against the RPO, copies in a separate account where agreed), and a dated restore record, which for databases comes from `database-engineering`'s drill.
- A plan against the live environment showing no unexpected changes, and a second apply changing nothing.
- A forbidden action returning access denied, such as a development credential writing to production or a workload reading a bucket outside its job.
- An identity listing showing no long-lived access keys where roles or federation are available.
- Deletion protection read from the live resources.
- A budget alert and a hard limit as configured, with the alert's recipient.
- Certificate renewal automation and an expiry monitor in place.
- An inventory in which every resource has an owner tag and appears in code or in a documented exception list.

What does not count: an IaC file that was never applied, a backup schedule without a restore, a policy document without a denied request, or an architecture diagram never compared with the inventory.

## The failure path to exercise

Cloud work usually breaks at recovery and at the edges of access and cost. Exercise those edges. Restore the latest backup and query it. Try a forbidden action with each new identity. Destroy and rebuild a non-production environment from code. Check what stops a runaway scaling event before the bill does.

## Candidate criteria

Shapes the contract can adopt as `AC-n`:

- <data store> has deletion protection, point-in-time recovery meeting <owner's RPO>, and backups retained for <agreed period>.
- Development and agent credentials cannot write to production <resources>; the attempt is denied.
- <environment> is created from code, and a second apply reports no changes.
- No workload or CI job uses a long-lived access key.
- Spending has an alert at <owner's threshold> that reaches <owner>, and <hard limit> caps <service>.
- Every resource this change creates carries owner and purpose tags and is removed by <teardown command>.

## Limits

An agent can test a restore and a denied request outside production. Zone failures, real cost over a billing period and provider incidents need time or production traffic. Report those as `unverified` with the reason. Human-only steps, such as accounts, billing and domain registration, are verified by their visible result, for example DNS resolving or a certificate being valid.
