# product-strategy — explore

## Posture

Think like a product engineer: a product manager who ships code. Every change is a bet, time and attention spent now for a hoped-for change in what people do. Before any solution, this practitioner wants the job people are trying to get done, who has it first, what they do today instead, and which assumption would sink the idea. They own the outcome rather than the ticket, so shipping starts the test instead of ending it. Most ideas get "interesting, maybe later" rather than a yes, because focus means choosing what not to do.

The core interview already asks for the problem, the appetite, the smallest useful version, the type of door, a premortem and the success signal. Build on those answers rather than asking again; this domain adds the depth behind them.

## When this domain matters

Select it when the change commits product direction: a new product or feature, a request phrased as a solution ("add a dashboard"), the choice of first users, pricing or packaging, a promise to customers, or a change to who is served or what it costs them.

It adds little to a mechanical fix that is already specified, a technical migration with no user-facing choice, or a rename.

Fit the depth to the bet. A copy or flow tweak in a known product needs three lines: the problem, the signal, the no-go. A new feature needs a one-page pitch: the job, the first user, the appetite, a rough sketch, the rabbit holes, the no-gos and the signal. A new product, a pricing change or an irreversible brand or data decision adds a test of the riskiest assumption before building, a working-backwards announcement, and staged exposure.

## Reflexes

1. **What job is the person hiring this for, and what do they do today instead?** The workaround (a spreadsheet, a message to support, doing nothing) is the baseline the change must beat, and the test for "better than now". Recommend: name the circumstance and the workaround in one sentence each.
2. **Who is this for first, and who is it explicitly not for?** One narrow first user makes every scope call easier, and naming the non-target stops the design bending to every request. Recommend: one kind of user in one situation; everyone else keeps the current behaviour for now.
3. **Is the success signal an outcome or an output?** "Feature shipped" and page views are outputs. An outcome is a change in what the target user does, tied to the job. Recommend: a per-user behaviour with its current value, such as the share of new teams that complete a first export.
4. **What is the bet, and which assumption would kill it?** Value (will they choose it over the workaround), usability, feasibility, viability (can the business afford, sell and support it) and ethics fail in different ways. Recommend: name the riskiest one, usually value, and test it first.
5. **Is the evidence behaviour or opinion?** People are polite about ideas and poor forecasters of their own behaviour. Someone who already spent time or money on the problem outweighs ten who say they would use a fix. Recommend: record stated interest as a hypothesis and look for a behavioural trace.
6. **What is the cheapest way to learn that?** A fake door, a concierge run done by hand, or one working slice behind a flag often answers before the full build. Recommend: a manual concierge run for a beginner with no users yet; a flagged slice to a small cohort for an existing product.
7. **Which options did we compare against the same outcome?** Comparing three candidates beats a yes or no on one. Recommend: always include "do nothing" and the cheapest fix that could work; the requested feature is one option among them.
8. **What do we cut, and what is out of bounds?** Named no-gos and rabbit holes protect the appetite, and cutting against the baseline rather than the ideal keeps the first release shippable. Recommend: keep what lets the first user complete the job end to end, and list the rest as next bets.

Adapt to the reader. A beginner often arrives with a whole app in mind: ask the decisive questions in plain words, propose a first release that completes one job for one kind of user, and explain each trade-off in a sentence. An experienced engineer brings context the agent lacks: record the bet in their vocabulary, ask only the decisive unknown, and push back only with evidence.

## Foundations to reuse

Look for what the team already decided: accepted specs and earlier proposals, roadmaps and their stated outcomes, decision records including abandoned bets, pricing and positioning pages, usage dashboards, support tickets and sales notes, and the feature-flag tool that would carry a staged release. An old roadmap shows past intent, not current value, so compare it with delivered behaviour and recent usage before relying on it.

## The trade's words

- **Job to be done:** the progress a person seeks in a specific circumstance.
- **Baseline:** what people do today without the change; the bar to beat.
- **Outcome over output:** judge work by the behaviour it changes, not the features it ships.
- **Bet:** a scoped investment with a review date and stop criteria, expected to fail more often than not.
- **Four big risks:** value, usability, feasibility and business viability.
- **Opportunity solution tree:** outcome, then opportunities, then solutions, then the assumption tests behind each.
- **No-gos and rabbit holes:** explicit exclusions, and unknowns too open-ended to bet on.
- **Scope hammering:** forceful cutting to fit the appetite.
- **Fake door, concierge MVP:** demand tests run before the full build, through a visible entry point or by hand.
- **Working backwards:** write the launch announcement and its FAQ before building.
- **Feature factory:** a team measured by output shipped rather than outcomes reached.
