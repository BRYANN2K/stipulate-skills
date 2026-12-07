# database-engineering — docs

## Readers and their needs

- **The next developer** needs the data model with its invariants and the constraint enforcing each one, the reasons behind non-obvious types, the migration conventions, and the state of any expand–contract in progress: which steps have shipped, which remain, and the release in which the old form may be dropped.
- **The operator on call** needs a runbook: how migrations run as their own deploy step and under which role, how to abort and roll back each step, how to find and end a blocking query, how to restore to a point in time with the last measured restore duration, and which signals to watch (slow queries, lock waits, replication lag, connections, disk). Each step gives the command and how to confirm it worked.
- **The future maintainer** needs a decision record when the change denormalised data, chose an isolation level, accepted an irreversible drop (with the backup it relies on), or picked an engine or extension.

Keep the model documentation next to the schema or migrations so it changes with them, and keep production data and credentials out of every example.
