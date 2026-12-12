# debugging-diagnosis — apply

## Method

1. **Capture:** expected vs actual, steps, env, version, frequency; if users are impacted, mitigate first (rollback/toggle) and preserve evidence.
2. **Build & tighten feedback loop (core craft):** one command driving real path asserting exact symptom ("did not crash" is too weak). Try in order: seam test, dev-server script, CLI fixture vs known-good, headless browser, request/event replay, throwaway harness, property/fuzz loop, old-vs-new differential. Tighten speed, precision, determinism (pin time, seed RNG, isolate files/network); amplify intermittent bugs via repetition, parallelism, delays. If blocked, state attempts and request failing-env access, redacted logs/recordings, or temporary instrumentation.
3. **Confirm & minimise:** verify loop shows reported bug (not neighbour); strip inputs/callers/config/steps one by one until any cut turns green.
4. **Hypothesise:** 3–5 ranked falsifiable hypotheses (*"If X causes it, changing Y removes failure"*); share for re-ranking, continuing if away.
5. **Experiment:** test one prediction and variable at a time via targeted probes (breakpoints, assertions) over scattered logs; tag boundary logs with unique prefix for cleanup. Run `git bisect run` from known good state; baseline perf before bisecting slowdowns. Keep audit trail in change folder.
6. **Fix cause, test-first:** turn minimal repro into seam regression test (red), smallest fix in owning module (green), rerun original loop and full suite. Report missing seams to `software-architecture`.
7. **Close loop:** audit siblings, add cheapest guard (test, assertion, type, alert), strip tagged logs/harnesses, state confirmed cause in commit.

Beginners: explain each experiment and meaning; experienced engineers: share hypothesis log + bisect result, challenging favourite theory.

## Pitfalls

- Don't patch symptoms (retries, catch-alls, value special-cases, crash-site null checks); trace bad state to origin.
- Don't weaken failing assertions unless proven wrong; fix code.
- Don't swallow exceptions or fail open; fail closed with context (OWASP Top 10:2025).
- Don't trust intuition without a disproving experiment.
- Don't change multiple variables at once.
- Don't treat correlated metrics as causes; check common causes first.
- Don't retry deterministic/non-idempotent ops; retry transient idempotent failures only.
- Don't diagnose from memory; keep written hypothesis trail.
