# product-strategy — apply

## Method

The product engineer builds to settle the bet as early as possible, so the order follows the risk rather than the screen map.

1. **Start in the middle.** Make the novel core interaction, the part that does the job, the walking skeleton: one thin path from the user's trigger to the outcome, end to end, before login, settings or admin screens. This is where the value risk lives and where rabbit holes surface. Well-known pieces can use the simplest existing version until the core earns its keep.
2. **Wire the success signal into the same slice.** The event or query that reads the outcome ships with the first slice, with the baseline recorded beside it. `analytics-experimentation` owns the instrumentation craft; the product question is which behaviour the event proves.
3. **Walk one use case slowly.** Take the first target user through the working slice step by step. Each point where they would fall back to the old workaround is either a gap to close or a cut to make on purpose.
4. **Hammer scope against the baseline.** For each remaining item, ask whether the first user can complete the job better than today without it. If they can, list it as a next bet and leave it out. "Better than now" ships; the ideal keeps moving.
5. **Prepare the exposure.** A narrow first audience (internal users, a friendly cohort, a flag) makes the bet cheap to settle and cheap to reverse. Put the review date and stop criteria where the team will see them.
6. **Record decisions as they happen.** Options rejected, items cut, assumptions tested and their results. A later reader needs the why more than the what.

## Pitfalls, stated as practice

- **When the build reveals a cheaper fix for the same problem**, bring it to the owner with the trade-off, because the requested feature was one option and the job is what matters. In Shape Up, a request for six weeks of permissions work turned out to need a one-day warning on the archive action.
- **When the work overruns the appetite**, cut scope or bring the bet back to the owner rather than extending quietly, because an overrun signals a shaping problem, and sunk cost is a poor reason to keep going.
- **When the only evidence is stated interest**, build the cheapest behavioural test first, because commitments of time or money predict use and compliments do not.
- **When you use a fake door**, tell the person who clicks that the feature is not ready, offer to notify them, and remove the door once the question is answered, because the test spends user trust.
- **When the first slice works**, release it to the narrow audience before polishing, because real use settles the bet, and polish on a losing bet is waste.
- **When a feature ships behind a flag**, write down the result that would remove it, because unused features become permanent complexity and stale flags rot.
- **When a beginner asks for a whole app**, build the one job end to end for one kind of user first and keep the wish list as named next bets, because a complete small loop teaches more than many half-built screens.

## Into production

"Deployed" is not "done"; the review decision is. On the review date, read the signal against the baseline, read the first support tickets, talk to first users when the owner can, and decide: keep, iterate, roll back or remove. For a product still searching for fit, the practitioner's test is retention that flattens above zero and is higher among the best-fit users than among the rest.
