# data-engineering — docs

## Readers and their needs

- **The consumer** (analyst, data scientist, downstream team) needs, per table, the grain and key, the meaning of each column that is not obvious, the freshness to expect, the lateness policy, known caveats, and where the figures come from. Put this in the transformation framework's model documentation, where consumers already look.
- **The producer** needs the contract they agreed to (schema, meaning, freshness, owner), the compatibility mode, and how to propose a change.
- **The operator on call** needs a runbook: how to rerun a window, how to run a backfill (window, chunk size, cost estimate, reconciliation to confirm it), how to review and replay quarantined rows, how to respond to a freshness or volume alert, and how to tell consumers about an incident and its correction.
- **The future maintainer** needs a decision record for the incremental strategy, the lateness horizon, and any choice to keep or drop raw history, since these decide what can be recomputed later.

Keep personal data out of examples, and point to the project's retention policy rather than restating it.
