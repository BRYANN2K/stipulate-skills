# cli-tooling — apply

## Method

1. **Inventory conventions:** reuse parser, flag style, output formats, exit codes, config files, env prefix.
2. **Design interface first:** usage, examples, flags (long + frequent short), defaults, output modes, exit codes, env vars; read as newcomer.
3. **Walking skeleton (binary seam):** parse args, `--help`, happy path end to end, binary test asserting stdout, stderr, exit status.
4. **Test-first slices:** failing binary tests for usage error, runtime failure, non-TTY, `--json` fixture first.
5. **Streams, status, config:** single exit table; TTY-gated colour/paging/progress; precedence flags -> env -> project -> user -> system.
6. **Safety:** validate before side effects, prefer idempotency, `--dry-run`, configurable timeouts.
7. **Signals & pipes:** bounded-time `SIGINT` cleanup; `SIGPIPE` exits cleanly.
8. **TUI session guard:** one guard for raw mode + alternate screen restoring on exit, error, panic, signal, plus non-TTY fallback.
9. **Release:** exact build in `--version`, completions + man/web help, silenceable stderr update notices, opt-in telemetry.

*Tailoring:* Teach beginners streams, exit codes, and TTY rules with a mature parser; for experienced engineers, match conventions and flag only contract breaks (renamed flags, JSON key changes, CI-blocking prompts).

## Pitfalls

- Non-data goes to stderr: one stdout banner breaks pipes/JSON.
- Documented non-zero exit codes on every failure.
- Human errors with fix last near prompt; stack traces behind debug flag.
- Check each stream's TTY before prompting/colour/paging/animation; colour = `--color=never` > non-empty `NO_COLOR` > `TERM=dumb` > TTY.
- Risk-scaled confirmation + scriptable `--force`/`--confirm=<name>`.
- Secrets via files, stdin, or env vars—never flags (leak in `ps`/history).
- Immediate feedback before slow network work; progress on stderr.
- Restore raw mode + alternate screen on all TUI exits (panic hooks, Ctrl-Z); document `reset` for `SIGKILL`.
- Off-TTY TUI falls back to plain output or refuses naming the non-interactive command.
- Neutralize control chars (ESC, CR, BS, DEL, C1; keep newline/tab where expected) in untrusted text.
- Preserve terminal keys, key hints + help overlay, min-width redraw, static status lines over spinners.
- Evolve machine output/flags/codes additively (or major-bump + deprecation); explicit aliases over prefix/catch-all matching.
