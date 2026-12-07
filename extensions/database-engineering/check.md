# database-engineering — check

## Review lens

Read the migration as a timeline. For each step, ask which lock it takes, how long it held that lock on realistic data, and whether the previous application version still works afterwards. Then map each invariant to the constraint that enforces it, and each critical query to its plan. Acceptable work migrates cleanly and passes its tests. Good work shows short measured locks on a production-sized copy, constraints holding under concurrent writers, plans that use the intended index, and a restore that was timed.

## Observations that count as evidence

- A test with two concurrent writers shows the constraint rejecting the second violation.
- A rehearsal on a production-sized copy reports the exclusive-lock time of each step, the total duration and whether a rewrite happened.
- The previous application version's tests pass against the migrated schema.
- A backfill parity check (row counts, checksums, a sampled comparison) shows no unexplained difference.
- `EXPLAIN ANALYZE` on representative data shows the intended index and the time measured, and the request's query log shows no N+1 pattern.
- A restore into a scratch environment completed, with its duration recorded against the agreed RTO.
- The application role fails to run DDL.

A migration file, a migration that passed on an empty database, an `EXPLAIN` without `ANALYZE` offered as a timing, or a backup job reporting success without a restore do not establish safety, performance or recoverability.

## The failure path to exercise

The usual break is the migration that passes on an empty database, then locks or rewrites a hot table in production while every request queues behind it. Exercise it on a copy with production-scale rows while a script issues normal reads and writes, and measure how long those queries were blocked. The second break is the old code meeting the new schema: run the previous release's tests against the migrated database before the deploy that needs it.

## Candidate criteria

Shapes the contract can adopt, filled in for the change:

- Each step of the [table] migration, rehearsed on a copy of [size or source], holds an exclusive lock for no longer than [agreed duration] and does not rewrite the table.
- The previous application release passes its test suite against the migrated schema.
- Two concurrent writes that would violate [invariant] result in one success and one constraint error.
- The backfill of [column] is resumable, and the parity check shows equal counts and matching sampled values.
- [Critical query] uses [index] on representative data and runs within [agreed latency].
- A backup restored into a scratch environment on [date] completed within [agreed RTO].

## Limits

An agent can rehearse on copies it is allowed to create and measure plans on data it can reach. It cannot observe production volume, live traffic during the real migration, real replication lag or a full-size restore when no copy is available. Criteria that depend on them stay `unverified` until they are measured in the target environment, with that reason recorded.
