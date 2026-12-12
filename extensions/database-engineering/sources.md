# database-engineering — sources

Accessed 2026-12-06 unless noted. PostgreSQL links point to the current manual (version 19 at access). The phase files are Stip's synthesis of these sources, which do not endorse it.

- PostgreSQL documentation: [ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html), [CREATE INDEX](https://www.postgresql.org/docs/current/sql-createindex.html), [Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html), [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html), [Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html), [Backup and Restore](https://www.postgresql.org/docs/current/backup.html). Lock levels, rewrites, `NOT VALID`, concurrent builds, isolation anomalies and retries, plans, backup types.
- [Don't Do This](https://wiki.postgresql.org/wiki/Don%27t_Do_This) — PostgreSQL wiki. Type choices.
- *Use The Index, Luke* — Markus Winand: [concatenated keys](https://use-the-index-luke.com/sql/where-clause/the-equals-operator/concatenated-keys), [functions](https://use-the-index-luke.com/sql/where-clause/functions), [no offset](https://use-the-index-luke.com/no-offset). Column order, expression indexes, keyset pagination.
- [ParallelChange](https://martinfowler.com/bliki/ParallelChange.html) — Danilo Sato, martinfowler.com. Expand, migrate, contract.
- [Online migrations at scale](https://stripe.com/blog/online-migrations) — Jacqueline Xu, Stripe. Dual writes and verification of compared reads.
- [Avoiding downtime in migrations](https://docs.gitlab.com/development/database/avoiding_downtime_in_migrations/) — GitLab. Multi-release drops, lock retries, batched background migrations.
- [strong_migrations](https://github.com/ankane/strong_migrations) — Andrew Kane. Dangerous operations, lock timeouts, batched backfills.
- [Postmortem of database outage of January 31](https://about.gitlab.com/blog/2017/02/10/postmortem-of-database-outage-of-january-31/) — GitLab, 2017. Untested backups and rejected alerts.
- [Active Record Query Interface](https://guides.rubyonrails.org/active_record_querying.html) — Rails Guides. Eager loading and strict loading against N+1.
- [Designing Data-Intensive Applications, second edition](https://martin.kleppmann.com/2026/03/24/designing-data-intensive-applications-2e.html) — Kleppmann and Riccomini. Vocabulary of isolation anomalies.
- [Atomic Commit In SQLite](https://www.sqlite.org/atomiccommit.html) — SQLite. Locking and rollback in SQLite. Accessed 2026-09-07.
- [Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html) — OWASP. Least-privilege roles. Accessed 2026-09-07.

The writing approach adapts Matt Pocock's `writing-for-agents` skill from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT).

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
