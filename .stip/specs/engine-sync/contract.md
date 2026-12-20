# engine-sync: The repository check fails when the installed engine drifts from scripts/

## Why
This repository builds Stip with Stip: the engine that runs the builds is `.stip/stip.py` (with `.stip/stip_tui.py`), a copy of `scripts/stip.py`. A merge updates `scripts/` but nothing keeps the copy in step, so on 2026-12-20 the run used an engine older than the code on `stip3` until the copies were synced by hand (commit 3292051). `scripts/build_skills.py` already regenerates and checks every other copy of the engine; the installed one should be one of them.

## Scope
- `scripts/build_skills.py` copies `scripts/stip.py` and `scripts/stip_tui.py` to `.stip/` when the repository has a `.stip/` folder, and `--check` reports them when they differ.
- `scripts/check.sh` already runs `build_skills.py --check`, so the repository check fails on a drifted engine.
- `CONTRIBUTING.md` says so.

## Out of scope
- Projects that use Stip: they install the engine with `stip.py init`, not with this script.
- Syncing the engine during a run.

## Acceptance criteria (EARS)
- AC-1: When `.stip/stip.py` or `.stip/stip_tui.py` differs from its source in `scripts/`, `python3 scripts/build_skills.py --check` shall exit 1 and name the file.
- AC-2: When `python3 scripts/build_skills.py` runs in a repository with a `.stip/` folder, it shall write `.stip/stip.py` and `.stip/stip_tui.py` from `scripts/`, after which `--check` exits 0.
- AC-3: If the repository has no `.stip/` folder, then `build_skills.py` shall create none and `--check` shall not report the installed engine.
- AC-4: When a reader opens `CONTRIBUTING.md`, it shall say that `build_skills.py` also refreshes the installed engine in `.stip/`.

## How it is tested
- AC-1: A drifted engine fails the check
  1. A copy of the script in a throwaway tree with the sources it reads and a .stip/ folder; generate once.
  2. Append a line to .stip/stip.py, then to .stip/stip_tui.py.
  → --check exits 1 and names .stip/stip.py, then .stip/stip_tui.py.
- AC-2: Generating refreshes the installed engine
  1. The same tree with an old .stip/stip.py; run build_skills.py.
  → .stip/stip.py and .stip/stip_tui.py equal scripts/; --check exits 0.
- AC-3: No .stip/ folder, nothing installed
  1. The same tree without .stip/; generate, then --check.
  → No .stip/ folder is created and --check exits 0.
- AC-4: CONTRIBUTING says it
  → CONTRIBUTING.md mentions .stip/ next to build_skills.py.

## Builders' latitude
- Decide alone: where the mapping is added in `generated_files()`, the CONTRIBUTING wording.
- Park: changing what `check.sh` runs, generating anything else under `.stip/`.

## Risks and rollback
- The copies are rewritten by `build_skills.py`: an edit made directly in `.stip/stip.py` is lost, which is the point; the canonical source stays `scripts/`.
- Rollback: revert the merge; the copies go back to being synced by hand.
