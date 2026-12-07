# cli-tooling — apply

## Method

1. **Inventory the house conventions.** Note the argument parser, flag naming, output formats, the exit-code table, config files and the environment prefix, and reuse them.
2. **Write the interface before the code.** Draft the usage line, examples, flags (long names, plus short ones for frequent flags), defaults, output modes, exit codes and environment variables. Read it as a newcomer would.
3. **Stand up the walking skeleton.** The command parses its arguments, prints `--help` and runs the happy path end to end, and an integration test runs the built binary while capturing stdout, stderr and the exit status. A walking skeleton is the thinnest version that runs through every layer.
4. **Grow it test-first at the binary seam.** For each slice, add the case first (a usage error, a runtime failure, a non-TTY run, `--json` compared with a fixture), then make it pass.
5. **Route streams and status deliberately.** Send every exit through one code table. Let colour, paging and progress depend on the TTY. Resolve configuration in a documented order: flags, then environment, then project, user and system config.
6. **Make it safe.** Validate before any side effect, keep commands idempotent where possible, offer a dry run for changes, and make network timeouts configurable.
7. **Handle signals and pipes.** Exit on SIGINT within a bounded time, and treat a broken pipe as a normal end.
8. **For a TUI, wrap the session in one guard.** Enter raw mode and the alternate screen through a single guard that restores the terminal on normal exit, error, panic and signal, and provide the non-TTY path alongside it.
9. **Prepare the release.** Make `--version` identify the exact build, ship completions and a man page or web help, print update notices on stderr where they are easy to silence, and keep any telemetry opt-in.

## Pitfalls, stated as practice

### Streams and status

- When printing anything that is not the requested data, write it to stderr, because one banner or progress line on stdout breaks every pipe and JSON consumer.
- When a run fails for any reason, return non-zero and use the documented code, because CI and scripts branch on status, not on text.
- When an error occurs, rewrite it for a person and put the fix last, where the eye lands near the prompt. Keep stack traces behind a debug flag.

### Interaction and safety

- When about to prompt, colour, page or animate, check that the stream concerned is a TTY, because otherwise CI jobs hang and logs fill with escape codes. Stdout can be piped while stderr still reaches the terminal. For colour, let an explicit flag such as `--color=never` win, then a non-empty `NO_COLOR`, then `TERM=dumb`, then TTY detection.
- When an action is destructive, scale the confirmation to the risk and keep a scriptable `--force` or `--confirm=<name>`, so that automation stays possible without making accidents easy.
- When a command needs a secret, read it from a file, stdin or the environment the project already uses, because flags leak into process listings and shell history.
- When the work takes more than a moment, print something before network calls and show progress on stderr, because silence reads as a hang.

### Terminal UIs

- When entering raw mode or the alternate screen, restore both on every exit path, panic hooks and Ctrl-Z suspend included, because a crashed TUI otherwise leaves the shell without echo or cursor. SIGKILL cannot be caught, so document `reset` for that case.
- When stdin or stdout is not a TTY, fall back to plain line output or refuse with a message naming the non-interactive command, because a full-screen UI in a pipe writes escape codes into files.
- When displaying text the tool did not write, escape or strip control characters (ESC above all, plus carriage return, backspace, DEL and the C1 range), keeping newline and tab only where the layout expects them, because a hostile file name or log line can otherwise drive the user's terminal or overwrite what it shows. The same holds for plain CLI output.
- When designing keys, keep the terminal's own keys working, show key hints on screen, offer a help overlay, and make every action reachable from the keyboard. Redraw on resize, and keep the narrowest supported width usable.
- When showing progress, offer a static status line in plain or accessible mode, because screen readers read a redrawn spinner as noise.

### Compatibility

- When changing machine output, flags or exit codes, change them additively, or bump the major version with a deprecation period, because scripts break silently.
- When naming subcommands, add explicit aliases rather than prefix matching or a catch-all, so that future subcommands can be added without breaking scripts.
