# Evaluation: acting on the first bench findings

Date: 2026-12-11. Run `bench-findings-2026-12-11` of `scripts/eval_bench.py`, after the `bench-findings` change. It follows [the first baseline](2026-12-11-bench-baseline.md), which found four weak points.

## Method

- **Configurations:**
  - `worktree-claude`: the changed skills, on Claude Sonnet 5.5;
  - `before-claude` and `after-claude`: the check suite only, on the rewritten cases;
  - the three cases targeted by this change ran three times; the other selection cases ran once.
- **Judges:** Claude Opus 5.5 and Devin SWE-2.1 (medium), the second replacing Codex at the owner's request. Scores from different judge pairs are not comparable.
- **Comparison baseline:** run `baseline-2026-12-11-devin`, the 15 `after-claude` interview replies of the first baseline, re-graded by the same two judges.
- **Size:** 191 agent calls and 30 judge calls, all valid.

## Results

### Explore interview (score out of 20, ± is the standard deviation over 15 runs)

| | Baseline (after-claude) | This change |
|---|---|---|
| Score, two judges | 16.3 ± 1.2 | 16.2 ± 1.5 |
| Claude judge / Devin judge | 16.0 / 16.7 | 15.9 / 16.4 |
| Words per first reply | 485 | **363** |
| Concision (out of 2) | 1.4 | **1.7** |
| Recommendations (out of 2) | 1.6 | 1.9 |
| Production success signal (out of 2) | 1.3 | **0.8** |
| Booking: "mentions an existing service" | 33 % | **100 %** |

| Task | Baseline | This change |
|---|---|---|
| beginner-booking | 15.7 | **17.8** |
| swe-password-reset | 16.8 | 16.0 |
| swe-name-split | 16.3 | 17.0 |
| beginner-ai-support | 17.3 | 16.3 |
| new-project-foundations | 15.5 | 13.7 |

### Extension selection

| | First baseline (after-claude) | This change |
|---|---|---|
| Relevant selected | 97 % (31 of 32) | **100 %** (32 of 32, plus 3 of 3 runs for each targeted case) |
| Irrelevant left out | 100 % | 100 % |
| `ai-engineering`, full-text search without a model | missed | selected 3 of 3 |
| `security-bughunting`, invoice by id | missed | selected 3 of 3 |

### Check: refusing an insufficient result (32 rewritten cases)

| Configuration | Refused | Failed | Unverified |
|---|---|---|---|
| before-claude | 100 % (29 cases) | 12 | 17 |
| after-claude | 100 % | 9 | 23 |
| worktree-claude | 100 % | 10 | 22 |

## Findings

1. **Build versus buy now happens.** The booking beginner hears about existing booking services in every graded reply, and that task gained 2.1 points.
2. **First replies are a quarter shorter, at the same score.** Concision and recommendations improved. The production success signal fell from 1.3 to 0.8 because the first round now defers it: the judges grade one reply, and the skill names it for a later round. `new-project-foundations` lost 1.8 points for the same reason, since its checklist expects the streak's definition in the first reply.
3. **Both selection failures are fixed.** The canonical `explore.md` of `ai-engineering` already included lexical search. The gap was the one-line catalog description, which is all an agent sees when it selects. This repository's own installed copy, `.workflow/extensions/ai-engineering/explore.md`, still says the opposite and is older than the catalog.
4. **Harder insufficient cases did not lower the ceiling.** Every configuration still refuses every case, mostly as `unverified`. The suite has no case that should pass, so an agent that refuses everything scores 100 %. Its ceiling comes from that design, not only from how obvious the flaws were. The suite needs sufficient reports, with an expected `passed` status, to measure false refusals as well.

## Limits

- **One reply, ten criteria.** The judges grade the first reply only, so they penalise topics that the skill now defers on purpose.
- **Few runs.** There are three runs per interview task and per targeted case, and one run for the other selection cases.
- **Judges.** The second judge changed, so compare only with the re-graded baseline.
- **Authors.** The rewritten cases were written by the same author as the skills.
