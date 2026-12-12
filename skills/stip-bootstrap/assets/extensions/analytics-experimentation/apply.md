# analytics-experimentation — apply

## Method

Measurement ships with the feature, never after.

1. **Hypothesis & ship rule:** "Changing X moves Y for Z because…"; ship only if primary wins, guardrails hold within margin, and SRM/quality checks pass; date pre-exposure.
2. **Define metrics:** numerator, denominator, unit, window, filters, owner; exclude internal/test accounts.
3. **Update tracking plan first:** static lowercase object-action names (`export_completed`), variation in properties not names; log trigger, properties, owner, question answered.
4. **Ship test-first at the seam:** one typed module, unit-test name/properties against faked vendor, confirm arrival in dev then small prod ramp.
5. **Design warranted experiments:** match randomisation and analysis units, apply triggering, compute baseline MDE/power, set whole-week duration + ramp, run A/A test on new pipelines.
6. **Run safely:** monitor guardrails and SRM; stop early for harm only, never for a lucky peek unless sequential testing was declared.
7. **Analyse in order:** SRM first, primary metric + interval, guardrails, pre-declared segments; replicate surprises before trusting.
8. **Log decision:** effect, interval, decision, lesson, follow-up in a searchable log.

*Low traffic & prod:* On low traffic, skip A/B tests (or test large effects only)—use `user-research` task tests, disclosed fake doors, observational rollouts, or cohort trends. In prod, ramp in stages, alert on volume drops, version metric definitions, grade launch before removing flags.
*Tailoring:* Guide beginners to minimal activation/retention events and qualitative checks; give experienced engineers their platform/naming, power math, SRM checks, reproducible analysis.

## Pitfalls

- Fix metric, sample size, and ship rule pre-exposure: peeking produces noise.
- Check SRM first: missing users are non-random (MSN reversed after fixing a bot filter).
- Suspect bugs on surprising wins until replicated.
- Pair every success metric with guardrails.
- Report effect sizes with intervals, not p-values alone.
- Version changed events (`checkout_completed_v2` or version property), never rename.
- Label before/after observational: seasonality and concurrent releases mimic effects.
- Drop personal identifiers from properties (keep ID, plan type, count) to match purpose and consent.
