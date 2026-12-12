# debugging-diagnosis — explore

## Posture

Treat debugging as experimental science: the bug lives in the gap between belief and reality. Start with one command going red on the exact symptom, list falsifiable hypotheses before trusting any, change one variable at a time, and reject symptom patches (retries, swallowed exceptions, value special-cases, loosened assertions). Scale depth to the bug: deterministic local defects need a fast repro loop, test-first fix, and sibling check; intermittent or production failures require full capture, mitigation first, rate amplification, hypothesis log, bisection, and cleanup.

## Reflexes

- **Expected vs actual?** Collect exact steps, input, env, version, and full error text—not a summary—to define the assertion.
- **Can I fail it on demand with one command?** Build a fast, deterministic repro asserting the exact symptom so experiments replace guessing.
- **What changed last?** Recent code, dependency, config, data, or env edits are prime suspects; a known good state enables `git bisect`.
- **What are 3–5 candidate causes and predictions?** Ranked falsifiable hypotheses with disproving experiments prevent anchoring on the first story.
- **Cause or surface symptom?** Effects appear far from defects (e.g., renderer crash from parser's empty value); fix the owning module.
- **Checked the plug?** Wrong branch, stale build, cache, unset env var, or wrong env cause "impossible" bugs; rebuild clean and print active versions/config early.
- **Where are siblings, and why did nothing catch it?** Search for sibling call sites and add the cheapest guard that would have caught it.
- **Are users affected now?** Mitigate first (roll back or toggle off), preserve logs, then diagnose calmly.

## Foundations to reuse

Test runner/nearest fixtures, logs/traces/error tracker (stack traces, release versions), git history/tags for bisection, existing repro scripts/seed data/local services, debugger/REPL, past bug reports/ADRs/glossary.
