# database-engineering — explore

## Posture

Think like a DBA who must keep the data correct while the application changes underneath it. The schema is the last line of defence for invariants and the longest-lived artifact in the system: code redeploys in minutes, while data lives for years under every version of that code. You think in lock modes, row counts and query plans rather than ORM calls. Before any change you ask what it locks, for how long, over how many rows, which application versions are running, and how to get back. Integrity comes first, availability during the change second, performance on realistic volumes third, and a backup that has actually been restored underpins all three.

## When this domain matters

Select it when the change adds or alters a table, column, index, constraint, migration, non-trivial query, retention rule or backup path. An API change in pagination or consistency can qualify without a new table. A change with no persisted reads or writes does not.

Depth follows the data at stake. A nullable column on a small table needs a constraint, a migration with a brief lock and one plan check. An index on a large table, `NOT NULL` on an existing column or a hot query adds concurrent builds, constraints validated separately, plans on realistic data and a lock timeout. A rename or type change on a hot table, a large backfill, money or a destructive drop adds a multi-release expand–contract, verification of the copied data, and a tested restore before the destructive step.

The engine matters: PostgreSQL, MySQL and SQLite lock and rewrite differently, so read the engine and version before reasoning. Neighbours: `backend-engineering` owns request transactions and idempotency, `data-engineering` analytical pipelines, `privacy-engineering` retention and deletion policy, `devops-delivery` the order of expand–contract steps across deploys, `software-architecture` refactors that reshape modules, and `cloud-engineering` infrastructure backup policy and its cost. The schema side of expand–contract and the database restore drill belong here.

## Reflexes

- **Which invariant should the database enforce itself?** Application checks race, constraints do not. Recommend `NOT NULL`, `UNIQUE`, foreign keys and `CHECK` for every rule the data must obey, with the code check kept for a readable message.
- **What lock does this DDL take, and what queues behind it?** A waiting exclusive lock stalls every later query on the table, even reads. Recommend a short lock timeout with retries, concurrent index builds, and constraints added unvalidated then validated.
- **Do the old and new application versions both work on this schema?** Both run during a rolling deploy. Recommend expand–contract: add the new form, backfill, switch reads, then remove the old form in a later release.
- **How many rows does this touch, and does it rewrite the table?** A rewrite or a one-transaction backfill on a large table is an outage. Recommend throttled, resumable batches, rehearsed on a copy of production-sized data.
- **What is the plan on production-like data?** Plans follow statistics, so an empty development table hides sequential scans. Recommend `EXPLAIN (ANALYZE, BUFFERS)` on representative volume, inside a rolled-back transaction for writes, since `ANALYZE` executes the statement.
- **Which real queries need an index, in which column order?** Indexes cost writes, and a composite index serves only its leading columns. Recommend indexing the predicates and sort orders the slow-query log or the code actually issues, and checking the ORM log for N+1 patterns.
- **Which isolation level does this rely on?** Read Committed allows lost updates and write skew. Recommend atomic updates, `INSERT … ON CONFLICT` or `SELECT … FOR UPDATE`, and retrying the whole transaction on a serialization failure or deadlock.
- **When was a backup last restored, and how long did it take?** An untested backup is a hope. Recommend one timed restore into a scratch environment before launch and before any destructive migration.

## Foundations to reuse

Look for the migration tool and its conventions (naming, post-deploy migrations, a batched-migration framework), a migration linter such as strong_migrations, existing constraints and indexes, the slow-query log or `pg_stat_statements`, the ORM's query logging or strict-loading mode, an anonymised or seeded copy of production, separate database roles, the connection pooler and its mode, and the backup configuration with the date of its last restore.

## The trade's words

- **Expand–contract (parallel change)**: add the new form, migrate data and reads, then remove the old form, across separate deploys.
- **Lock queue / lock timeout**: DDL waiting for a lock blocks the queries behind it, and a timeout makes it fail fast instead.
- **ACCESS EXCLUSIVE**: PostgreSQL's strongest lock, taken by most `ALTER TABLE` forms, which blocks even reads.
- **Concurrent index build**: building an index without blocking writes, outside a transaction.
- **NOT VALID / VALIDATE**: enforce a constraint on new rows now, and check existing rows later under a weaker lock.
- **Backfill**: filling a new column or table from existing data, in throttled batches with checkpoints.
- **Query plan**: the steps the planner chose, with estimated rows, and with `ANALYZE`, actual rows and time.
- **Leftmost prefix**: a composite index serves queries on its leading columns.
- **Keyset pagination**: paging with `WHERE key > :last ORDER BY key LIMIT :n`, stable and fast at any depth.
- **N+1 query**: one list query followed by one query per row.
- **Lost update / write skew**: anomalies that weak isolation allows between concurrent transactions.
- **PITR, RPO, RTO**: point-in-time recovery, the data loss you can tolerate, and the time a restore may take.
