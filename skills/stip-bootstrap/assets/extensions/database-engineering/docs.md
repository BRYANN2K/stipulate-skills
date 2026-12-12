# database-engineering — docs

## Readers and their needs

- **Next developer:** data model with invariants and enforcing constraints, rationale for non-obvious types, migration conventions, and status of any in-progress expand–contract (shipped steps, remaining steps, release when old form can drop).
- **On-call operator:** runbook with exact commands and verification steps for running migrations as a separate deploy step (and under which role), aborting/rolling back steps, finding and terminating blocking queries, point-in-time recovery (with last measured duration), and key signals to watch (slow queries, lock waits, replication lag, connections, disk).
- **Future maintainer:** decision records for denormalisation, chosen isolation levels, irreversible drops (citing the relied-upon backup), and engine or extension choices.

Keep model docs beside the schema or migrations so they evolve together, and exclude production data and credentials from every example.
