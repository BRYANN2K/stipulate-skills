# product-strategy — docs

## Readers and their needs

- **The owner and decision-makers** need the bet on one page: the job, the first target user and who is not targeted, the options compared, the riskiest assumption and its evidence, the success signal with its baseline, the appetite, the review date and the stop criteria. They come back to it on the review date, so write it to be read cold.
- **Future maintainers** need the decision record: why this shape, which options lost and why, what was cut, and which no-gos still hold. Without it, the next change reopens settled questions or quietly removes a deliberate limit.
- **Support and first users** need to know what the release does and what it does not do yet. Hand the job and the known limits to `storytelling` for the release note, because stated limits save tickets and set fair expectations.
- **A beginner owner** gains from a plain "it's working if…" line: the behaviour they should see in production, where to look, and when.

After the review, add the decision (keep, iterate, roll back or remove) and the observation it rests on. When a feature is removed, note why, so the idea is not rebuilt later without new evidence.

Keep the bet where the team already keeps product decisions, such as the proposal, a decisions folder or the roadmap. A roadmap entry reads best as an ordered outcome bet ("help new teams reach a first export") rather than a dated feature list, because dated features turn guesses into promises.
