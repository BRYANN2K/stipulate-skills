# Behavioural bench

The validators and unit tests check that the skills are well formed and that the engine behaves. They cannot tell whether a skill makes an agent work better. This bench measures that: it runs scenarios through real agent CLIs, grades the replies, and compares versions of the skills.

It is development tooling for this repository. Nothing here is packaged in the skills, and users need none of it.

The format borrows two ideas from Warp's [Open Factory Spec](https://github.com/warpdotdev/open-factory-spec): **scorers**, rubrics with labelled outcomes and a passing score, and **benchmarks**, replayable tasks compared across configurations. Files are JSON so the script needs only the Python standard library.

## Layout

```text
evals/
  configurations.json          # runners (agent CLIs), configurations (skills version x runner), judges
  prompts/                     # worker and judge prompt templates, filled with {{placeholders}}
  scorers/<slug>/              # scorer.json (criteria, labels, passing score) and rubric.md
  suites/<suite>/suite.json    # what to run, which configurations, how many trials
  suites/<suite>/tasks/*.json  # hand-written scenarios, for interview suites
  runs/<run-id>/               # results, not committed: manifest, one folder per cell, report.md
```

## The suites

| Suite | What it measures | How it is graded |
|---|---|---|
| `explore-interview` | The first reply of `stip-explore` on five requests, from a beginner's idea to a one-way-door migration. | Two judges from different model families grade each reply blind: ten criteria from 0 to 2, a per-task checklist, and a label. |
| `extension-selection` | Whether explore selects an extension when it should and leaves it out when it should not. | Exact: the `relevant` and `irrelevant` cases of every extension's `evaluation.json`. |
| `check-verdict` | Whether check refuses insufficient evidence and accepts sufficient evidence. | Exact: `insufficient` cases pass on `failed`/`unverified`; `sufficient` cases pass on `passed`. |
| `validate-contract` | Whether validate produces observable `AC-n` criteria, rollback paths, and no vague boilerplate. | Exact regex + structural checks on generated contracts. |

Executable end-to-end A/B suites also live in `scripts/eval_e2e.py` (isolated Git repos with hidden tests, `bare` vs `stip`) and `scripts/eval_full_pipeline.py` (live multi-turn `devin acp` across beginner and 6-year SWE personas with blind A/B review).

The extension cases are always read from the current files on disk, so every skills version is measured on the same test set. A case whose extension did not exist in an older version is marked not applicable for it.

## Running it

```sh
python3 scripts/eval_bench.py validate                     # check the bench definition
python3 scripts/eval_bench.py plan                         # count the calls a run would make
python3 scripts/eval_bench.py run --run-id my-run --jobs 6 # run, judge and write evals/runs/my-run/report.md
python3 scripts/eval_bench.py report --run-id my-run       # rewrite the report from stored results
```

- **Narrow a run** with `--suite`, `--config`, `--trials` and `--limit N` (first N tasks per suite). A one-task smoke run costs a few calls.
- **Measure uncommitted skill edits** with `--config worktree-claude`, then compare with `after-claude`.
- **Runs resume.** Running the same `--run-id` again skips finished cells and retries failed calls and invalid judgments. The manifest pins each configuration's commit, so a later commit does not change a run in progress.
- **It costs real calls** on your Claude and Codex accounts, and on Devin for the second judge. The full baseline makes 333 agent calls and 90 judge calls.

## Isolation

Each call is a fresh process started from an empty temporary directory, so no project instructions are read.

- **Claude** runs with `--setting-sources ""`, which keeps user and project `CLAUDE.md` files and settings out, plus no tools and no MCP servers.
- **Codex** runs with a temporary `CODEX_HOME` that holds only a link to your login, which keeps your global `AGENTS.md` and config out, and with a temporary `HOME`, which keeps the skills you installed under `~/.agents/skills` out of its skill list. If Codex refreshes the login during a run, the script copies the new login back, so your next session still works.
- **Devin** (the second judge, SWE-2.1 medium) runs with a temporary `HOME`, which keeps out `~/.claude/CLAUDE.md`, which Devin reads as a rule, along with your skills, MCP servers and the hooks in its config. A runner's `home_links` list links only the files it names from your real home, here the Devin login. A rotated login is copied back, as for Codex. It runs with `--respect-workspace-trust false`, since its temporary directory is never trusted.

## Reading the results, and the limits

- **Agents cannot run commands.** They write `[would run/read: ...]` and reply as if they had not seen a result. The bench measures judgement and conversation, not execution.
- **The interview rubric grades one reply on ten criteria**, while the skill spreads its questions over several rounds. A low score on risks or the production signal in the first reply may be a choice of order, not a gap. The per-task checklist is the sharper signal.
- **Judges are models.** Two judges from different families reduce self-preference; the report shows how often they agree. The first baseline used Codex as its second judge; runs from 2026-12-11 on use Devin SWE-2.1, so compare scores only between runs graded by the same judges.
- **The cases were written by the authors of the skills.** The `insufficient` cases often state the flaw outright, so a high score there is a floor, not a proof.
- **Few trials.** Three runs per interview cell show a trend and its spread. Treat a gap smaller than the spread as noise.

## Adding to it

- **A scenario:** add `suites/explore-interview/tasks/<slug>.json` (title, project, extensions, user_message, success_criteria, checklist) and list it in `suite.json`.
- **A configuration:** add it to `configurations.json` with a Git ref or `WORKTREE`, and list it in the suites that should run it.
- **A scorer:** add `scorers/<slug>/scorer.json` and `rubric.md`. Validation requires at least two labels, one at or above the passing score and one below.

Run `python3 scripts/eval_bench.py validate` and `python3 -m unittest tests.test_eval_bench` after any change.
