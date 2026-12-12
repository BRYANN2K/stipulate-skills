# ai-engineering — docs

## Readers and their needs

- **Maintainers**: pinned model and prompt versions, prompt locations, one-command eval instructions, how to add cases, threshold rationale, judge validation method, current failure taxonomy, and (for search) judged query set + measured ranking configuration.
- **On-call operators**: runbook to disable the feature or switch to fallback, swap/roll back models (with mandatory pre-switch eval run), respond to cost spikes, handle harmful output or suspected injection, and inspect PII-redacted traces.
- **Users**: plain help explaining feature capabilities and limits, how to inspect cited sources, and how to report wrong answers.
- **Future maintainers**: decision records for architecture (single call vs. chain vs. agent) and model choice with cost, latency, and quality figures.

Keep secrets out of prompts and examples; link the project's privacy policy for logging rules.
