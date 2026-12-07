# data-engineering — check

## Review lens

Ask first whether a rerun is safe: read how each task chooses its input window and writes its output. Then check that every output declares its grain and key, and that tests and reconciliation run before consumers read. Acceptable work produces the right table once. Good work produces the same table on every rerun and backfill, places late rows in the right window, counts duplicates and rejects, and can say which run built which partition from which inputs.

## Observations that count as evidence

- Two runs of the same window produce identical outputs: same row count, same key set, same totals.
- A backfill reproduces the published figures for a past window, or a recorded logic change explains the difference.
- Key uniqueness and not-null tests pass on the output partition, and their dated run is kept.
- Per-partition reconciliation against the source shows no unexplained loss or duplication, and quarantined rows are counted with their reasons.
- A late event within the agreed lateness lands in its event-time window, and a later one follows the written policy.
- A duplicated input row produces one output row.
- A breaking producer schema change is caught by the contract or compatibility check before it reaches consumers.
- Each table exposes its last successful update, and lineage links a run to the partitions it wrote and the inputs it read.
- Analytical workloads run off the transactional primary.

A green DAG, readable Parquet files, a row count with nothing to compare it to, or a test file that never ran on the partition do not establish correctness or idempotency.

## The failure path to exercise

The usual break is the rerun that changes the answer: rows double after a retry, or disappear during a replay. Exercise it by running the same window twice and comparing, then by injecting a duplicate row and a late row into the input and checking where each lands. The second break is upstream drift. Feed a renamed or retyped column and confirm the contract check stops the build.

## Candidate criteria

Shapes the contract can adopt, filled in for the change:

- Running [task] twice for the window [interval] produces identical row counts, keys and totals.
- [Output] declares its grain as [grain], and [key] is unique and not null in every published partition.
- Per-partition reconciliation of [output] against [source] shows equal counts and sums, with quarantined rows counted and explained.
- An event arriving [agreed lateness] after its event time is included in its window, and later events follow [policy].
- A change to [source] schema that breaks [compatibility mode] fails the build before publication.
- For any partition of [output], the lineage record names the run and the input partitions.

## Limits

An agent can rerun windows, inject test rows and reconcile samples it can reach. It cannot observe how a producer will actually change a schema, production volume and cost, or freshness over weeks of operation. Criteria that depend on them stay `unverified` until someone observes them in operation, with that reason recorded.
