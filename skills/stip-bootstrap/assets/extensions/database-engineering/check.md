# database-engineering — check

## Review lens

Read migrations as a timeline: per-step lock mode, measured lock time on realistic data, prior-release compatibility, plus invariant-to-constraint and critical-query-to-plan mappings. Acceptable work migrates and passes tests; good work proves short locks on prod-sized copies, constraints under concurrent writers, intended index plans, and a timed restore.

## Observations that count as evidence

- Concurrent two-writer test showing the constraint rejects the second violation.
- Prod-sized copy rehearsal reporting per-step exclusive-lock time, duration, and zero unwanted rewrites.
- Prior release's tests passing against migrated schema.
- Backfill parity check (counts, checksums, sampled values) with zero unexplained deltas.
- `EXPLAIN ANALYZE` on realistic data proving index use and latency, plus N+1-free query logs.
- Scratch restore completed with measured duration vs RTO.
- App DB role failing to execute DDL.

Not evidence: migration file alone, empty-DB pass, `EXPLAIN` without `ANALYZE` cited as timing, green backup job without restore.

## Failure path to exercise

Rehearse on a prod-scale copy under synthetic reads/writes measuring blocked-query time to catch empty-DB traps locking/rewriting hot tables, and run prior release's tests against the migrated schema pre-deploy.

## Candidate criteria

- Each [table] migration step on a [size/source] copy holds exclusive locks ≤ [duration] with no rewrite.
- Previous app release passes its test suite on migrated schema.
- Concurrent writes violating [invariant] yield one success and one constraint error.
- [Column] backfill is resumable with matching parity counts and sampled values.
- [Critical query] uses [index] on realistic data within [latency].
- Scratch restore on [date] completed within [RTO].

## Limits

Agents cannot observe real production volume, live migration traffic, real replica lag, or full-size restores without a copy; keep those `unverified` with that reason until measured in target environments.
