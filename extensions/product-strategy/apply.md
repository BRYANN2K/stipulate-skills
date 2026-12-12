# product-strategy — apply

## Method

Order work by risk rather than screen map so the bet settles early:

1. **Start in the middle:** Build the novel core interaction (trigger → outcome) as walking skeleton before login, settings, or admin—value risk and rabbit holes hide here; reuse minimal known parts.
2. **Wire signal in slice one:** Ship outcome event/query with the first slice and record baseline (`analytics-experimentation` owns instrumentation; product owns which behaviour proves outcome).
3. **Walk one use case slowly:** Step first user through working slice; every fallback to old workaround is a gap to close or intentional cut.
4. **Hammer scope against baseline:** Cut anything unneeded to beat today's workaround, logging it as a next bet ("better than now" ships).
5. **Narrow exposure:** Internal users, friendly cohort, or feature flag with visible review date and stop criteria so the bet is cheap to settle/reverse.
6. **Record decisions in flight:** Log rejected options, cuts, assumption tests, results—later readers need the *why*.
7. **Close loop in production:** On review date, compare signal vs. baseline, read early support tickets, talk to first users, decide keep/iterate/roll back/remove (pre-PMF: retention flattening above zero and higher for best-fit users).

## Pitfalls

- **Requests over jobs:** Surface cheaper fixes with trade-offs (Shape Up: 6-week permissions ask solved by 1-day archive warning).
- **Extending appetite:** Overruns signal shaping issues; cut scope or return bet instead of chasing sunk cost.
- **Trusting compliments:** Run cheapest behavioural test first—time/money predicts use, stated interest doesn't.
- **Trust-burning fake doors:** Tell clickers it isn't ready, offer notification, remove once answered.
- **Pre-exposure polish:** Ship working slice to narrow cohort first—polish on losing bets is waste.
- **Stale flags:** Record removal criteria upfront so unused features don't rot.
- **Half-built whole apps:** For beginners, finish one job end to end for one user; park wish list as next bets.
