# database-engineering — explore

## Posture

Protect invariants while code changes underneath: schemas outlive deploys by years, so reason in lock modes, row counts, engine version (PostgreSQL, MySQL, SQLite lock/rewrite differently), and query plans over ORM calls. Prioritise integrity, availability during change, realistic-volume performance, and restored backups. Scale by risk: small-table nullable column (constraint, brief lock, plan); large-table index, existing `NOT NULL`, or hot query (concurrent builds, separately validated constraints, realistic plans, lock timeout); hot-table rename/type change, large backfill, money, or drop (expand–contract across releases, parity check, timed restore first).

## Reflexes

- **Which invariant must the DB enforce?** App checks race; enforce with `NOT NULL`, `UNIQUE`, FKs, `CHECK` (keep app checks for readable errors).
- **What lock does DDL take, and what queues behind it?** Waiting exclusive locks stall reads; use short lock timeout + retries, concurrent indexes, `NOT VALID` → `VALIDATE`.
- **Do old and new app versions work on this schema?** Rolling deploys run both; use expand–contract across releases.
- **How many rows are touched, and does it rewrite?** Full rewrites or single-tx backfills cause outages; run throttled, resumable batches rehearsed at scale.
- **What is the plan on realistic data?** Empty tables hide seq scans; run `EXPLAIN (ANALYZE, BUFFERS)` at scale (in rolled-back tx for writes).
- **Which real queries need indexes, in what column order?** Composites serve leading columns only; index slow-query/code predicates and audit ORM logs for N+1s.
- **Which isolation level is needed?** Read Committed allows lost updates/write skew; use atomic updates, `ON CONFLICT`, `FOR UPDATE`, retrying whole txs on serialization/deadlocks.
- **When was a backup last restored, and how long did it take?** Run a timed scratch restore pre-launch and before destructive migrations.

## Foundations to reuse

Migration tooling/conventions (post-deploy, batched frameworks), linters (`strong_migrations`), constraints/indexes, slow-query log/`pg_stat_statements`, ORM logging/strict-loading, anonymised prod copy, separate DB roles, connection pooler/mode, backup config + last restore date.
