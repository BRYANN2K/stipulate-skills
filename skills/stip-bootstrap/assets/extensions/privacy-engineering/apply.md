# privacy-engineering — apply

## Method

1. **Map touched data:** Table every collected, derived, or inferred element: subject, purpose, recipients, all storage locations, retention.
2. **Minimize first (Hoepman):** Minimize (select, exclude, strip, destroy), abstract (summarize, group, perturb), separate (isolate, distribute), hide (restrict, obfuscate, dissociate, mix)—uncollected data needs no protection.
3. **Elicit threats (LINDDUN GO):** Linking, identifying, non-repudiation, detecting, disclosure, unawareness/unintervenability, non-compliance (`security-engineering` owns security threats).
4. **Record legal calls with accountable owner:** Bring facts/options; record lawful basis, notice wording, DPIA need, transfers, retention, owner in contract.
5. **Lifecycle in walking skeleton:** First storage slice carries purpose-bound access, log redaction, deletion hook; add private defaults, retention jobs, cross-store/processor deletion, export, pre-tracker consent gating.
6. **Deletion test first:** At erasure seam, seed synthetic person across flow, delete, assert every mapped copy is gone or irreversibly de-identified.
7. **Synthetic verification:** Capture traffic/analytics payloads, grep logs/traces for IDs, check new-account defaults, test refusal for unauthorized internal role.
8. **Production readiness:** Schedule/monitor retention jobs, enable prod log redaction, restrict/log prod access, update processor list, re-check consent gating on prod domain (tag configs differ locally), block prod data in staging.

## Pitfalls

- **Protecting before minimizing:** Encrypted unneeded fields still risk breach, subpoena, misuse.
- **Hashes/pseudonyms as anonymous:** Re-linkable with key/context—treat as personal data (EDPB, 2025).
- **Unverified "anonymous" releases:** Run motivated-intruder tests; 15 demographic quasi-identifiers re-identify nearly anyone.
- **Primary-table-only deletion:** Clear logs, analytics, search indexes, caches, processors; expire backups on schedule or crypto-erase.
- **Decorative banners:** Block trackers pre-consent, make refusal equal to acceptance, prove via network capture.
- **IDs in telemetry:** Keep IDs out of URLs, page titles, events, error reports—trackers forward them automatically.
- **Unstripped uploads:** Strip EXIF/GPS on upload (Tea's leaked photos exposed location).
- **LLM copies:** Minimize personal data to AI providers; check retention/training terms—prompts, logs, embeddings are copies (`ai-engineering` owns model behaviour).
