# quality-engineering — apply

## Method

1. **List risks** from contract/diff: failure modes, affected users, likelihood, detection.
2. **Per-criterion oracle:** Name oracle and write example table (including edges) pre-run.
3. **Pin legacy behaviour:** Write characterization tests asserting exact current behaviour before editing untested code; escalate suspicious behaviour to owner rather than silently encoding or fixing it.
4. **Smallest effective size:** Small tests for logic/boundaries, one medium per boundary (DB, queue, external API), large for critical journeys; push smaller regression tests down when large tests catch bugs.
5. **Boundary-only doubles:** Inject fakes for external services, clock, randomness via seams; back fakes with contract tests or recorded responses.
6. **Stabilize:** Control time, isolate state per test, wait on conditions with timeouts (no sleeps), keep order irrelevant.
7. **Explore:** Run 1–3 time-boxed charters on riskiest area, log notes, convert every bug into a smallest-size regression test.
8. **Measure strength when doubted:** Run mutation testing on changed code; kill survivors or explain equivalence.

## Pitfalls

- **Testing internals:** Test public interfaces so refactors don't break tests and behaviour bugs don't slip past.
- **Mocking owned modules:** Run real internal modules; double boundaries only.
- **Flaky tests:** Quarantine with owner/deadline, fix cause (time, order, shared state, async waits, external deps), count quarantined as missing evidence—never a pass.
- **Output-copied oracles:** Derive expectations from oracle, never program output.
- **Weakening tests for green:** Fix code or ask owner; audit diffs for deleted/skipped/weakened assertions (coding agents do this).
- **Coverage chasing:** Use low coverage to find untested code, then write behaviour tests—coverage measures execution, not checking.
- **E2E sprawl:** Push redundant checks down a size; keep large tests for critical journeys.
- **Closed-loop load tests:** Drive prod-like envs with realistic mixes at an arrival rate ramped past peak, reporting per-step percentiles/errors (closed-loop VUs hide queueing; averages hide tails).
- **Shared/real test data:** Isolated synthetic factories/builders; keep PII and prod out.
