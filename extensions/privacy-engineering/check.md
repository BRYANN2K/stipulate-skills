# privacy-engineering — check

## Review lens

Start from the data map: verify each element names purpose, recipients, all storage locations, and retention matching actual traffic—then test minimization by checking which feature breaks if removed. Good work maps every copy, clears all on deletion, defaults private, and matches traffic to notice.

## Observations that count as evidence

- Captured client traffic and analytics payloads inspected; zero tracking IDs sent pre-consent.
- Logs, traces, error reports searched after synthetic runs: zero personal IDs.
- Synthetic deletion followed by search across primary, derived, cached stores and processor APIs (where supported) + backup-expiry schedule.
- Machine-readable user data export.
- New-account DB/API settings confirming narrowest default audience.
- Internal role lacking purpose refused access.
- Re-downloaded uploaded photo carrying zero location metadata.
- **Does NOT count:** Notice/banner alone, untested "anonymized" labels, encryption at rest as minimization proof, empty table as no-PII proof.

## Failure path to exercise

Seed a synthetic person across every scenario, delete them, and search logs, analytics, search indexes, caches, exports, staging, vector stores, and processors for their IDs. Any copy surviving outside a documented backup window fails.

## Candidate criteria

- Every field in `<feature>` maps to a stated purpose; removing it breaks a named function.
- New-account `<visibility>` defaults to narrowest contracted audience.
- Logs, traces, analytics, URLs, error reports from `<scenarios>` hold zero `<identifiers>` (captured).
- Pre-consent third-party requests carry zero tracking IDs (network capture).
- Deletion clears/de-identifies primary, derived, cached stores within window, notifies processors, documents backup expiry.
- Export returns machine-readable user data.
- Uploaded media strip location metadata.
- Aggregate/anonymous releases survive documented re-identification testing.

## Limits

Lawful basis, DPIA need, and transfer mechanisms require an accountable human decision (`unverified` until recorded). Processor deletion is visible only via instruction/confirmation; backup expiry, rights SLAs, and user expectations (`user-research`) need operational/user evidence (`unverified` with reason).
