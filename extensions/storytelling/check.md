# storytelling — check

## Review lens

Look first at truth: does every claim match the product people can use today? Then look at the reader: is the story about their situation and outcome, and does the evidence show rather than tell? Acceptable work is accurate and consistent across surfaces. Good work lets a target reader say what it is, who it is for and why it differs after a few seconds, and the first session keeps the headline promise.

## Observations that count as evidence

- A claim register that traces each claim on the affected surfaces to a shipped capability, a test or check result, or a dated source.
- Before-and-after artifacts captured from the deployed or release build, labelled with version and date.
- A recorded walkthrough as a new user, from the headline to the promised outcome.
- A paraphrase or five-second test with target readers, with their own words noted.
- A side-by-side read of every touched surface (landing page, onboarding, docs introduction, release notes) showing the same central message and pillars.

These do not count: a draft that exists, the team liking it, the agent's own paraphrase standing in for a reader's, a screenshot from a branch or a mockup, or a claim verified with a flag that is still off in production.

## The failure path to exercise

This domain usually breaks through the say–do gap: a polished, coherent story that promises something the delivered product does not do, or does not do on this plan, platform or version. Exercise it by taking each claim on the hero and onboarding and walking it in the deployed product as a new user. Then look for stale claims: search older surfaces for numbers and features that this change altered.

## Candidate criteria

- A new user who follows the headline reaches the promised outcome during the first session on the deployed build, shown by a recorded walkthrough.
- Every factual, numeric or comparative claim on the affected surfaces maps to a shipped capability or a dated source in the claim register; unsupported claims are removed or labelled as planned.
- The central message and its pillars read the same on every affected surface, shown by a side-by-side review.
- The launch draft or release note leads with what the reader can now do and includes at least one before-and-after artifact from the actual build.
- Testimonials and quotes on the affected surfaces have recorded permission.
- Target readers paraphrase what the product is, who it is for and why it differs after a short exposure.

## Limits

An agent alone cannot observe real readers' comprehension or reactions. A paraphrase test without target readers stays `unverified`, with that reason; the agent's cold read is a useful check, not reader evidence. Signups, conversion and launch reception need real traffic over an observation period, through `analytics-experimentation`. Whether a comparative claim is legally adequate in a given market needs a human reviewer.
