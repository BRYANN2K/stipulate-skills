# quality-engineering — docs

## Readers and their needs

- **Developers:** Commands to run each test size locally and in CI, locations of fixtures/builders/fakes, available seams and how to inject boundary doubles, and how to write characterization tests before modifying inherited code.
- **Reviewers:** Compact risk-to-test map linking each criterion to its oracle, covering tests, and explicitly untested areas with rationale.
- **Suite maintainers:** Flaky-test register (owner, suspected cause, deadline), quarantine policy, and which contract tests must be refreshed when external provider APIs change.
- **Future maintainers:** Decision records for lasting test-strategy trade-offs (e.g., contract tests replacing shared staging) or explicitly accepted untested risks.
