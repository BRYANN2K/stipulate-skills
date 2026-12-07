# product-strategy — check

## Review lens

The product engineer first asks whether an outsider could restate the problem, who has it and what they do today, in two sentences, without naming the solution. Then: can the first target user complete the job end to end in what was built?

Acceptable work matches the contract. Good work leaves the bet testable: the signal is instrumented, its baseline is recorded or has a dated plan to capture it, the review date and stop criteria are written down, and the delivered scope fits the appetite with the cuts named.

## Observations that count as evidence

- A walkthrough of the running build as the first target user, from trigger to outcome, with each step recorded and no fallback to the old workaround.
- The success event observed arriving with its expected properties in a development environment, and a query that returns the baseline with its date.
- The proposal or decision record listing the options compared, the riskiest assumption, the test used and its result.
- The delivered scope set against the appetite, with the list of items cut.

A roadmap, a value proposition canvas, a persona, a stated intention or a confident narrative frames the bet; it does not settle it. A feature present in the code proves the output, not the outcome.

## The failure path to exercise

Product work usually fails quietly. The feature ships, but the first user still needs the old workaround for one step, or nobody can read the signal because no baseline exists. Walk the job from its trigger to its outcome in the running build and note every step where the user would leave the product: export to a spreadsheet, message support, ask a colleague. Then run the signal query. An empty result or a missing baseline means the bet cannot be judged yet.

## Candidate criteria

Shapes the contract can adopt as `AC-n`:

- The first target user can complete <job> in the running build, from <trigger> to <outcome>, without the current workaround.
- The success signal <behaviour> is instrumented, and its baseline is recorded with a date, or the proposal holds a dated plan to capture it before exposure.
- The riskiest assumption is named with its test and result, or marked untested with the reason.
- The options compared and the reason for the choice are recorded.
- The delivered scope fits the declared appetite, and the items cut are listed.
- A review date, stop criteria and the exposure plan (audience, flag) are recorded.

## Limits

Whether the bet paid off needs real users over the review window. An outcome criterion therefore stays `unverified` at check, with that reason, until the window closes. A demand test run with stand-ins, or the agent's own judgment of value, is a hypothesis. The keep-or-remove decision belongs to the owner.
