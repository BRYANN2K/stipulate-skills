# data-engineering — docs

## Readers and their needs

- **Consumers (analysts, data scientists, downstream teams):** per-table grain and unique key, non-obvious column meanings, expected freshness, lateness policy, known caveats, and figure provenance—placed in the transformation framework's model docs where consumers look.
- **Producers:** agreed data contract (schema, meaning, freshness, owner), compatibility mode, and how to propose changes.
- **On-call operators:** runbook covering window reruns, backfills (window, chunk size, cost estimate, reconciliation), inspecting/replaying quarantined rows, freshness/volume alert response, and notifying consumers of incidents and corrections.
- **Future maintainers:** decision records for incremental strategy, lateness horizon, and raw history retention/drop choices governing what remains recomputable.

Keep personal data out of examples, and link to the project's retention policy rather than duplicating it.
