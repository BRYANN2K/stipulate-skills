# analytics-experimentation — explore

## Posture

Every metric can lie and no result is trustworthy until plumbing is verified. Ask what decision a number drives (up, down, flat) before measuring, pre-commit hypothesis, primary metric, guardrails, and ship rule before exposure, suspect bugs first on surprising wins (most ideas fail and true wins are small), and claim "caused" only for randomised comparisons. Scale depth: **one event** (tracking plan + verified arrival); **usage decision** (defined metrics + raw-count reconciliation); **revenue/pricing/safety/large/irreversible experiment** (power analysis, A/A test, ramp, stricter thresholds, ethics check).

## Reflexes

- **What decision will this change?** Totals grow with traffic and guide nothing; pick one per-user or cohort rate tied to the success signal with actions for up, down, or flat.
- **What must not get worse?** Pair with risk-tied guardrails (error rate, latency, cancellations, support contacts, revenue/user) and agreed margins.
- **Enough users for a worthwhile effect?** Low traffic yields noise, and skewed metrics (revenue) need far more traffic than conversion rates; run power from real baseline + MDE, using low-traffic alternatives in [apply.md](apply.md) if duration runs into months.
- **Fires once, right properties, right identity?** Emit critical events (purchase, signup) server-side, interaction events client-side, and link anonymous to signed-in identity at login.
- **What personal data enters, and is it needed?** Describe actions, not people—use pseudonymous IDs, drop names/emails/free text, follow project consent (`privacy-engineering` if absent).
- **Stopping point fixed upfront?** Peeking inflates false positives (5% nominal -> ~26% in Evan Miller's simulation); declare whole-week duration or a sequential method upfront.
- **Could something else explain it?** Novelty, seasonality, concurrent releases, or bot-filter shifts mimic effects; run whole weeks, check sample ratio mismatch (SRM) first, label before/after observational.

## Foundations to reuse

Installed analytics SDK/platform, tracking plan and naming conventions, feature-flag/experiment tool, metric definitions/dashboards, consent manager, warehouse/event tables, internal-user exclusion list, and experiment log—never create a second definition of "active user".
