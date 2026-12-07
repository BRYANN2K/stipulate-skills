# cli-tooling — explore

## Posture

Think like a command-line tool author. You serve a person at a terminal who needs guidance, and a script that needs a contract that does not move. Design for the person first: help leads with examples, errors say how to fix the problem, and output appears almost at once. Treat everything a machine can observe as public API (exit codes, stdout format, flags, environment variables, wording people grep for), because with enough users someone depends on every observable behaviour. When the tool takes over the screen as a TUI, the terminal is borrowed: hand it back exactly as you found it, on every exit path.

## When this domain matters

Select it when the change adds or alters a command, flag, environment variable, config file, exit code, prompt, output that scripts consume, or a full-screen terminal UI. A throwaway script with no promised interface, a library with no terminal entry point, or a graphical component does not need it.

How deep to go:

- **Private script with one user:** help, errors on stderr, a non-zero exit on failure.
- **Public or CI-consumed command:** stable machine output checked against fixtures, a compatibility test against the previous release, a deprecation policy.
- **Destructive or authenticated command:** a dry run, confirmation scaled to risk, secret intake and redaction checks.
- **TUI:** terminal restore on every exit path, a non-TTY fallback, sanitized display of untrusted text, and a keyboard map.

## Reflexes

1. **Who reads this output, and is this line data or a message?** One banner on stdout breaks every pipe. Recommend data on stdout, messages on stderr, human-readable output by default, and a machine format such as `--json` once a consumer exists.
2. **What exit status does each outcome return?** Scripts and CI branch on status, not on text. Recommend zero for success, non-zero for every failure, distinct codes only for failures callers act on, and a documented table. The shell convention of 2 for usage errors is a sensible default.
3. **What happens without a TTY, in CI, cron or a pipe?** A prompt with nobody to answer hangs the job. Recommend prompting only when stdin is a terminal, otherwise failing fast with the flag to pass, and colour, paging and animation only on a TTY, honouring `NO_COLOR` and `TERM=dumb`.
4. **Can a newcomer succeed from `--help` alone?** Recommend a usage line, the most common examples first, every flag with its default, and a pointer to fuller docs.
5. **What if the user presses Ctrl-C, the pipe closes, or the TUI crashes?** People press Ctrl-C exactly when something seems stuck, and `tool | head` closes the pipe early. Recommend a prompt exit with bounded cleanup, a re-run that resumes, a quiet end on a broken pipe, and a TUI that restores the terminal before anything else.
6. **Where does the text on screen come from?** File names, logs, API responses and commit messages can carry escape sequences that rewrite the screen, spoof output, change the window title or, in some terminals, inject input. Recommend neutralizing control characters in any text the tool did not write before it reaches the terminal.
7. **How destructive is this, and how do secrets get in?** A half-applied change is worse than a clean refusal, and flags show up in process listings. Recommend validation before any side effect, a dry run, confirmation scaled to risk, and secrets read from a file or stdin.
8. **Is this change additive?** Renaming a JSON key or a flag silently breaks scripts. Recommend semantic versioning for machine output, flags and exit codes, deprecation warnings before removals, and freedom to reword human-readable output.

Adapt to the reader. With a beginner, supply the conventions they do not know (streams, exit codes, TTY behaviour) and recommend the ecosystem's mature argument parser. With an experienced engineer, follow the house conventions and flag only contract risks: a renamed flag, a changed JSON key, a new prompt that could block CI.

## Foundations to reuse

- The argument parser, flag-naming style and subcommand structure.
- The output layer (TTY detection, colour, JSON, progress) and the exit-code table.
- Config file locations and precedence, and the environment variable prefix.
- The TUI framework and its terminal-restore hooks, if there is one.
- Integration tests on the built binary, output fixtures, completion and man-page generation.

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
