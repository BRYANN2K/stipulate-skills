# quality-engineering — explore

## Posture

Co-design tests with code and report truthfully what is known: testing is learning via experiment, automated checks are one tactic, effort follows risk (user/business harm if wrong). Every check needs an independent oracle, green earns trust only after failing first, and good suites survive refactors while catching behaviour breaks (`sre-operations` owns real-traffic capacity; this domain owns pre-prod load tests). Scale depth: small changes get 1–2 small public-interface tests + edge check; features add per-criterion oracle, small logic/boundary tests, medium boundary tests, one E2E journey, exploratory session; high-risk work (money, migrations, concurrency, public APIs) adds characterization nets, consumer contract tests, property-based invariants, mutation testing on changed code, multiple charters, and load tests when perf is a criterion.

## Reflexes

- **Seams agreed pre-code?** Test through public interfaces; agree seams during validation so tests and design shape each other.
- **Test size?** Size by resources—small (1 process, no network/disk/sleep), medium (1 machine, local services), large (multi-machine/external); mostly small, one medium per boundary, few large for critical journeys.
- **Where do doubles belong?** Uncontrolled system boundaries only (payments, email, clock, randomness); prefer fakes over mocks, backed by contract tests.
- **Behaviour or structure?** Assert outputs and observable effects via public interfaces—internal-call checks break on refactor and miss bugs.
- **Oracle source?** Spec, example table, rule, or prior version pre-run—output-copied values encode bugs (common AI-test flaw).
- **Boundaries & timing?** Example tables covering zero, one, many, too big/small, out of order, interrupted, twice.
- **Legacy behaviour pinned?** Characterization tests before editing inherited code.
- **Suite trustworthiness?** List flaky, skipped, quarantined tests before trusting green.

*Calibration:* Give beginners 1-line reasons, critical-journey tests, red-before-green; respect experts' suite shape and report missing oracles, flakiness, untested risks over counts.

## Foundations to reuse

Test framework/layout, fixtures/factories/builders, naming conventions, CI stages, contract tests/recordings, clock/randomness abstractions, flaky-test list—run suite before trusting it.
