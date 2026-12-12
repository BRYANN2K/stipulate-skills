# cli-tooling — docs

## Readers and their needs

- **Terminal users**: examples-first `--help`, man page or web help for depth, errors ending with the fix, and (for TUIs) key map plus `reset` recovery after `SIGKILL`.
- **Script and CI authors**: exit-code table, machine-output schema and versioning rules, environment variables, config file locations and precedence, and non-interactive flags.
- **Maintainers**: locations of the exit-code table and output layer, how to add convention-compliant commands, and how to update output fixtures.
- **Upgraders**: changelog listing interface changes and deprecations with removal versions.

Generate help, completions, and man pages from parser definitions wherever tooling allows so copies cannot drift, and execute every documented example in tests so docs fail when behaviour changes.
