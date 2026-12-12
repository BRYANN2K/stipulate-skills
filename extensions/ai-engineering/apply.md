# ai-engineering — apply

## Method

1. **Frame:** user, input, output, cost of wrong answer (search: query classes, ideal top results).
2. **Graded set first:** dozens of real (or validated synthetic) cases / judged queries with graded relevance; repo-versioned, one-command runnable.
3. **Walking skeleton:** input, optional retrieval, one call, schema check, log with model + prompt versions; baseline first.
4. **Error analysis:** read outputs, note failures, group into taxonomy, count; fix prompt/context gaps first.
5. **Evaluators:** prefer code assertions (format, schema, forbidden content, tool args); one pass/fail LLM judge per subjective mode calibrated on held-out human labels; tune system, never thresholds.
6. **Retrieve & ground:** permission-filter docs before ranking; hybrid lexical + semantic for exact terms; evaluate retrieval apart from generation; cite passages; return "not found" when empty.
7. **Constrain outputs & effects:** validate structured output in code; encode before HTML/SQL/shell; enforce end-user permissions in tool backends; human approval for irreversible/high-impact actions; plant injections wherever untrusted text enters.
8. **Budget & fall back:** cap tokens, tool calls, iterations, time; track per-task cost/latency; timeouts, transient-only retries, fallback routing.
9. **Run per change:** deterministic CI checks, multi-trial critical tasks, baseline comparison before switching models, prompts, or rankings.
10. **Production loop:** keep redacted traces, async sample-score, add prod failures to the set.

*Tailoring:* Steer beginners asking for an "agent" to the simplest design with real examples and untrusted-output framing; give experienced engineers harness, judge agreement, threat review, transparent prompts, cost/latency/quality numbers.

## Pitfalls

- Add failing cases before editing prompts; one-off tweaks break other slices.
- Pass/fail per mode + critique beats drifting numeric scales.
- Calibrate LLM judges on held-out human labels.
- Grade agent outcomes, not fixed paths.
- Measure `pass^k`: 75% single-run is ~42% across three runs.
- Cap model authority <= end-user permissions: models mix data and instructions.
- Vary injection tests; break the lethal trifecta (`security-engineering`).
- Rerun full judged set after every boost/synonym.
- Benchmark new provider snapshots against pinned baseline before switching.
