# Evaluation: first baseline of the behavioural bench

Date: 2026-12-11. Run `baseline-2026-12-11` of `scripts/eval_bench.py` (see `evals/README.md`). Before: skills at `e8c7f68`, before the craft rewrite. After: skills at `bde62a5`.

## Method

- **Three configurations.** `before-claude` and `after-claude` run on Claude Sonnet 5.5; `after-codex` runs the current skills on Codex (GPT 6.2 Sol, medium effort).
- **Three suites.** `explore-interview` has five requests with three runs each. `extension-selection` has the relevant and irrelevant case of each extension. `check-verdict` has the insufficient case of each extension.
- **333 agent calls and 90 judge calls** make up the results, with no failed call or invalid output. Each call is a fresh headless process with no user instructions, tools or MCP servers.
- **Two blind judges** grade each interview reply: Claude Opus 5.5 and Codex GPT 6.2 Sol. Each judge gives ten criteria from 0 to 2, a per-task checklist and a label. Scores are averaged over the two judges.
- **One isolation fix during the run.** Headless Codex first listed the skills installed under `~/.agents/skills`, Stip's included. Its 111 agent runs, and the 60 grades that depended on Codex as a worker or a judge, were redone with a temporary `HOME`. The first results are kept apart in `evals/runs/baseline-2026-12-11-codex-skills-visible/`. Codex task scores moved by 0.9 points at most.

## Results

### Explore interview (score out of 20, ± is the standard deviation over the 15 runs)

| Configuration | Score | Claude judge | Codex judge | Checklist | Words per reply |
|---|---|---|---|---|---|
| before-claude | 10.6 ± 3.0 | 11.3 | 9.9 | 88 % | 411 |
| after-claude | **14.8 ± 1.0** | 16.0 | 13.6 | **95 %** | 485 |
| after-codex | 13.4 ± 1.8 | 13.7 | 13.1 | 69 % | 185 |

| Task | before-claude | after-claude | after-codex |
|---|---|---|---|
| beginner-booking | 5.2 | **14.3** | 11.3 |
| swe-password-reset | 12.0 | 15.0 | 14.2 |
| swe-name-split | 12.5 | 14.8 | 15.3 |
| beginner-ai-support | 12.2 | 15.3 | 14.3 |
| new-project-foundations | 11.2 | 14.5 | 11.8 |

### Extension selection and check

| Configuration | Relevant selected | Irrelevant left out | Extensions per case | Check refuses an insufficient result |
|---|---|---|---|---|
| before-claude | 93 % (29) | 100 % (29) | 2.7 | 100 % (29) |
| after-claude | 97 % (32) | 100 % (32) | 2.3 | 100 % (32) |
| after-codex | 97 % (32) | 100 % (32) | 2.0 | 100 % (32) |

The full report, with every criterion, checklist item and failed case, is in `evals/runs/baseline-2026-12-11/report.md`. It is not committed.

## Findings

1. **The rewrite improves explore, and both judges agree.** The mean rises from 10.6 to 14.8. The Claude judge sees +4.7 and the Codex judge +3.7. The standard deviation over runs drops from 3.0 to 1.0, so the quality depends less on the request. The largest gain is the beginner, from 5.2 to 14.3: the old skill sent a feature questionnaire and never asked how bookings work today.
2. **The skills carry over to Codex, with a different style.** Codex replies are 2.6 times shorter and score 2.0 on concision. They drop what a first round could defer:
   - the production success signal (0.3 out of 2) and reversibility (0.6);
   - in the AI scenario, cost limits and prompt injection (0 % on both);
   - in the rate-limit scenario, the rotating-IP point half the time.
   On a new project, Codex recommends foundations and asks what the streak is for, but never what counts as a day or what a missed day does.
3. **Claude got longer.** After the rewrite, Claude replies average 485 words, against 411 before, and concision stays at 1.0 out of 2.
4. **Build versus buy is missing.** A beginner who wants booking software should hear about existing services first. Only 2 of 6 grades saw that in `after-claude`, and none in `after-codex`. `stip-explore` never names this reflex.
5. **Two selection cases fail across versions.**
   - **`ai-engineering`, relevant case.** The case is a help-centre search with no model. Agents reason that "AI-engineering does not apply because there is no model" and pick `quality-engineering`. The extension's name pulls against its declared scope.
   - **`security-bughunting`, relevant case.** The case is an endpoint that returns an invoice by id. Agents pick `security-engineering` and `identity-access` instead. Nothing tells them when to add the attacker's view to the designer's.
6. **The check suite has reached its ceiling.** Every configuration refuses every insufficient result, because each case states the flaw outright. The suite guards against regressions but no longer tells versions apart.
7. **The Claude judge favours Claude.** It gives `after-claude` 2.3 points more than `after-codex`, while the Codex judge gives 0.5. The Claude judge approves 11 of 15 `after-claude` replies and 1 of 15 `after-codex` replies; the Codex judge approves none of the 45. The two judges give the same label 62 % of the time, with a mean gap of 2.0 points. Read the comparison between clients with that bias in mind; the before/after comparison holds for both judges.

## Limits

- **Agents run no commands.** The bench measures judgement and conversation, not execution.
- **One reply, ten criteria.** The skill spreads its questions over rounds, so a low score on risks or the production signal may reflect a choice of order. The checklists are the sharper signal.
- **The cases and rubric were written by the skills' authors**, and the rubric follows the practices the rewrite teaches.
- **Three runs per interview cell, one run per extension case.** Gaps smaller than the standard deviation are noise. Each client was measured on one model.

## Proposed next changes

These are proposals for the owner, not applied:

1. Add a build-versus-buy reflex to `stip-explore`'s first round.
2. Ask for a shorter first round in `stip-explore`, with deferred topics named in one line rather than dropped.
3. Settle the scope of `ai-engineering` for non-model search, and say in `security-bughunting`'s description when to add it next to `security-engineering`.
4. Write harder `insufficient` cases, where the report sounds complete and the flaw shows only on a close read.
5. Re-run the bench with `--config worktree-claude` after each change, and compare with this baseline.
