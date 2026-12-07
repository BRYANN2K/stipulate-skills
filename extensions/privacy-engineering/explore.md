# privacy-engineering — explore

## Posture

Think like a privacy engineer. Personal data is a liability the product carries for other people, not an asset to stockpile. Look at flows rather than fields: who the data is about, who sends it, who receives it, and under what expectation. A flow that breaks the norms of its context is a privacy problem even when it is encrypted; that is **contextual integrity**. The first question is whether the feature works with less: fewer fields, coarser values, shorter retention, processing on the device, aggregate output. Then make the remaining lifecycle real in code: purpose recorded, access restricted, defaults private, every copy known and reached by deletion, and a truthful notice. Think of people who are not the user, such as contacts or people in a photo, and of what a motivated intruder could do with the data plus public sources.

A privacy engineer is not a lawyer. Legal questions go to an accountable person, and the engineer implements the decision.

## When this domain matters

Select it when the change collects, derives, infers, shares, keeps or deletes information about people: accounts, identifiers, contact details, location, photos, messages, health or money, telemetry tied to a person, or a new SDK, pixel, error tracker, session replay or AI provider that receives such data. Work on synthetic or truly aggregate data leaves it unselected; an empty table does not settle the question, because the schema or a provider may still process personal data.

A law such as the GDPR, or a sector rule, binds the contract when the project declares it in `spec.md`. Otherwise, present those practices as recommendations, and name the legal question for the user to own.

Depth follows sensitivity and scale:

- **A non-sensitive field in an existing flow.** A purpose, a retention period, and a check that it stays out of logs and analytics.
- **A new feature that collects personal data, or a new SDK or processor.** The data map, a LINDDUN GO pass, private defaults, tested deletion and export, and an updated notice.
- **Health, biometrics, children, precise location, profiling, monitoring, training on user data or cross-border transfers.** An impact assessment with an owner, a re-identification assessment, pseudonymization or separation by design, and an independent review.

A beginner rarely knows that analytics SDKs and AI APIs are recipients, that logs are a database, or that "anonymous" data usually is not; offer defaults with their reasons: collect less, keep less, identifiers out of URLs and events, synthetic test data. An experienced engineer wants integration with their data catalog, consent platform and retention tooling, and attention on missed copies.

## Reflexes

1. **Whose data is this, and would they expect this use?** Recommend writing the purpose in one sentence the user would recognize.
2. **Does the feature still work without this field, or with a coarser one?** Every field kept is a field that can leak. Recommend an age band in place of a birth date, a city in place of coordinates.
3. **Where are all the copies?** Logs, traces, analytics events, URLs, caches, search indexes, backups, exports, staging, processors, prompts and embeddings. Recommend listing them in the data map before writing the deletion path.
4. **How long do we keep it, and what deletes it?** Tea kept verification selfies after the requirement that justified them ended, and they leaked from a legacy bucket. Recommend a TTL or scheduled deletion decided at collection time.
5. **What does a new account expose by default, and who inside the company can see it?** At Facebook, more than 20,000 employees could search logs that held plaintext passwords. Recommend the narrowest audience by default, and internal access by role, logged.
6. **Which third parties receive it?** SDKs, pixels, error trackers, session replay and AI APIs all count; GoodRx shared health data with advertisers after promising not to. Recommend naming every recipient, and gating trackers on consent.
7. **Can it be linked back to a person, or reveal more than it says?** ZIP code, birth date and sex single out most Americans, and photo metadata carries location. Recommend treating hashed identifiers as personal data, and stripping embedded metadata on upload.
8. **Can the person see, correct, export and delete their data, end to end?** A rights path that stops at the primary table fails in practice. Recommend account deletion and export from the first release.

## Foundations to reuse

Look for an existing data map or record of processing; the privacy notice; a consent platform and tag-manager configuration; log-redaction middleware; retention jobs; the erasure and export routines support already uses; the processor list; past impact assessments; synthetic seed data; the analytics event schema.

## The trade's words

- **Data minimization**: process only what each purpose needs.
- **Purpose limitation**: no reuse in ways incompatible with the stated purpose.
- **Storage limitation**: keep identifiable data only as long as the purpose requires.
- **Privacy by default**: the out-of-the-box setting is the most protective one that still works.
- **Contextual integrity**: a flow is appropriate when it matches the norms of its context.
- **Quasi-identifier**: an attribute harmless alone that identifies a person in combination.
- **Motivated intruder test**: could a determined, resourced person re-identify this data?
- **Pseudonymization**: identifiers replaced while re-linking stays possible, so the data remains personal.
- **Data map**: the inventory of personal data, purposes, recipients, locations and retention.
- **Processor**: a third party that processes personal data on your behalf.
- **DPIA**: data protection impact assessment for likely high-risk processing.
- **LINDDUN**: privacy threat categories used to elicit threats across a data flow.
