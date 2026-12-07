# quality-engineering — check

## Review lens

Read the tests before the results. Do they check behaviour through public interfaces, with expected values from an oracle, at the smallest size that works, with doubles only at system boundaries? Then read the results: did each new test fail once, does the suite give the same answer twice, is anything skipped? Acceptable work has passing tests. Good work has tests that would catch the bug, survive a refactor, and behave the same on every run.

## Observations that count as evidence

- Each new or changed test observed failing before the implementation, or against a deliberately broken version, with the failing output recorded.
- Expected values traced to the spec, an example table or a previous version.
- A diff with no skipped, disabled, weakened or deleted test unless a reason and owner are recorded.
- The suite run more than once, in random order where the framework allows, with the same result.
- Doubles found only at system boundaries, each fake backed by a contract test or a recorded real response.
- Characterization tests around changed inherited code, passing before and after the change.
- Mutation results on the changed code, with survivors killed or explained, where test strength was in doubt.
- For a load criterion, a report naming the environment, request mix and ramp, with percentile latency and error rate at each step and the point where they degraded.
- Exploratory notes with the charter, what was tried, and the bugs turned into regression tests.

What does not count: test counts, a coverage percentage on its own, a green run with skipped tests, tests written after the code that never failed, or expected values pasted from the program's output.

## The failure path to exercise

Test suites fail by staying green when they should not. Exercise that. Break the code on purpose, for example by inverting a condition or removing a boundary check, and confirm that a test fails. Run the suite twice and in another order. Refactor an internal detail and confirm that no test breaks.

## Candidate criteria

Shapes the contract can adopt as `AC-n`:

- Each criterion in this contract maps to at least one test with a named oracle.
- Every new test was observed failing before the implementation.
- No test in scope is skipped, disabled or weakened without a recorded reason.
- The suite gives the same result over repeated runs in random order.
- External services are replaced only at system boundaries, and each fake passes a contract test against <provider or recorded responses>.
- Mutants introduced in <changed module> are killed, or each survivor is explained.
- Characterization tests pin the existing behaviour of <module> and pass before and after the change.
- At <declared load> on <production-like environment>, <journey> keeps <percentile> latency under <budget> and errors under <rate>.

## Limits

An agent can show that tests fail and then pass, but not that bugs are absent; real users find what no oracle foresaw. Flakiness that appears only under CI load or over weeks needs time. Performance and reliability under real traffic belong to `sre-operations`, and a pre-production load test does not stand in for them.
