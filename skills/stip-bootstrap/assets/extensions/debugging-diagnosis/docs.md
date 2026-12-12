# debugging-diagnosis — docs

## Readers and their needs

- **Next diagnostician:** confirmed cause (1–2 sentences in the commit message), ruled-out hypotheses with reasons, and the exact reproduction command; keep the full audit trail in the change folder for hard bugs.
- **Reporter and affected users:** release note or reply in user terms covering what broke, who was affected, what changed, and required user actions (e.g., clear cache, re-run export, check data from the faulty window).
- **Area maintainers:** concise "why" note at the trap itself, glossary, or ADR for surprising APIs, ordering constraints, unit mismatches, or timezone assumptions.
- **Operators (production defects):** feed contributing factors (not a single root cause), detection gap, and owned follow-ups into `sre-operations` post-incident review, and update the symptom's runbook entry.
- **Future debuggers:** local repro-loop command, log/trace/error-tracker locations, and how to get production-like non-PII data if missing.

Run every documented command/path to verify it, replace secrets/tokens/PII in log excerpts with `<redacted>`, and keep only signal-carrying lines.
