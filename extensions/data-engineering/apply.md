# data-engineering — apply

## Method

1. **Map flow:** source owners, delivery (file, API, CDC, stream), landing zone, transforms, outputs, consumers, grain, unique keys; read off primary via replica/CDC/export.
2. **Walking skeleton:** one source from raw landing to one output window with key tests + rerun test (run twice; diff counts, keys, totals) before expanding logic.
3. **Immutable raw landing:** append ingestion-time partitions with metadata (batch ID, source file, load time) so outputs stay recomputable.
4. **Pure idempotent tasks:** read orchestrator intervals (never `now()`/"latest"); overwrite matching partitions (`INSERT OVERWRITE`, transactional delete-insert, or `MERGE` on unique key).
5. **Late & duplicate data:** merge on unique key (mutable) or overwrite partitions (immutable events), reprocess lookbacks, deduplicate keeping latest; streams set watermark, allowed lateness, beyond-lateness policy.
6. **Contract:** schema, meaning, freshness, owner, compatibility mode; enforce shape at build, content after.
7. **Quality gates:** test keys, accepted values, relationships, freshness, volume vs history; use write-audit-publish (staging/branch → audit → atomic publish) on critical tables.
8. **Reconcile & quarantine:** match per-partition counts/sums against source; quarantine invalid rows with reasons.
9. **Lineage:** emit input datasets and written partitions per run via orchestrator.
10. **Backfill deliberately:** fix window, chunk/rate-limit, estimate cost upfront, reconcile.

Beginners appending "today": demo rerun test ("does revenue double?"), teach grain on their table, prefer managed SQL warehouse with built-in tests before streaming/lakehouses; experienced engineers: match stack layering/naming/tests, focus on late data, schema drift, backfill cost.

## Pitfalls

- Don't append in retryable tasks; partition-overwrite against retry/backfill duplicates.
- Don't drop raw inputs; recompute locally instead of source replays.
- Don't mix events and daily summaries; split by grain.
- Don't window on processing time; use event time + lateness (early watermarks drop, late stall).
- Don't run keyless incremental merges; they append.
- Don't alter logic without full refresh or bounded backfill.
- Don't drop bad rows silently; quarantine with reasons/counts.
- Don't break compatibility modes; producers/consumers deploy independently.
- Don't tune analytics on primary; move to replica/warehouse.
