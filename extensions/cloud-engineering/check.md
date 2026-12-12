# cloud-engineering — check

## Review lens

Check what survives a bad day: deleted table, leaked key, runaway loop, lost zone. Acceptable work provisions resources; good work provisions from code with zero drift, enforces narrow identities, restores within RTO/RPO, caps cost, and tears down cleanly.

## Observations that count as evidence

- Live backup settings (PITR, RPO-matched retention, separate-account copies where agreed) + dated restore record (`database-engineering` drill for DBs).
- Live plan showing zero unexpected changes; second apply changing nothing.
- Forbidden action denied (dev creds writing prod; workload reading out-of-scope bucket).
- Identity listing confirming zero long-lived keys where roles/federation exist.
- Deletion protection verified on live stateful resources.
- Configured budget alert (with recipient) and hard limit/spend cap.
- Automated cert renewal and expiry monitor active.
- Inventory showing owner tags on every resource, all in code or documented exceptions.

*Does not count:* unapplied IaC files, backup schedules without restores, policies without a denied request, diagrams unreconciled with live inventory.

## Failure path to exercise

Cloud breaks at recovery, access edges, and cost limits: restore latest backup and query it, execute a forbidden action per new identity, destroy/rebuild non-prod from code, verify what halts runaway scaling before the bill does.

## Candidate criteria

- `<data store>` has deletion protection, PITR meeting `<RPO>`, backups retained for `<period>`.
- Dev/agent creds are denied writing to prod `<resources>`.
- `<environment>` provisions from code; second apply reports zero changes.
- Zero workloads or CI jobs use long-lived access keys.
- Spending alerts at `<threshold>` to `<owner>`, and `<hard limit>` caps `<service>`.
- Created resources carry owner/purpose tags and tear down via `<teardown command>`.

## Limits

Zone outages, billing-cycle costs, and provider incidents require live traffic/time and stay `unverified` with reason. Human-only steps (accounts, billing, domains) verify via visible outcomes like DNS resolution or valid TLS certs.
