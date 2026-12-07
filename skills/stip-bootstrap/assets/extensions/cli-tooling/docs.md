# cli-tooling — docs

## Readers and their needs

- **People at the terminal** need `--help` that leads with examples, a man page or web help for depth, and errors that point to the fix. For a TUI, they also need the key map, and `reset` as the recovery when the process was killed outright.
- **Script and CI authors** need the exit-code table, the machine-output schema and how it is versioned, the environment variables, the config file locations and their precedence, and the flags that make a run non-interactive.
- **Maintainers** need to know where the exit-code table and the output layer live, how to add a command that follows the house conventions, and how the output fixtures are updated.
- **Everyone upgrading** needs a changelog that names interface changes, and deprecations with the release in which the old behaviour goes away.

Generate help, completions and the man page from the same definitions as the parser where the tooling allows it, because hand-written copies drift from the flags they describe. Run every documented example as part of the tests, so that the documentation fails when the tool changes.
