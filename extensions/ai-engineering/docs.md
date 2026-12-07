# ai-engineering — docs

## Readers and their needs

- **The maintainer** needs the pinned model and prompt versions and where prompts live, how to run the graded set and add a case, the thresholds and why they were chosen, how each judge was checked, the current failure taxonomy, and, for search, the judged query set and the ranking configuration it was measured on.
- **The operator on call** needs a runbook: how to switch the feature off or to its fallback, how to swap or roll back a model (with the set run that must precede it), how to respond to a cost spike, how to handle a harmful output or a suspected injection, and where to read traces with personal data redacted.
- **The user** needs plain help: what the feature does and where it stops, how to open the sources behind an answer, and how to report a wrong one.
- **The future maintainer** needs a decision record for the choice of design (single call, chain or agent) and for the model choice with its cost, latency and quality figures.

Keep secrets out of prompts and examples, and point to the project's privacy policy for what may be logged.
