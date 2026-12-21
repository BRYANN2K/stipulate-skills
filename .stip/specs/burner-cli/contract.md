# burner-cli: call burner with its public --yes --json flags

## Why
The engine runs burner in three places: the spec's QA (`qa`), the promotion QA (`promote --qa`) and the sandboxed builders (`builder_sandbox`). It calls `burner run <recipe> ... --events -`. `--events` is a flag of burner's internal Python runner, not of the `burner` command people install. That command's machine mode is `--yes --json`: never prompt, events as NDJSON on stdout (sbx-burner docs/getting-started.md). The first real run on stip3-lab failed on every attempt with `flag provided but not defined: -events`, in 0.8 s, and spent the spec's whole attempt budget. So none of the three features works with a real burner today. The acceptance tests did not see it because their fake burner accepted any flag.

## Scope
- Every `burner run` the engine starts (QA, promotion QA, sandboxed builder) passes `--yes` and `--json`, and never `--events`. Events are still read from stdout, the same NDJSON as before.
- The acceptance tests of qa-run, builder-sandbox and promote-qa already expect this. Their fake burner now refuses `--events`, and refuses a run without `--yes` and `--json`, like the real one (exit 2, usage on stderr). They must pass again.
- A sandboxed builder step that burner refuses at once (exit 2 and no `done` event) is not a normal red attempt: the spec parks with a reason that starts with `burner refused the run` and quotes burner's error line (for example `flag provided but not defined: -events`), not its usage listing, instead of spending every attempt in a second.
- docs/stip3.md shows `--yes --json` in the three command lines and no longer mentions `--events`.

## Out of scope
- `burner preview` (`try --sandbox`): it already uses `--json`.
- Any change in sbx-burner.
- QA that burner refuses: it already reports the recipe as unavailable, with the reason.

## Acceptance criteria (EARS)
- AC-1: When the engine runs the spec's QA, the promotion QA or a sandboxed builder step, it shall call `burner run` with `--yes` and `--json`, without `--events`, and shall read burner's events from stdout as before.
- AC-2: If burner refuses a sandboxed builder step (exit 2, no `done` event), then the spec shall park after that one step with a reason that starts with `burner refused the run` and quotes burner's error line, and no other attempt shall start.
- AC-3: When a reader opens docs/stip3.md, its burner command lines shall show `--yes --json` and the page shall not mention `--events`.

## How it is tested
- AC-1: the three suites with a strict fake burner
  1. Run the acceptance tests of qa-run, builder-sandbox and promote-qa: their fake burner exits 2 on `--events`, and without `--yes` and `--json`.
  → All pass: each run gets `--yes` and `--json`, no `--events`, and the QA counts and the patch are read as before.
- AC-2: a refused sandbox step parks the spec
  1. Set `builder_sandbox`, with a fake burner that prints, like the real one, `recipe catalog updated: a → b`, then `flag provided but not defined: -bogus`, then its usage listing ending with `usage: burner run <recipe> [flags]`, and exits 2 with no event.
  2. Run the spec.
  → The spec is parked; its reason starts with `burner refused the run` and contains `flag provided but not defined: -bogus`; burner was called once.
- AC-3: the docs
  1. Read docs/stip3.md.
  → Its `burner run` lines contain `--yes --json`; `--events` appears nowhere.

## Builders' latitude
- Decide alone: where the flags are added (one shared helper is welcome), the wording of internal messages.
- Park: a change in how events are read, or in sbx-burner.

## Risks and rollback
- An old burner without `--json`: it refuses the flag, and AC-2 parks the spec with burner's own message, which names the problem.
- Rollback: revert the merge commit.
