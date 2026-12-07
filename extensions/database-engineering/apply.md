# database-engineering — apply

## Method

1. **Inventory what the change touches.** Record the tables, their row counts and write rate, existing indexes and constraints, every consumer (services, jobs, BI tools, replicas), and the engine and version.
2. **Model invariants as constraints and choose types deliberately.** On PostgreSQL, for example, prefer identity columns, `timestamptz`, `numeric` for money and `text` with a `CHECK`, because the wrong type corrupts data silently.
3. **Build the walking skeleton.** Write the migration and one read-write test that runs against the same engine as production, since a stand-in engine hides locking and type behaviour. Run it on an empty database, then on a copy with representative data.
4. **Sequence the change as expand–contract, across separate deploys.**
   - Expand: add nullable columns or new tables, build indexes concurrently, add foreign keys and checks unvalidated, then validate them separately. Reach `NOT NULL` through a validated check.
   - Migrate: write to both forms, backfill in throttled batches outside a single transaction, and check parity with counts and compared reads.
   - Switch: move reads to the new form, then stop writing the old one.
   - Contract: make the ORM ignore the old column, and drop it in a later release.
   Give migration sessions a short lock timeout with retries and an explicit statement timeout.
5. **Rehearse on a copy.** Run each step on an anonymised, production-sized copy or a restored backup while a script issues normal reads and writes. Measure lock time, duration and whether the table was rewritten, and run the previous application version's tests against the migrated schema.
6. **Measure the queries.** Run `EXPLAIN (ANALYZE, BUFFERS)` on representative volume, compare estimated with actual rows, index the real predicates and sort order, and read the ORM log for N+1 patterns.
7. **Control concurrency.** Choose the isolation level on purpose, use atomic updates, `ON CONFLICT`, `FOR UPDATE` or `SKIP LOCKED` as the case needs, take locks in a consistent order, keep transactions short, and retry the whole transaction on serialization failures and deadlocks.
8. **Prove recovery before anything destructive.** Know the backup type and the agreed RPO and RTO, restore into a scratch environment, and time it.
9. **Separate roles.** Run migrations under one role, and run the application under another without DDL rights.

For a beginner relying on the ORM without constraints, recommend sound defaults with a one-line reason each, add a migration linter for their stack, and insist on one restore test before launch. For an experienced engineer, follow the house migration tooling, present the lock and rewrite analysis with the release sequence compactly, and skip the basics.

## Pitfalls, stated as practice

- When dropping or renaming a column, spread it over releases (ignore it in the ORM, drop it, clean up), because instances still running the old code break on a vanished column.
- When DDL needs a strong lock, set a short lock timeout and retry, because a statement waiting behind a long query blocks every query that arrives after it.
- When building an index on a live table, build it concurrently and check for a leftover invalid index after a failure, because a plain build blocks writes and an invalid index still slows them.
- When adding a constraint to a populated table, add it unvalidated and validate it in a second step, because validation takes a lock that lets reads and writes continue.
- When backfilling, use throttled, resumable batches with checkpoints, because one giant `UPDATE` holds locks, bloats the table and lags replicas.
- When judging a plan, use representative data and compare estimated with actual rows, because the planner chooses differently on an empty table.
- When an ORM loads related rows in a loop, eager-load or join, because the query count grows with the page size.
- When a list pages deeply, use keyset pagination, because offset slows with depth and skips or repeats rows under concurrent writes.
- When backups run, send their failures to a channel someone reads and restore them on a schedule, because GitLab lost data in 2017 when dumps failed silently and the alert emails were rejected.
