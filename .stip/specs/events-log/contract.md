# events-log: The engine's event stream, events.ndjson and stip.py events

## Why
The cockpit and the bots (Timon) learn what changed by polling `status --json` and diffing it. That is slow, it misses short states, and every client rebuilds the same diff. The design (docs/design-cockpit-burner.fr.md, phase 1) asks for a versioned event stream next to `status --json`: one line per state change, appended by the engine, readable and followable by any tool. Without it, every bot invents its own polling, and the history of a run is spread over one state file per spec.

## Scope
- The stream uses the same envelope as sbx-burner's event stream (`lab/schema/events.schema.json` there), as the design asks: every line carries `schema_version` (the string `"1"`), `type`, `seq` (an integer, 0 for the first line of the file, then +1 per line, usable as a cursor), `ts` (RFC 3339 with an offset, such as `2026-12-19T21:04:05+01:00`) and `run_id` (the id of the `stip.py run` that wrote it, or null outside a run).
- Every time the engine saves a spec's state (`Stip.save`), it appends one line of type `spec` to `.stip/state/events.ndjson`, with `id` (the spec), `event` (the text of the history entry this save adds) and `status` (the status after the save).
- `stip.py run` (not `--dry-run`) gets a `run_id` and appends a line of type `run` with `status` `start` when it starts and `status` `end` when it ends, also when it ends on an error. The spec lines written during that run carry its `run_id`; lines written by other commands (approve, answer, accept…) carry null.
- `seq` stays consecutive when several specs build in parallel and when another `stip.py` process writes at the same time: appends take a lock on the file. Each line is written with a single append, so lines never interleave.
- Each append starts on a new line: if the file ends with a torn line (a crash in the middle of a write), the next event is still a whole, valid line, and its `seq` follows the last valid line.
- `stip.py events` prints the stream as NDJSON, oldest first, skipping lines that are not valid JSON. Options: `--id <spec>` keeps one spec's lines (run lines are dropped), `--since <seq>` keeps lines whose `seq` is greater, `--follow` prints the selected lines then waits and prints new lines as they are appended, until interrupted.
- No events file yet: `stip.py events` prints nothing and exits 0.
- docs/stip3.md, section "For tools and bots", documents the envelope, the two types, `schema_version`, the use of `seq` as a cursor, and the three options.
- The copies of the engine are regenerated (`python3 scripts/build_skills.py`).

## Out of scope
- Changing `status --json` or its `schema_version`.
- Rotating or truncating the events file.
- The cockpit reading the stream (a later spec).
- Remote delivery (webhooks, sockets).

## Acceptance criteria (EARS)
- AC-1: When the engine saves a spec's state, the system shall append one line of type `spec` to `.stip/state/events.ndjson` with `schema_version` "1", `seq`, an RFC 3339 `ts`, `run_id`, `id`, `event` and `status`, so that a spec's events in the stream match its state history, event for event and in order.
- AC-2: When `stip.py run` builds, the system shall append a `run` line with status `start` before the first spec line of that run and a `run` line with status `end` after the last one, all three kinds carrying the same non-empty `run_id`; spec lines written outside a run shall carry a null `run_id`.
- AC-3: While several specs build in parallel, the system shall keep every line of the events file valid JSON, with `seq` running 0, 1, 2… without gaps or repeats.
- AC-4: When a user runs `stip.py events`, the system shall print every valid line in order; with `--id <spec>` only that spec's lines; with `--since <seq>` only lines whose `seq` is greater.
- AC-5: When a user runs `stip.py events --follow`, the system shall print a line appended after it started within 10 seconds, without exiting.
- AC-6: If the events file ends with a torn line, then the system shall skip it in `stip.py events` and still write the next event as a whole, valid line whose `seq` follows the last valid one.
- AC-7: If no events file exists, then `stip.py events` shall print nothing and exit 0.
- AC-8: When a tool author reads docs/stip3.md, section "For tools and bots", the system shall document `events.ndjson`, its `schema_version`, `seq` as a cursor, and `stip.py events` with `--follow`, `--id` and `--since`.

## Builders' latitude
- Decide alone: where the append lives (in `Stip.save` or a helper), the lock (`fcntl.flock` on POSIX is enough), the shape of `run_id`, the polling interval of `--follow`, internal names, unit tests under `tests/`.
- Park: any change to the state files, to `status --json`, to the HUMAN_ONLY commands, any new dependency, and any change to an acceptance test.

## Risks and rollback
- A slow disk makes every save slower: one small append per save, no fsync required.
- The file grows forever on a busy project: out of scope here, noted for a later rotation spec.
- Rollback: revert the merge; the events file is ignored by git and nothing reads it yet.
