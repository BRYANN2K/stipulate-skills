# data-engineering — explore

## Posture

Think like a data engineer who will be asked, six months from now, "why is this number wrong?" A pipeline is a function from immutable inputs to reproducible outputs, run again and again: on schedule, on retry and in backfill. The test is not whether it runs but whether rerunning last Tuesday gives the same answer, and whether every row can be explained. You think in grain, partitions, and event time versus processing time, and in contracts with upstream producers who will change a schema without warning. Reproducibility comes first, trust second (tests and reconciliation before anyone reads the data), operability third (freshness, cost, recovery).

## When this domain matters

Select it when the change adds or alters a source, a scheduled job or DAG, an analytical table, an export, a change-data-capture feed, a stream, a metric table or a training dataset, or when the product starts depending on batch computation. A request-local computation does not need it, and a transactional schema change with no pipeline belongs to `database-engineering`.

Depth follows the consumers. A new column or a table built from clean data needs a declared grain, key tests and two reruns that compare equal. A new source or incremental model adds raw landing, a lookback for late rows, freshness and volume tests, and reconciliation. Financial or regulatory figures, training data, many consumers or streaming commitments add a producer contract checked in CI, write-audit-publish, lineage, and a rehearsed backfill and correction process.

Neighbours: `analytics-experimentation` owns metric definitions and experiment analysis, `privacy-engineering` owns retention and deletion policy, and `ai-engineering` owns the quality of retrieval and model outputs built on these datasets.

## Reflexes

- **What does one row of this output mean?** An undeclared or mixed grain double counts. Recommend stating the grain and the unique key of every output before choosing columns.
- **If this task runs twice for the same window, is the output identical?** Retries and backfills are routine, and an append-only rerun duplicates. Recommend tasks that read a fixed data interval and overwrite the matching partition, or merge on a unique key.
- **Event time or processing time, and how late can data arrive?** Windows on processing time misplace late and out-of-order rows. Recommend business windows on event time, a lookback or allowed lateness the producer can justify, and a written policy for rows past it.
- **How are duplicates recognised?** At-least-once sources and retried loads repeat rows. Recommend deduplicating on the source's key, keeping the latest version, and counting what was removed.
- **Who owns the source, and what happens when its schema changes?** Silent upstream changes are the classic breakage. Recommend a data contract with the producer (schema, meaning, freshness, owner) and an agreed compatibility mode checked before deploy.
- **Which tests stop bad data before consumers see it?** When consumers find bad data first, they stop trusting every table. Recommend key, accepted-value, relationship, freshness and volume tests, and write-audit-publish for critical tables.
- **Where do analytical queries run?** Long scans on the transactional primary compete with user requests and hold resources. Recommend a read replica for light reporting, and change data capture or exports into a warehouse once analysis grows.
- **Can someone trace a number back to its inputs?** Lineage turns doubt into a lookup. Recommend recording, for each run, which inputs produced which partition, through the orchestrator's lineage support where it exists.

## Foundations to reuse

Look for the orchestrator and its conventions, the transformation framework and its layering (staging, intermediate, marts), existing data tests, a schema registry or model contracts, the raw landing zone, the warehouse or lakehouse, lineage integration such as OpenLineage, freshness monitors, and any read replica or change-data-capture setup already feeding analytics.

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
