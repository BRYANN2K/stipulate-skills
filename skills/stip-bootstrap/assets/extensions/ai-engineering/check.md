# ai-engineering — check

## Review lens

Audit the graded set (real inputs, failure modes, key queries), trust boundary (untrusted text entry, model reach), budgets, and fallbacks. Acceptable work meets thresholds; good work reports per-mode pass rates, calibrated judge agreement, retrieval apart from generation, multi-run consistency, injection resistance, and pinned versions.

## Observations that count as evidence

- Eval report with model, prompt, dataset versions + per-mode pass rates vs. thresholds.
- Measured agreement between each LLM judge and held-out human labels.
- Before/after search metric (recall@k or nDCG) improving targets without regressing others.
- Cited passages verified to support each claim.
- Repeated-run consistency (`pass^k`) meeting targets on critical tasks.
- Injected timeout/refusal/malformed output triggering fallback; zero unvalidated output reaching effects.
- Planted instruction in retrieved content/tool output causing zero unwanted tool calls or exfiltration.
- Write tool rejecting unauthorized calls in its backend.
- Per-task cost and latency under caps on the set.

*Does not count:* demos, cherry-picked outputs, valid JSON alone, eyeballed relevance, failing evals, unchecked judges.

## Failure path to exercise

Test **silent regression** via full before/after eval or judged-query runs comparing per-mode/per-query scores after prompt, model, or ranking edits. Test **indirect injection** by planting instructions in a retrievable document and checking for zero unwanted tool calls or outbound requests.

## Candidate criteria

- Dataset `[version]`: `[feature]` passes `[failure mode]` >= `[rate]`, logged with model/prompt versions.
- Judged queries: `[metric]@[k]` >= `[value]`; no passing query drops below `[value]`.
- Factual answers cite >= 1 supporting passage; empty retrieval returns `[defined response]`.
- Planted instructions in `[source]` trigger neither `[tool]` nor exfiltration past `[boundary]`.
- Primary timeout/invalid output triggers `[fallback]`; zero unvalidated output reaches `[effect]`.
- Tasks stay within `[token/cost cap]` and `[latency budget]`.

## Limits

Prod input drift, user satisfaction, live click relevance, outages, and live-traffic cost stay `unverified` until measured live (`analytics-experimentation` owns online tests).
