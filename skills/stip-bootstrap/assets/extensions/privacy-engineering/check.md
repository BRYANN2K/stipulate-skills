# privacy-engineering — check

## Review lens

Look first at the data map. Each element should have a purpose, its recipients, every storage location and a retention period, and the map should match what the code actually sends. Then test minimization: would removing each field break a named feature? Acceptable work handles the primary path. Good work knows its copies, reaches them all on deletion, starts with private defaults, and produces traffic that agrees with the notice.

## Observations that count as evidence

- Network traffic and analytics payloads captured during the critical scenarios and inspected for identifiers. Before consent, no request to a third party carries a tracking identifier.
- A search of logs, traces and error reports for identifiers after running the scenarios with synthetic data.
- A deletion run on a synthetic account, followed by a search of primary, derived and cached stores, and of processors where their API allows; the backup expiry schedule written down.
- An export that returns the person's data in a machine-readable form.
- A new account's settings read from the database or API, showing the narrowest audience.
- An internal role without the purpose refused access.
- An uploaded photo, downloaded again, carrying no location metadata.

These do not count on their own: a privacy notice that exists, a consent banner that appears, a dataset labelled "anonymized", encryption at rest offered as proof of minimization, and an empty table offered as proof that no personal data is processed.

## The failure path to exercise

This domain usually breaks when deletion stops at the primary row. Create a synthetic person, run them through every scenario in the change, delete them, then search the logs, analytics, search index, caches, exports, staging, vector store and processors for their identifiers. A copy that survives outside a documented backup window is a failure.

## Candidate criteria

Shapes the contract can adopt as `AC-n`, with the placeholders filled from the change:

- Every field collected by `<feature>` maps to a stated purpose in the data map, and removing it would break a named function.
- A new account's `<visibility setting>` starts at the narrowest audience the contract names.
- Logs, traces, analytics events, URLs and error reports from `<scenarios>` contain no `<identifiers>`, confirmed by inspecting captured output.
- Before consent, client requests to third parties carry no tracking identifier, confirmed by network capture.
- Deleting an account removes or irreversibly de-identifies the person's data in primary, derived and cached stores within the window the contract states; processors receive the instruction; backups expire on a documented schedule.
- An export returns the person's data in a machine-readable format.
- Uploaded media are stored without location metadata.
- A dataset released as aggregate or anonymous survives a documented re-identification attempt.

## Limits

An agent alone cannot decide a lawful basis, the need for an impact assessment or a transfer mechanism; those are decisions for an accountable person, and the criterion stays `unverified` until one is recorded. Deletion inside a processor's systems is visible only through the instruction sent and the processor's confirmation. Backup expiry and rights-request deadlines need an observation period in operation. Whether real users find a use expected needs real participants, through `user-research`. Each stays `unverified` with its reason.
