# cli-tooling — check

## Review lens

Run the binary three ways. First as a script would: in a pipe, without a TTY, checking the status. Then as a newcomer would: `--help`, then a wrong argument. Then try to break it: Ctrl-C, a closed pipe, a crashed TUI, hostile text. Acceptable work runs the happy path in the author's terminal. Good work keeps its contract in a pipe and in CI, teaches through its help and errors, and leaves the terminal clean.

## Observations that count as evidence

- Integration tests that run the built binary and capture stdout, stderr and the exit status for success, usage errors, runtime failures and non-TTY runs.
- `--json` output parsed by a standard tool such as `jq`, and matching the checked-in fixture or schema.
- A run with stdin from `/dev/null` and stdout redirected, showing no prompt and no escape sequences, and the same with `NO_COLOR` set.
- `tool | head -1` ending without a traceback.
- Ctrl-C during the longest operation, stopping within a bounded time without corrupting state, and a re-run that completes the work.
- For a TUI: after a forced panic and after SIGINT and SIGTERM, `stty -a` shows echo and canonical mode restored, and the cursor is visible.
- A fixture containing escape sequences in a file name or message, displayed escaped rather than interpreted.
- Process listings, shell history, logs and both output streams free of secrets.

Manual success in the author's interactive terminal is weak evidence, because a TTY is present and colour is on. A documented flag does not prove its exit code, and help text that exists has not been shown to teach until a newcomer's task succeeds from it. A TUI tested only through its normal quit has not been tested on the path that breaks.

## The failure path to exercise

The classic break: the command works in a terminal but prints a banner to stdout, which breaks the JSON in a pipeline. Pipe the machine output into a parser in a non-TTY environment and check for stray bytes.

For a TUI, the classic break is the crash that leaves the terminal in raw mode. Trigger a panic inside the UI loop, and check that the shell echoes input and shows the cursor afterwards.

## Candidate criteria

- `--help` shows usage, at least one example and every flag with its default. `--version` identifies the build. Both exit 0.
- Success, invalid usage and runtime failure each return their documented exit status, and diagnostics appear only on stderr.
- `--json` output parses with a standard tool, carries no extra bytes on stdout, and matches the checked-in fixture or schema.
- With stdin not a TTY, the command never waits on a prompt. It fails fast and names the flag to use instead.
- With `NO_COLOR` set or stdout redirected, the output contains no ANSI escape sequences.
- Ctrl-C during the longest operation stops within a bounded time without corrupting state, and a re-run completes the work.
- The TUI restores the terminal after a normal quit, an error, a panic and SIGINT, and falls back to plain output when not on a TTY.
- Untrusted text is displayed with control characters neutralized.
- A script written against the previous release still works, or the break ships as a documented major version.

## Limits

Some outcomes are beyond an agent alone: terminals and platforms it cannot run (a Windows console, other emulators), real screen-reader use, and the private scripts users already wrote against the old behaviour. These criteria stay unverified with their reason, and a check run in one terminal is not reported as covering all of them.
