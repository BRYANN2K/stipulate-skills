# data-engineering — check

## Review lens

Check rerun safety first (input-window selection, output write mode), then declared grain/keys and pre-consumer tests/reconciliation. Acceptable work builds once; good work reproduces identically across reruns/backfills, places late rows accurately, counts duplicates/rejects, and traces partitions to runs and inputs.

## Observations that count as evidence

- Two runs of one window yield identical counts, key sets, totals.
- Backfill reproduces published past figures (or recorded logic change explains delta).
- Dated unique/not-null key tests pass on output partition.
- Per-partition source reconciliation shows zero unexplained loss/duplication; quarantined rows counted with reasons.
- Late event within allowed lateness joins event-time window; later event follows written policy.
- Duplicated input row produces one output row.
- Breaking producer schema change fails contract/compatibility check pre-publication.
- Tables expose last update; lineage maps runs to input/written partitions.
- Analytical workloads run off the transactional primary.

Not evidence: green DAG alone, readable Parquet, uncompared counts, tests never run on partition.

## Failure path to exercise

Run one window twice and diff for duplication/loss, inject duplicate and late rows checking placement, then feed a renamed/retyped upstream column confirming contract checks halt the build.

## Candidate criteria

- Running [task] twice for [interval] yields identical counts, keys, totals.
- [Output] declares grain [grain] with unique, non-null [key] per partition.
- Per-partition reconciliation of [output] vs [source] matches counts/sums; quarantined rows counted/explained.
- Events within [lateness] join event-time window; later ones follow [policy].
- [Source] change violating [compatibility mode] fails build pre-publication.
- Every [output] partition's lineage names its run and input partitions.

## Limits

Agents cannot observe future producer drift, production scale/cost, or multi-week freshness; keep those `unverified` with reason until observed in production.
