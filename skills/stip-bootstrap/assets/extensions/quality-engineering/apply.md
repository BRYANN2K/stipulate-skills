# quality-engineering — apply

## Method

1. **List the risks** from the contract and the diff: what can fail, whom it hurts, how likely it is, how you would notice.
2. **Name an oracle per criterion** and write its example table, edge cases included, before running the code.
3. **Pin inherited behaviour.** Before editing untested code, write characterization tests: call the code, record what it does today, assert exactly that. When today's behaviour looks wrong, raise it with the owner rather than encoding it silently or fixing it in passing.
4. **Place each check at the smallest size that can catch the bug.** Logic and boundary cases go in small tests, each system boundary (database, queue, external API) gets one medium test, and critical journeys run end to end. When a large test catches something no smaller test does, add the smaller test.
5. **Put doubles at the system boundary only.** Use fakes for external services, the clock and randomness, injected through the agreed seam. Check each fake against the real service with a contract test or a recorded real response, so it does not drift from what it imitates.
6. **Stabilize.** Control time, isolate state per test, wait on conditions with a timeout rather than a fixed sleep, and make the order of tests irrelevant.
7. **Explore.** Run one to three time-boxed charters on the riskiest area and keep notes. Turn each bug found into a regression test at the smallest size that reproduces it.
8. **Measure strength where it is in doubt.** Run mutation testing on the changed code; each surviving mutant is a missing assertion or an equivalence you can explain.

## Pitfalls, stated as practice

- When a test needs to know how the code works inside, move it to the public interface, because tests that mirror the implementation break on refactoring and still pass when behaviour is wrong.
- When tempted to mock a module you own, use the real one and replace only what it calls across the system boundary, because mocks of your own code test your assumptions rather than the system.
- When a test is flaky, quarantine it with an owner and a deadline, then find the cause (time, order, shared state, async waits, an external dependency), because a suite people rerun until green stops being evidence. Count a quarantined test as missing evidence, not as a pass.
- When writing an expected value, derive it from the oracle, because a value captured from the output encodes whatever bug is there.
- When a test fails during the change, fix the code or bring the test to the owner, and read the diff for weakened, skipped or deleted tests, because coding agents have deleted assertions and whole tests to reach green.
- When coverage is low, use it to find untested code, then write behaviour tests there, because coverage shows execution, not checking.
- When end-to-end tests multiply, push checks down a size, because large tests are slow and flaky; keep them for the few journeys that matter most.
- When performance is a criterion, load-test on a production-like environment with a realistic request mix, driven at an arrival rate and ramped past the expected peak, and report percentiles and errors at each step, because a closed loop of virtual users slows down with the server and hides the queueing users would feel, and an average hides the tail.
- When tests need data, build it per test with builders or factories, and keep real personal data and production systems out, for determinism and privacy.
