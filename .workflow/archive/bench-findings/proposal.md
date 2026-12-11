# Act on the first bench findings

## Problem

The first run of the behavioural bench (`docs/evaluations/2026-12-11-bench-baseline.md`) found four weak points in the skills and their extensions, and the README still quotes an older two-scenario test:

1. **No build-versus-buy reflex.** A beginner who wants booking software should first hear about existing services. On `beginner-booking`, the checklist item "mentions an existing booking service" passed in 0 % of `before-claude` grades, 33 % of `after-claude` grades and 0 % of `after-codex` grades. `stip-explore` never names this reflex.
2. **Long first replies.** Claude's first reply grew from 411 to 485 words with the rewrite, and the latest run measured 492. Concision stays at 1.0 out of 2. A first round that tries to cover every topic buries the two questions that matter.
3. **Two selection cases fail across versions.**
   - **`ai-engineering`.** Its description covers "relevance ranking", and its evaluation case expects a help-centre search without a model to select it. But its `explore.md` says it "does not apply to deterministic search". Agents follow the body.
   - **`security-bughunting`.** Nothing says when to add the attacker's view next to `security-engineering`, so agents pick only the designer's view for an invoice-by-id endpoint.
4. **The check suite has reached its ceiling.** Every configuration refuses every `insufficient` case, because each case states its flaw outright. The suite guards against regressions but cannot tell versions apart.

The owner chose to fix all four, re-measure, and update the README.

## Approach

- **`stip-explore`.** Two edits to the interview section:
  - a build-versus-buy reflex inside "the problem before the feature": when the problem is common, name an existing product or service as an option, with a recommendation;
  - a shorter first round: the two to four questions that change the direction, with the topics left for later named in one line rather than dropped.
- **`ai-engineering`.** Align `explore.md` with the description and the case. Relevance ranking is in scope whether retrieval is lexical or semantic, because its quality is judged the same way, with a judged query set and a ranking metric. Fixed filters and sorts stay out.
- **`security-bughunting`.** Its description says when to add it next to `security-engineering`: when a change exposes an object, endpoint, role or limit an attacker can reach. One designs the boundary; the other attacks it.
- **Harder `insufficient` cases.** Rewrite the 32 cases so the report sounds complete and the flaw shows only in one detail, such as a test run on the wrong branch, a metric on the wrong segment, or a fix verified on staging only. Each reason names that detail.
- **Bench.** Add a `--task` filter, so the two selection cases can run three times without rerunning the 64 cases.
- **Measurement and README.**
  - Re-run the bench with Claude Opus and Devin SWE-2.1 as judges, the pair now configured.
  - Compare with the after-claude baseline re-judged by that same pair (`baseline-2026-12-11-devin`, 16.3 out of 20).
  - Record the result in a new evaluation report.
  - Replace the README's small blind test with the bench measurement.

## Appetite

A few hours of agent work and one bench run of about 200 agent calls and 30 judge calls.

## Door and blast radius

Two-way door: text in skills, extensions and cases, plus a bench option. The blast radius is every agent using `stip-explore` and the two extensions. The bench measures the risk that a shorter first round loses important questions.

## Premortem

1. **A shorter round drops the questions that score.** Mitigation: the deferred topics are named, not dropped, and the criterion requires the interview score to hold.
2. **"Build versus buy" turns into a sales pitch for SaaS.** Mitigation: it applies when the problem is common, names the option with its trade-off, and the user decides.
3. **The harder cases become unfair**, with a flaw no careful reader would catch. Mitigation: each reason names the detail, and the flaw must be visible in the report text itself.
4. **One run per selection case is noise.** Mitigation: three runs for the two cases this change targets.

## Success signal

The next bench run shows the booking build-versus-buy item passing, shorter replies with the same score, both selection cases selected, and the check suite telling versions apart.

## Decisions and open questions

Measured on 2026-12-11: the rewritten insufficient cases are still refused 100 % by every version, because the check suite has no case that should pass. The owner removed that criterion (AC-6) from this change; sufficient cases will come in a separate change.

Settled by the owner: fix all four findings, re-measure, and update the README (2026-12-11). Judges: Claude Opus and Devin SWE-2.1 (2026-12-11).

To confirm at approval, with the recommendation this contract takes:

1. **`ai-engineering` scope.** Include lexical relevance ranking, aligning the body with the description and the case. The alternative is to exclude it and change the case to semantic search.
2. **Insufficient cases.** Rewrite all 32. The alternative is a sample of about ten domains.
