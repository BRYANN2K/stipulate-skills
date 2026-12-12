# quality-engineering — sources

Practitioner sources behind this extension, consulted on 2026-12-06. The phase files adapt them as craft. Standards such as ISO/IEC 25010 and ISO/IEC/IEEE 29119 remain available as governance vocabulary when a project declares them, but they no longer shape the method.

## Test design

- [Software Engineering at Google, ch. 11 "Testing Overview"](https://abseil.io/resources/swe-book/html/ch11.html), Adam Bender: test size versus scope, the 80/15/5 mix, coverage limits.
- [Ch. 12 "Unit Testing"](https://abseil.io/resources/swe-book/html/ch12.html), Erik Kuefler: test through public APIs, test behaviours, unchanging tests.
- [Ch. 13 "Test Doubles"](https://abseil.io/resources/swe-book/html/ch13.html), Andrew Trenk and Dillon Bly: prefer real implementations, then fakes, and check fakes against the real thing.
- [Test Sizes](https://testing.googleblog.com/2010/12/test-sizes.html), Simon Stewart, Google Testing Blog (2010): small, medium, large by resources.
- [The Practical Test Pyramid](https://martinfowler.com/articles/practical-test-pyramid.html), Ham Vocke (2018): placing tests, contract tests, keeping tests away from production.
- [On the Diverse And Fantastical Shapes of Testing](https://martinfowler.com/articles/2021-test-shapes.html), Martin Fowler (2021): pyramid versus trophy is mostly about definitions.
- [Mocks Aren't Stubs](https://martinfowler.com/articles/mocksArentStubs.html), Martin Fowler: doubles, and the cost of verifying interactions.
- [Test Desiderata](https://testdesiderata.com/), Kent Beck: structure-insensitive, behaviour-sensitive tests and their trade-offs.
- [Canon TDD](https://newsletter.kentbeck.com/p/canon-tdd) (2023) and [Genie wants to leap](https://newsletter.kentbeck.com/p/genie-wants-to-leap) (2025), Kent Beck: copied expected values; agents deleting assertions and tests.
- [Characterization test](https://en.wikipedia.org/wiki/Characterization_test), Wikipedia (secondary): Michael Feathers' practice for legacy code.

## Flakiness and test strength

- [Eradicating Non-Determinism in Tests](https://martinfowler.com/articles/nonDeterminism.html), Martin Fowler (2011): causes of flakiness, quarantine.
- [Flaky Tests at Google and How We Mitigate Them](https://testing.googleblog.com/2016/05/flaky-tests-at-google-and-how-we.html), John Micco (2016).
- [Practical Mutation Testing at Scale](https://arxiv.org/abs/2102.11378), Petrović, Ivanković, Fraser and Just, IEEE TSE (2021): mutants on changed code, surfaced at code review.
- [Can we find bugs using LLM-generated oracles?](https://arxiv.org/abs/2410.21136), Konstantinou, Degiovanni and Papadakis (2024): LLM-generated oracles mainly capture actual rather than expected behaviour.
- [Testing for Reliability](https://sre.google/sre-book/testing-reliability/), Google SRE book, ch. 17: load and stress tests before production.
- [What is property-based testing?](https://hypothesis.works/articles/what-is-property-based-testing/), David MacIver (2016).

## Testing as investigation

- [Testing and Checking Refined](https://www.satisfice.com/blog/archives/856), James Bach and Michael Bolton: testing versus checking.
- [Rapid Software Testing methodology](https://www.satisfice.com/rapid-testing-methodology), James Bach: risk-proportional depth, heuristics.
- [FEW HICCUPPS](https://developsense.com/blog/2012/07/few-hiccupps), Michael Bolton: oracle heuristics.
- [Test Heuristics Cheat Sheet](https://www.ministryoftesting.com/articles/test-heuristics-cheat-sheet), Elisabeth Hendrickson, James Lyndsay and Dale Emery: zero-one-many, follow the data, interruptions.
- [Explore It!](https://www.oreilly.com/library/view/explore-it/9781941222584/), Elisabeth Hendrickson (2013): charters and exploratory sessions.

## Credit

The seams agreed in advance, the distinction between good and brittle tests, and doubles reserved for system boundaries follow the [`tdd` skill](https://github.com/mattpocock/skills/tree/main/skills/engineering/tdd) in Matt Pocock's [skills](https://github.com/mattpocock/skills) repository (MIT licence), adapted to Stip.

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
