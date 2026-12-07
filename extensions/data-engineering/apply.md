# data-engineering — apply

## Method

1. **Map the flow.** Record each source's owner and delivery mode (file, API, change data capture, stream), the landing location, the transformations, the outputs and their consumers. Declare the grain and key of every output, and plan to read from a replica, a change-data-capture feed or an export so analytical work stays off the transactional primary.
2. **Build the walking skeleton.** Take one source through raw landing to one output for one window, with key tests and a rerun test: run the window twice and compare row count, key set and totals. Write that rerun test before the transformation logic grows.
3. **Land raw data immutably.** Append partitions by ingestion time, with load metadata such as batch ID, source file and load time, so any output can be recomputed after a logic fix.
4. **Write pure, idempotent tasks.** Each task reads the partitions fixed by its run's data interval and overwrites the matching output partition, through `INSERT OVERWRITE`, delete-then-insert in one transaction, or `MERGE` on a unique key. Pass the interval in from the orchestrator rather than calling `now()` or reading "latest".
5. **Handle late and duplicate data.** Merge on a unique key for mutable sources and overwrite partitions for immutable events. Reprocess a lookback window for late rows and deduplicate on the source key keeping the latest version. For streams, set the watermark, the allowed lateness and the policy for rows beyond it.
6. **Agree the contract.** Settle schema, meaning, freshness and owner with the producer, choose a compatibility mode, enforce shape when the model builds and content after it builds.
7. **Gate quality.** Test keys, accepted values, relationships, freshness and volume against history. For critical tables, write to a staging table or branch, audit it, then publish atomically.
8. **Reconcile and quarantine.** Compare counts and sums with the source per partition, and route invalid rows to a quarantine table with the reason.
9. **Record lineage.** Emit, per run, the input datasets and the partitions written, from the orchestrator rather than by hand.
10. **Backfill deliberately.** Fix the window, chunk and rate-limit the work, estimate its cost first, and verify the result by reconciliation.

For a beginner who writes a script that appends "today", show the rerun test ("run it twice: does revenue double?") and explain grain with their own table. Recommend a managed warehouse with SQL transformations and built-in tests before streaming or a lakehouse. For an experienced engineer, follow the stack's layering, naming and test framework, speak in its terms, and spend attention on late data, schema drift and backfill cost.

## Pitfalls, stated as practice

- When a task can be retried or backfilled, scope it to a partition and overwrite that partition, because the orchestrator will rerun it and appends duplicate.
- When a bug is found in a transformation, recompute from the kept raw inputs, because asking the source to resend history is slow or impossible.
- When a table mixes events and daily summaries, split it by grain, because mixed grains double count.
- When a window aggregates events, window on event time with an explicit lateness policy, because a watermark set too early publishes wrong numbers and one set too late delays them.
- When an incremental model has no unique key, add one before enabling merges, because a merge without a key behaves as an append.
- When the transformation logic changes, plan a full refresh or a bounded backfill, because old partitions keep the old logic and diverge from new ones.
- When a row fails validation, quarantine it with a reason and count it, because a silent drop makes totals wrong without an error.
- When a producer wants to change a schema, roll it out under the agreed compatibility mode, because producers and consumers deploy independently.
- When an analytical query is slow on the primary, move it to a replica or the warehouse, because tuning it in place still competes with user traffic.
