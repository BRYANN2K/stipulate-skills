# database-engineering — apply

## Method

1. **Inventory:** tables, row counts, write rate, indexes/constraints, consumers (services, jobs, BI, replicas), engine/version.
2. **Invariants & types:** enforce via constraints; pick safe types (PostgreSQL: identity columns, `timestamptz`, `numeric` for money, `text` + `CHECK`).
3. **Walking skeleton:** migration + read-write test on prod engine (stand-ins hide locks/types); run on empty DB, then realistic data.
4. **Expand–contract across deploys:** *Expand* (nullable columns/tables, concurrent indexes, `NOT VALID` FKs/`CHECK`s validated separately; `NOT NULL` via validated `CHECK`), *Migrate* (dual-write, throttled resumable batches outside one tx, parity counts + compared reads), *Switch* (move reads, stop old writes), *Contract* (ORM ignore, drop later). Set lock timeout + retries and statement timeout.
5. **Rehearse on copy:** anonymised prod-sized copy/restored backup under synthetic traffic; measure locks, duration, rewrites; run prior release tests on migrated schema.
6. **Measure queries:** `EXPLAIN (ANALYZE, BUFFERS)` at scale, compare estimated vs actual rows, index real predicates/sorts, audit ORM logs for N+1s.
7. **Concurrency:** deliberate isolation; atomic updates, `ON CONFLICT`, `FOR UPDATE`, `SKIP LOCKED`, consistent lock order, short txs, full-tx retries on serialization/deadlocks.
8. **Prove recovery pre-destruction:** backup type, RPO, RTO via timed scratch restore.
9. **Separate roles:** privileged migration role; non-DDL app role.

Beginners on unconstrained ORMs: recommend safe defaults + 1-line reasons, add linter, require pre-launch restore; experienced engineers: follow house tooling with compact lock/rewrite analysis and deploy sequence.

## Pitfalls

- Don't drop/rename in one deploy (ORM ignore → drop → clean up).
- Don't run strong-lock DDL without lock timeout + retries; waiting DDL queues queries.
- Don't build live indexes non-concurrently; drop leftover invalid indexes after failures.
- Don't add constraints directly on populated tables; use `NOT VALID` → `VALIDATE`.
- Don't run single-tx backfills; throttle checkpointed batches against locks, bloat, lag.
- Don't trust empty-table plans; check estimated vs actual rows at scale.
- Don't load ORM relations in loops; eager-load/join against N+1s.
- Don't use `OFFSET` for deep paging; use keyset pagination.
- Don't leave backup alerts unmonitored or restores untested (GitLab 2017: silent failures, rejected alerts).
