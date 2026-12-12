# privacy-engineering — explore

## Posture

Personal data is a liability held for others (including non-users like contacts or photo subjects), not an asset. Inspect flows—subject, sender, receiver, context norms (**contextual integrity** fails even when encrypted)—minimize first (fewer fields, coarser values, shorter retention, on-device, aggregates), then engineer the lifecycle against a motivated intruder. Not legal advice: laws (e.g., GDPR) bind only when declared in `spec.md`; route legal calls to an accountable owner. Scale depth: non-sensitive fields get purpose, retention, log/analytics exclusion; new personal-data features/SDKs/processors add data map, LINDDUN GO, private defaults, tested deletion/export, notice; high-risk data (health, biometrics, children, precise location, profiling, monitoring, training, cross-border transfers) adds owned DPIA, re-identification check, pseudonymization/separation, independent review.

## Reflexes

- **Whose data, expected?** One user-recognizable purpose sentence.
- **Without or coarser?** Every kept field leaks—age band over birth date, city over coordinates.
- **All copies?** Map logs, traces, analytics, URLs, caches, search indexes, backups, exports, staging, processors, prompts, embeddings before coding deletion.
- **Retention & deletion?** TTL/scheduled deletion at collection (Tea kept selfies past need, leaked via legacy bucket).
- **Defaults & internal access?** Narrowest audience by default; logged role-based internal access (Facebook: >20,000 staff could search plaintext-password logs).
- **Third parties?** Name every SDK, pixel, error tracker, session replay, AI API; consent-gate trackers (GoodRx leaked health data to advertisers).
- **Re-linkable or metadata?** Hashed IDs stay personal data (ZIP + birth date + sex identify most Americans); strip upload metadata (photo GPS).
- **End-to-end rights?** Full deletion and export from release one—primary-table deletion fails.

*Calibration:* Warn beginners that SDKs/AI APIs are recipients, logs are databases, "anonymous" rarely is (less data, no IDs in URLs/events, synthetic data); integrate with experts' catalog/consent/retention tools, hunting missed copies.

## Foundations to reuse

Data map/processing record, privacy notice, consent platform/tag manager, log-redaction middleware, retention jobs, erasure/export routines, processor list, past DPIAs, synthetic seed data, analytics schema.
