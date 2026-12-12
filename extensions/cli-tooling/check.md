# cli-tooling — check

## Review lens

Exercise the built binary three ways: script (piped, non-TTY, status), newcomer (`--help`, bad args), adversarial (Ctrl-C, closed pipe, crashed TUI, hostile text). Acceptable work passes interactively; good work holds its pipe/CI contract, teaches via help/errors, and leaves the terminal clean.

## Observations that count as evidence

- Built-binary tests asserting stdout, stderr, status for success, usage error, runtime failure, non-TTY.
- `--json` parsed by `jq` matching fixtures/schema.
- Stdin `/dev/null`, redirected stdout, `NO_COLOR`: zero prompts or ANSI escapes.
- `tool | head -1` exiting cleanly without traceback.
- Ctrl-C during longest op stopping cleanly without corruption; re-run finishes.
- TUI forced panic, `SIGINT`, `SIGTERM`: `stty -a` shows echo/canonical mode restored, cursor visible.
- Escape-sequence fixture in filenames/messages displayed neutralized, never interpreted.
- `ps`, shell history, logs, stdout, stderr secret-free.

*Does not count:* interactive pass alone, untested flags/codes, untested help text, TUIs tested only on normal quit.

## Failure path to exercise

CLI: pipe machine output to a parser off-TTY to catch stray stdout banners breaking JSON. TUI: panic inside the UI loop and verify echo and cursor return.

## Candidate criteria

- `--help` shows usage, >= 1 example, flags + defaults; `--version` names build; both exit 0.
- Success, usage error, runtime failure return documented codes; diagnostics on stderr only.
- `--json` parses cleanly with zero stray stdout bytes, matching fixture/schema.
- Off-TTY stdin never prompts; fails fast naming required flag.
- `NO_COLOR` or redirected stdout yields zero ANSI escapes.
- Ctrl-C stops longest op cleanly without corruption; re-run completes.
- TUI restores terminal after quit, error, panic, `SIGINT`; falls back off-TTY.
- Untrusted text neutralizes control chars.
- Prior-release scripts work, or breaks ship as a documented major version.

## Limits

Unavailable platforms/emulators (Windows console, other terminals), screen-reader ergonomics, and private scripts stay `unverified` with reason; one terminal never proves all.
