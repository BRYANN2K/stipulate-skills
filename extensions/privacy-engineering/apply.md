# privacy-engineering — apply

## Method

1. **Map the data the change touches**, whether collected, derived or inferred: whom it concerns, its purpose, its recipients, every storage location and its retention. A small table per feature in the change folder is enough.
2. **Minimize first**, using Hoepman's strategies. Minimize: select, exclude, strip, destroy. Abstract: summarize, group, perturb. Separate: isolate, distribute. Hide: restrict, obfuscate, dissociate, mix. What you never collect needs no protection.
3. **Elicit threats with LINDDUN GO** across the flow: linking, identifying, non-repudiation, detecting, data disclosure, unawareness and unintervenability, non-compliance. Security threats to the same flow go to `security-engineering`.
4. **Record the legal decisions with the accountable person**: basis, notice wording, the need for an impact assessment, transfers, retention periods. The engineer brings the facts and the options; the decision and its owner go in the contract.
5. **Build the lifecycle into the walking skeleton.** The first slice that stores the new data already carries purpose-bound access, log redaction and a deletion hook, so later slices inherit them. Then add private defaults, retention jobs, deletion that reaches derived stores and processors, export, and consent gating that runs before any tracker fires.
6. **Write the deletion test first**, at the seam where the erasure routine runs: create a synthetic person, spread their data through the flow, delete them, and assert that every mapped copy is gone or irreversibly de-identified.
7. **Verify with synthetic data**: capture client network traffic and analytics payloads, search logs and traces for identifiers, check new-account defaults, and try access with an internal role that should be refused.
8. **Prepare the path to production.** Retention jobs scheduled and monitored, log redaction on in production settings, production data access restricted and logged, processors listed, consent gating re-checked on the production domain because tag configuration differs from local, and no production data in staging.

## Pitfalls, stated as practice

- When a field feels sensitive, minimize before you protect, because an encrypted field you never needed is still exposed to breach, subpoena and misuse.
- When identifiers are hashed or pseudonymized, keep treating them as personal data, because whoever holds the key or enough context can re-link them (EDPB, 2025).
- When releasing aggregate or "anonymous" data, test it against a motivated intruder, because quasi-identifiers combine: fifteen demographic attributes re-identify almost anyone in a population.
- When designing deletion, map the copies and not only the primary table, because deletion and breach scope live in logs, analytics, search indexes, backups and processors. Let backups expire on a documented schedule, or use crypto-erasure where the platform supports it.
- When adding a tracker, gate it on consent, offer refusal as easily as acceptance, and confirm with a network capture, because a banner that does not block requests is decoration.
- When building URLs, page titles, event properties and error reports, keep identifiers out, because tags and error trackers forward them to third parties automatically.
- When accepting uploads, strip embedded metadata such as GPS coordinates, because Tea's leaked photos carried their location.
- When sending personal data to an LLM provider, send the minimum and check the provider's retention and training terms, because prompts, logs and embeddings are copies too. `ai-engineering` owns the model's behaviour; this is the data that reaches it.
