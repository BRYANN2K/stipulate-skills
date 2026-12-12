# data-engineering — explore

## Posture

Design for the question "why is this number wrong?" six months later: pipelines are pure functions from immutable inputs to reproducible outputs across schedules, retries, and backfills. Prioritise reproducibility, trust (tests/reconciliation before reads), and operability (freshness, cost, recovery), thinking in grain, partitions, event vs processing time, and upstream contracts. Scale to consumers: clean column/table (declared grain, key tests, two equal reruns); new source/incremental model (raw landing, late-row lookback, freshness/volume tests, reconciliation); financial/regulatory figures, training data, many consumers, or streaming (CI producer contracts, write-audit-publish, lineage, rehearsed backfills).

## Reflexes

- **What does one row mean?** Mixed/undeclared grain double-counts; declare grain and unique key before picking columns.
- **Does rerunning a window yield identical output?** Retries/backfills duplicate appends; read a fixed data interval and overwrite the partition or merge on unique key.
- **Event time or processing time, and how late can rows arrive?** Window on event time with producer-justified lookback/allowed lateness and a written policy for later rows.
- **How are duplicates recognised?** At-least-once sources repeat rows; deduplicate on source key keeping latest and count removals.
- **Who owns the source, and what happens on schema drift?** Agree a producer contract (schema, meaning, freshness, owner) with CI-checked compatibility mode.
- **Which tests block bad data before reads?** Run key, accepted-value, relationship, freshness, and volume tests, plus write-audit-publish on critical tables.
- **Where do analytical queries run?** Keep scans off the transactional primary; use a read replica for light reporting and CDC/exports to a warehouse as analysis grows.
- **Can someone trace a number to its inputs?** Record per-run input-to-output partition lineage automatically via the orchestrator.

## Foundations to reuse

Orchestrator/conventions, transformation framework/layering (staging, intermediate, marts), data tests, schema registry/model contracts, raw landing zone, warehouse/lakehouse, lineage (e.g., OpenLineage), freshness monitors, read replicas/CDC feeds.
