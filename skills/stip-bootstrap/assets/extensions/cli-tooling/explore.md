# cli-tooling — explore

## Posture

Serve a human needing guidance and a script needing an unmoving contract. Design for humans first (examples-first help, errors ending with the fix, near-instant output), while treating every machine-observable surface (exit codes, stdout format, flags, env vars, greppable text) as public API under Hyrum's law; for TUIs, restore the borrowed terminal on every exit path. Scale depth: **private script** (help, stderr errors, non-zero exit); **public/CI command** (fixture-checked machine output, compatibility test vs. previous release, deprecation policy); **destructive/authenticated** (dry run, risk-scaled confirmation, secret intake/redaction); **TUI** (restore on every exit, non-TTY fallback, sanitized untrusted text, key map).

## Reflexes

- **Data or message?** One stdout banner breaks every pipe; send data to stdout, diagnostics to stderr, human output by default, `--json` once scripts consume it.
- **Exit status per outcome?** Scripts branch on status, not text: 0 success, non-zero failure (2 for usage), distinct codes only where callers branch, documented table.
- **Off-TTY (CI, cron, pipe)?** Prompt only if stdin is a TTY (else fail fast naming the flag); gate colour, paging, and animation on TTY, `NO_COLOR`, and `TERM=dumb`.
- **Newcomer success from `--help` alone?** Usage line, common examples first, every flag with default, link to fuller docs.
- **Ctrl-C, closed pipe (`tool | head`), or TUI crash?** Bounded-time exit, resumable re-runs, quiet `SIGPIPE`, terminal restore first in TUIs.
- **Where does on-screen text come from?** Filenames, logs, API responses, and commits can hold escape sequences that rewrite screens, spoof output, change titles, or inject input; neutralize control chars in untrusted text.
- **Destructive ops and secret intake?** Validate before side effects, offer dry runs, scale confirmation to risk, read secrets from files/stdin (flags leak in `ps`).
- **Additive change?** SemVer machine output, flags, and exit codes with deprecation warnings; keep human wording free to evolve.

## Foundations to reuse

Argument parser, flag style, subcommand tree, output layer (TTY, colour, JSON, progress), exit-code table, config precedence, env prefix, TUI framework/restore hooks, binary integration tests, output fixtures, and completion/man-page generators.
