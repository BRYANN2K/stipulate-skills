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
