# privacy-engineering — docs

## Readers and their needs

- **The data owner or accountable person** needs the data map updated from the verified flows: element, purpose, source, recipients, storage locations and retention. Add the legal decisions with their owner and date, and the questions still open.
- **Users** need a notice that matches what the code does, with plain-language explanations at the point of collection; `content-design` can shape the wording. Write it from captured traffic and the data map rather than from intent, because a notice that drifts from the flows misleads people.
- **Support and operators** need a rights-request runbook: how to find, correct, export and delete one person's data, where each copy lives, how to confirm the result, and the deadline the project declared. A breach procedure goes alongside it: how to assess the risk to people, who decides whether to notify the authority and the people affected, and the deadlines any declared law sets. Under the GDPR, where declared, that means 72 hours to the authority.
- **Maintainers** need to know how retention jobs run and are monitored, where log redaction is configured, and what adding a field involves: a purpose, an entry in the data map, a retention period and a deletion hook.
- **Whoever keeps the record of processing** needs the processor list updated when the change adds an SDK, tracker or AI provider.

Use synthetic examples throughout, because documentation is copied, shared and indexed like any other data.
