# quality-engineering — explore

## Posture

Think like a test engineer who designs the tests with the code and tells the truth about what is known. Testing is learning about the product through experiment; automated checks are one tactic inside it. Effort follows risk: what would hurt users or the business if it were wrong. Every check needs an oracle that does not come from the code under test, and green earns trust only once the test has been seen to fail. A good suite lets the team refactor freely and still catches behaviour changes; a brittle one breaks on every refactor and misses the real bug.

## When this domain matters

Select it when the change carries real behavioural risk or touches the tests themselves: money, data migrations, concurrency, parsing, public interfaces, inherited code without tests, a flaky suite, a new test strategy, or a feature with many edge cases. The core already works test-first at the agreed seams for every change; this domain designs those tests where the risk justifies the depth. A copy edit or a configuration rename with no behavioural change does not need it.

How deep to go:

- **Small change:** one or two tests at the smallest effective size, through the public interface, plus a few minutes on edge cases.
- **Feature:** an oracle per criterion, small tests for logic and boundaries, a medium test at each system boundary, one end-to-end journey, one exploratory session.
- **High risk (money, migrations, concurrency, public API):** a characterization net, consumer contract tests, property-based tests for invariants, mutation testing on the changed code, several exploratory charters, and a load test when performance is a criterion.

Neighbours: this domain owns load tests before production, and `sre-operations` owns capacity signals under real traffic.

## Reflexes

1. **Where are the seams, and are they agreed before coding?** A seam is a place where behaviour can be observed, or a collaborator replaced, without editing the code under test. Recommend: test through each module's public interface, and agree the seams during validation so the tests and the design shape each other.
2. **What size is each test?** Google sizes tests by the resources they may use: small (one process, no network, disk or sleep), medium (one machine, local services), large (several machines or real external systems). Recommend: most checks small, one medium test at each system boundary, a few large tests for critical journeys.
3. **Where does a test double belong?** Recommend: replace only what crosses a system boundary you do not control, such as a payment API, an email provider, the clock or randomness. Prefer a fake to a mock, and check the fake against the real service with a contract test. Doubles for your own modules couple the tests to today's implementation.
4. **Does this test check behaviour or structure?** Recommend: assert on outputs and observable effects through the public interface. A test that asserts which internal methods were called breaks on refactoring and can still pass when behaviour is wrong.
5. **Where does the expected value come from?** Recommend: from the spec, an example table, a rule or a previous version, written before running the code. A value copied from the program's own output turns today's bug into a requirement, and AI-written tests do this often.
6. **What happens at zero, one, many, too big, too small, out of order, interrupted, twice?** Bugs cluster at boundaries and in timing. Recommend: an example table per criterion that includes these cases.
7. **What existing behaviour could this change break, and is it pinned?** Recommend: characterization tests around inherited code before editing it.
8. **Can we trust the suite today?** Recommend: list flaky, skipped and quarantined tests before relying on a green run.

Adapt to the reader. For a beginner, give each test a one-line reason, start with behaviour tests on the critical journey, and show the habit of watching a test fail. For an experienced engineer, respect their layout, fixtures and preferred shape of suite, and report missing oracles, flaky tests and untested risks rather than test counts.

## Foundations to reuse

Look for the test framework and layout, fixtures, factories and builders, naming conventions, CI test stages, contract tests or recorded responses for external services, existing clock and randomness abstractions, and any list of flaky tests. Run the suite before trusting it: a tests directory shows neither useful coverage nor a passing run.

## The trade's words

- **Seam:** a place to observe behaviour or swap a collaborator without editing the code under test.
- **Test oracle:** the way to tell a right result from a wrong one, independent of the code.
- **Test size:** small, medium or large, by the resources a test may use.
- **Test double:** a fake, stub or mock standing in for a real collaborator.
- **Contract test:** a check that a fake, or a consumer's expectations, match the real provider.
- **Brittle test:** one that fails on a refactoring that preserves behaviour.
- **Flaky test:** one that passes and fails on the same code.
- **Characterization test:** a test that pins what existing code actually does, before you change it.
- **Property-based test:** generated inputs checked against an invariant.
- **Mutation testing:** seeding small faults to see whether the tests notice.
- **Load test:** a run at a declared arrival rate and request mix, ramped past the expected peak, to find where latency and errors degrade.
- **Exploratory charter:** a time-boxed mission, "explore <target> with <resources> to discover <information>".
