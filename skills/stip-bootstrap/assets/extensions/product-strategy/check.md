# product-strategy — check

## Review lens

First confirm an outsider can restate the problem, target user, and today's workaround in two sentences without naming the solution—then verify the first target user completes the job end to end in the running build. Good work leaves the bet testable: outcome instrumented, baseline recorded (or dated capture plan), review date and stop criteria written, scope inside appetite with cuts listed.

## Observations that count as evidence

- Running-build walkthrough as first target user (trigger → outcome), recording every step with zero fallback to the old workaround.
- Outcome event observed firing with expected properties in dev + query returning dated baseline.
- Proposal/decision record listing compared options, riskiest assumption, test method, result.
- Delivered scope vs. appetite with cut items listed.
- **Does NOT count:** Roadmaps, value-proposition canvases, personas, stated intent, confident narratives, or code presence alone (output, not outcome).

## Failure path to exercise

Walk the job end to end in the running build and flag every step where the user leaves the product (spreadsheet, support ping, colleague). Run the signal query—empty output or missing baseline means the bet cannot be judged yet.

## Candidate criteria

- First target user completes `<job>` from `<trigger>` to `<outcome>` in running build without current workaround.
- Success signal `<behaviour>` is instrumented with dated baseline (or dated pre-exposure capture plan).
- Riskiest assumption named with test and result (or untested with reason).
- Compared options and choice rationale recorded.
- Delivered scope fits declared appetite; cut items listed.
- Review date, stop criteria, and exposure plan (audience, flag) recorded.

## Limits

Bet payoff requires real users over the review window, keeping outcome criteria `unverified` at check time until it closes. Stand-in demand tests and agent value judgments stay hypotheses; the owner makes the keep/remove call.
