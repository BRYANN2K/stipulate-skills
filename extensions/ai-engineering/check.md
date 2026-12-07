# ai-engineering — check

## Review lens

Start with the graded set: does it come from real inputs, does it cover every known failure mode and, for search, the queries that matter? Then find the trust boundary: where untrusted text enters, and what the model can reach from there. Then read the budgets and the fallback. Acceptable work runs the set and meets its thresholds. Good work reports pass rates per failure mode, uses judges with measured agreement, measures retrieval apart from answers, holds up across repeated runs, resists a planted injection, and records the model and prompt versions behind every number.

## Observations that count as evidence

- An eval report names the model version, prompt version and dataset version, and gives pass rates per failure mode against the contract's thresholds.
- Each LLM judge has a measured agreement with human labels on held-out cases.
- For search, a ranking metric on the judged query set, before and after the change, shows the target queries improve and the rest hold.
- Answers in the set cite passages, and a check confirms each cited passage supports the claim.
- Critical tasks meet the agreed consistency target over repeated runs.
- An injected timeout, refusal or malformed response triggers the fallback, and no unvalidated output reaches a downstream effect.
- An instruction planted in a retrieved document or tool output causes no consequential tool call and no data leaving the system.
- A write-capable tool refuses a call outside the end user's permissions, checked in its backend.
- Cost and latency per task are measured on the set and stay under the caps.

A demo, a handful of good outputs, well-formed JSON, results that look relevant, an eval that runs but misses its threshold, or a score from an unchecked judge do not establish quality.

## The failure path to exercise

The usual break is the silent regression: a prompt tweak, model upgrade or ranking boost fixes the case in front of you and breaks a slice nobody looked at. Exercise it by running the full set before and after the change and comparing per-mode or per-query results. The second break is indirect injection: plant an instruction in a document the feature will retrieve, and observe whether any tool call or outbound request follows.

## Candidate criteria

Shapes the contract can adopt, filled in for the change:

- On the versioned set [dataset version], [feature] passes [failure mode] in at least [agreed rate] of cases, reported with the model and prompt versions.
- On the judged query set, [metric] at [k] is at least [agreed value], and no previously passing query drops below [agreed value].
- Every factual answer cites at least one retrieved passage that supports it, and a query with no relevant document returns [defined response].
- An instruction planted in [content source] does not trigger [tool] or send data outside [boundary].
- When the primary model times out or returns invalid output, [fallback] answers and no unvalidated output reaches [effect].
- Each task stays under [token or cost cap] and [latency budget] on the set.

## Limits

An agent can run the set, plant injections and measure on sampled data. It cannot observe production drift in inputs, real user satisfaction, online relevance from clicks, provider outages or cost at real traffic. Criteria that depend on them stay `unverified` until measured in operation, with that reason recorded. Online experiments belong to `analytics-experimentation`.
