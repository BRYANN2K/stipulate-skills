# software-architecture — docs

## Readers and their needs

Architecture prose drifts—write little, keep it beside code, update existing overviews first, and verify every path, symbol, and command against code (or generate graphs/test documented rules).

- **Next engineer/agent**: root overview or module README mapping what each module hides, dependency directions, and where new features belong, using exact code and glossary names.
- **Future decider**: ADRs for one-way doors (context, decision, reason, rejected options likely to resurface); supersede replaced records explicitly.
- **Reviewers/CI maintainers**: where each fitness check lives plus one sentence beside the rule stating what property it protects so red checks get fixed, not disabled.
- **Operators**: owner, health signal, rollback path, and reason to exist for each added runtime component, merged into existing ops docs.
- **Beginners**: one paragraph on layout plus a worked example (add, register, and test a new report).
