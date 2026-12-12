# data-engineering — sources

Accessed 2026-12-06 unless noted. The phase files are Stip's synthesis of these sources, which do not endorse it.

- [The Data Engineering Lifecycle and Undercurrents, 4 Years Later](https://joereis.substack.com/p/the-data-engineering-lifecycle-and) — Joe Reis, 2026. The lifecycle and its undercurrents, from *Fundamentals of Data Engineering* (Reis and Housley, O'Reilly, 2022).
- [Functional Data Engineering](https://maximebeauchemin.medium.com/functional-data-engineering-a-modern-paradigm-for-batch-data-processing-2327ec32c42a) — Maxime Beauchemin, 2018. Pure tasks, immutable partitions, the persistent staging area. Not fetched directly; cross-checked through summaries.
- [Streaming 101](https://www.oreilly.com/radar/the-world-beyond-batch-streaming-101/) and [Streaming 102](https://www.oreilly.com/radar/the-world-beyond-batch-streaming-102/) — Tyler Akidau. Event time, watermarks, allowed lateness.
- [Grain](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/grain/) — Kimball Group. Grain as a binding contract.
- dbt documentation: [incremental models](https://docs.getdbt.com/docs/build/incremental-models), [data tests](https://docs.getdbt.com/docs/build/data-tests), [model contracts](https://docs.getdbt.com/docs/mesh/govern/model-contracts). Unique keys, full refresh, generic tests, shape versus content checks.
- [Best Practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html) — Apache Airflow. Tasks as transactions, data-interval partitions, no `now()`, no local files between workers.
- [Schema Evolution and Compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html) — Confluent. Compatibility modes and upgrade order.
- [Branching and Tagging](https://iceberg.apache.org/docs/latest/branching/) — Apache Iceberg. Audit branches for write-audit-publish.
- [Open Data Contract Standard](https://bitol-io.github.io/open-data-contract-standard/latest/) — Bitol. Sections of a data contract.
- [Object Model](https://openlineage.io/docs/spec/object-model/) — OpenLineage. Jobs, runs and datasets. Accessed 2026-09-07.
- [File Format Versions](https://parquet.apache.org/docs/file-format/versions/) — Apache Parquet. Reader compatibility of newer format features. Accessed 2026-09-07.

The writing approach adapts Matt Pocock's `writing-for-agents` skill from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT).

## The trade's words

- **Grain**: what one row of a table represents.
- **Idempotent task**: a task whose rerun on the same inputs produces the same output.
- **Partition overwrite**: replacing a whole partition on each run instead of appending to it.
- **Persistent staging area**: an immutable landing zone for raw data, kept so outputs can be recomputed.
- **Data interval**: the window of time a scheduled run is responsible for.
- **Event time / processing time**: when something happened, and when the pipeline saw it.
- **Watermark / allowed lateness**: an estimate of how complete the data is, and how late a row may still be accepted.
- **Backfill**: recomputing past windows.
- **Change data capture**: streaming row changes from a database's log.
- **Data contract**: an agreed schema, meaning, quality, freshness and owner between producer and consumer.
- **Write-audit-publish**: write to a staging location, test it, then publish atomically.
- **Lineage**: the graph of datasets, jobs and runs that produced a value.
