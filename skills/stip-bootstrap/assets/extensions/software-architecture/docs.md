# software-architecture — docs

## Readers and their needs

Architecture prose drifts as soon as the code moves on. Write little, keep it close to the code, and prefer documents that a check keeps honest.

- **The next engineer or agent who changes this code.** They need the module map: what each module hides, which way dependencies point, and where a new feature of a given kind belongs. A short overview at the root, or a README in each significant module, serves better than a long design document. Use the same names as the code and the project glossary, so a reader can search for a term and land on its implementation.
- **The future decider.** They need a decision record for each one-way door taken in this change: the context, the decision, the reason, and the rejected alternative when someone is likely to propose it again. When this change replaces an earlier decision, write a new record that names the old approach and why it was dropped. Then mark the old record as superseded, so readers stop following it.
- **Reviewers and CI maintainers.** They need to know where each fitness check lives and what property it protects. Then a red check gets understood and fixed rather than disabled. One sentence next to the rule is enough: "The domain package stays free of web imports so business rules can be tested and reused without a server."
- **Operators.** For each runtime component this change adds, they need the owner, the health signal, the rollback path and the reason it exists. Coordinate with the operations documentation the project already keeps rather than starting a parallel one.
- **Beginners joining the project.** A paragraph on how the code is organised and a worked example help most. The example can be as simple as "to add a new report, create a module here, register it there, test it through this interface".

Update an existing overview before writing a new one. Verify every file path, module name and command in it against the current code. A generated dependency graph, or a test that asserts the documented rule, keeps the description true after the next change.
