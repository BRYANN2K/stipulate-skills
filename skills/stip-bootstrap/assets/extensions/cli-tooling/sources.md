# cli-tooling — sources

Sources were accessed on 2026-12-06, and the terminal UI and escape-sequence sources on 2026-12-07.

## Interface design

- [Command Line Interface Guidelines](https://clig.dev/) — Aanand Prasad, Ben Firshman, Carl Tashian, Eva Parish. Human-first design, streams, help, errors, TTY rules, prompts, confirmation, responsiveness, Ctrl-C, precedence, secrets, future-proofing, telemetry consent.
- [12 Factor CLI Apps](https://jdxcode.medium.com/12-factor-cli-apps-dd3c227a0e46) — Jeff Dickey. Read through the mirror at [charlesreid1.com](https://www.charlesreid1.com/wiki/12_Factor_CLI_Apps) because Medium blocked automated access.
- [Utility Conventions](https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html) — The Open Group, POSIX.1-2024. Utility syntax guidelines, `--`, and `-` for stdin and stdout.
- [Command-Line Interfaces](https://www.gnu.org/prep/standards/html_node/Command_002dLine-Interfaces.html) — GNU Coding Standards. Long options, `--help` and `--version`.
- [Formatting](https://cli.github.com/manual/gh_help_formatting) and [Environment](https://cli.github.com/manual/gh_help_environment) — GitHub CLI manual. `--json`, `--jq` and templates; prompt, colour and update-notifier variables.

## Streams, status and signals

- [Exit Status](https://www.gnu.org/software/bash/manual/html_node/Exit-Status.html) — GNU Bash manual. Zero versus non-zero, 2 for incorrect usage, 128+N for signals.
- [sysexits](https://man.freebsd.org/cgi/man.cgi?query=sysexits&sektion=3) — FreeBSD. The `sysexits` codes, now marked as discouraged.
- [signal](https://docs.python.org/3/library/signal.html) — Python documentation. SIGPIPE when piping into `head`, and quiet handling.
- [NO_COLOR](https://no-color.org/) — The `NO_COLOR` convention and its overrides.
- [XDG Base Directory Specification](https://specifications.freedesktop.org/basedir/latest/) — freedesktop.org. Config and cache locations.

## Terminal UIs and untrusted text

- [Setup Panic Hooks](https://ratatui.rs/recipes/apps/panic-hooks/) — Ratatui. Leaving raw mode and the alternate screen before the panic handler runs.
- [ANSI Terminal security in 2023 and finding 10 CVEs](https://dgl.cx/2023/09/ansi-terminal-security) — David Leadbeater. What escape sequences in untrusted output can do, and neutralizing ESC.
- [CWE-150: Improper Neutralization of Escape, Meta, or Control Sequences](https://cwe.mitre.org/data/definitions/150.html) — MITRE.
- [Building a more accessible GitHub CLI](https://blog.github.com/engineering/user-experience/building-a-more-accessible-github-cli/) — Ryan Hecht, Andrew Feller, GitHub. Static progress text instead of spinners, prompts for screen readers, the 16-colour ANSI palette.

## Compatibility and testing

- [Hyrum's Law](https://www.hyrumslaw.com/) — Hyrum Wright. Observable behaviour becomes a contract.
- [Semantic Versioning](https://semver.org/) — Tom Preston-Werner. A declared public API, and a major version for incompatible changes.
- [Testing](https://rust-cli.github.io/book/tutorial/testing.html) — Rust CLI Working Group. Integration tests on the built binary, asserting on output and status.

## Credit

The writing approach follows Stip's guide for agent-facing text, adapted from Matt Pocock's `writing-for-agents` skill ([mattpocock/skills](https://github.com/mattpocock/skills), MIT).

## The trade's words

- **stdout / stderr:** the data stream versus the diagnostic stream.
- **Exit status:** the 0–255 result code that scripts test.
- **TTY / `isatty`:** whether a stream is attached to a terminal.
- **SIGINT / SIGPIPE:** the interrupt from Ctrl-C, and the signal for writing to a closed pipe.
- **Raw mode / alternate screen:** terminal states a TUI enters to read single keys and draw full-screen, and has to leave on exit.
- **Escape sequence:** bytes starting with ESC that a terminal interprets as commands rather than text.
- **Idempotent:** running twice has the same effect as running once.
- **Dry run:** a preview of what a command would change, with no side effects.
- **`NO_COLOR`:** an environment variable that, when set to any non-empty value, turns off ANSI colour.
- **Hyrum's law:** every observable behaviour ends up depended on.
