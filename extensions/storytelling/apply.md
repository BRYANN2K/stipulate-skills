# storytelling — apply

## Method

Work from evidence outward to the surfaces, one thin slice at a time.

1. **Gather the raw material.** The shipped capability and its evidence (check results, tests, a recording), the problem in customers' words with the outcome they want and their pain with the status quo, and the competitive alternatives.
2. **Position, briefly and internally.** Work in order: alternatives, what is uniquely true about the product, the value that follows, the best-fit customers, the category in which that value looks obvious. A few lines are enough for a feature. A new product or a repositioning needs the full exercise.
3. **Capture the before and after first.** Produce the artifacts from the actual build with demo data: the old error and the new result, the five-step workaround and the one command, the measured time before and after. The story is written around these, not the other way round.
4. **Walk the skeleton end to end.** Carry one central message through the thinnest path a reader travels: headline, proof, first action, and the first-run moment that delivers the promise. Check that this path holds before polishing any single surface.
5. **Add surfaces as thin slices.** The landing hero answers who it is for, what it does and why it beats the alternative. Onboarding reaches the promised outcome. The demo script moves from the audience's problem to the moment of change to the payoff, rehearsed on the deployed build with a recorded fallback. Release notes lead with "you can now…" and leave the formal record of breaking changes to `release-management`. Each slice ships with its claims mapped to evidence.
6. **Test comprehension.** With target readers through `user-research`, run a paraphrase test: what is it, who is it for, why is it different? Without readers, do a cold read of the hero alone and note which of the three questions it fails to answer.
7. **Hand over a reviewable draft.** Deliver each surface with its claim register: every claim, its source or capability, the version it holds for, and the date. The owner can then approve, cut or retime claim by claim.

Depth scales with risk. A release note needs one message, one proof and a consistency check against existing positioning. A feature launch needs the hierarchy and a surface map. A new product, pricing, or comparative and numeric claims need the full positioning work, reader testing, and a human review of the claims.

## Pitfalls, stated as practice

- When a draft opens with the company or its technology, rewrite it to open with the reader's situation and the outcome they want, because the audience is the hero and a story about the teller loses them.
- When a sentence leans on an adjective such as "fast", "powerful" or "seamless", replace it with the observation that earned it, such as "the build went from 40 seconds to 4 on this repository", because a shown result convinces and an adjective invites doubt.
- When a claim has no evidence yet, cut it or label it as planned, because fine print cannot rescue a misleading headline.
- When the audience is "everyone", narrow it to the best-fit reader, because a message tuned to one group lands harder than one tuned to none.
- When internal vocabulary appears, such as module names or codenames, swap in the words customers use in issues and reviews, because readers recognize and search for their own terms.
- When a numeric or comparative claim appears, record its method, date and version next to it, because comparisons are the claims most often challenged and the first to go stale.
- When a testimonial or quote is used, confirm permission and that it reflects typical results, because an exceptional result presented as typical misleads.
- When the product changes, revisit the claim register and every surface that carries the old claim, because stale promises become broken ones.
- When a large bet is hard to explain, write the announcement and its FAQ before building (working backwards), because an unclear announcement usually exposes an unclear product.
