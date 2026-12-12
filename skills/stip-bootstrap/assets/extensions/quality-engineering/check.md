# quality-engineering — check

## Review lens

Read tests before results: verify behaviour checks via public interfaces using independent oracles, smallest effective sizes, and boundary-only doubles. Confirm each new test failed once before passing, repeated runs agree, and nothing was skipped—good work catches bugs, survives refactors, stays deterministic.

## Observations that count as evidence

- New/changed tests seen failing pre-implementation (or against broken build), output recorded.
- Expected values traced to spec, example table, or prior version.
- Diff audited: zero skipped, disabled, weakened, or deleted tests without reason/owner.
- Repeated runs (randomized order where supported) match identically.
- Doubles confined to boundaries; fakes backed by contract tests or recorded responses.
- Characterization tests around legacy code pass before and after.
- Mutation results on changed code with survivors killed/explained when doubted.
- Load report: env, mix, ramp, per-step percentile latency/errors, degradation point.
- Exploratory notes: charter, actions, bugs converted to regression tests.
- **Does NOT count:** Test counts, coverage % alone, green runs with skips, tests never failing, output-copied expectations.

## Failure path to exercise

Inject a fault (invert condition or drop boundary check) and confirm a test fails. Run twice in different orders to expose coupling; refactor an internal detail to confirm zero brittle breaks.

## Candidate criteria

- Every criterion maps to ≥1 test with named oracle.
- Every new test failed pre-implementation.
- No in-scope test skipped, disabled, or weakened without reason.
- Repeated randomized runs match.
- Boundary-only doubles; fakes pass contract tests against `<provider/recordings>`.
- Mutants in `<module>` killed or explained.
- Characterization tests pin `<module>` before and after.
- At `<load>` on `<prod-like env>`, `<journey>` holds `<percentile>` latency under `<budget>`, errors under `<rate>`.

## Limits

Tests prove observed failures/passes, not bug absence—real users hit unforeseen cases, CI flakiness takes weeks. Real-traffic perf/reliability belong to `sre-operations` (`unverified` by pre-prod load tests).
