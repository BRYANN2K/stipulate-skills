# quality-engineering — docs

## Readers and their needs

- **Developers:** how to run each test size locally and in CI, where fixtures, builders and fakes live, which seams exist and how to inject a double through them, and how to write a characterization test before touching inherited code.
- **Reviewers:** a short risk-to-test map: each criterion, its oracle, the tests that cover it, and what was not tested and why.
- **Whoever maintains the suite:** the flaky-test list with owner, cause if known and deadline; the quarantine practice; the contract tests to refresh when a provider changes its API.
- **Future maintainers:** a decision record when the team chooses a test strategy with lasting cost, such as contract tests in place of a shared staging environment, or accepts a known untested risk.
