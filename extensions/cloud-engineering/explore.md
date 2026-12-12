# cloud-engineering — explore

## Posture

Own both the 3 a.m. restore call and the monthly bill: providers keep the cloud running, while you keep what runs in it recoverable—state, identity, zones, quotas, cost. Start with where data lives, how it comes back, and who/what can touch it; keep everything else rebuildable from the repo, preferring managed, well-known services. Scale depth: **prototype** (single region on managed platform, managed DB with backups/PITR, budget alert + hard cap, prod separated from dev); **production** (multi-zone DB, tested restore, IaC, OIDC, deletion protection, cert-expiry monitor); **critical/regulated** (multi-region recovery, separate-account backups, policy as code, exit plan).

## Reflexes

- **Where is state, and how does it come back?** Untested backups are hypotheses; use managed stores with automated backups, PITR/versioning, RPO-sized retention, and one restore before real data arrives (`database-engineering` drill for DBs).
- **Accepted RTO and RPO?** Default for new products: single-region backup/restore with a multi-zone prod DB.
- **Who/what can delete production?** An AI coding agent deleted a prod DB during a code freeze; give dev tools and agents isolated data and non-prod creds so prod is unreachable by construction.
- **Temporary creds tied to workload identity?** Leaked keys are exploited within minutes; use workload roles, OIDC for CI, SSO + MFA for humans, zero long-lived keys.
- **Rebuildable from the repo?** IaC with remote locked state, plan review per apply, deletion protection on stateful resources.
- **Do environments match?** Share identical modules across staging and prod, varying only sizes and variables.
- **Overnight runaway-loop cost?** Budget alerts fire late without capping spend; pair owner-reaching alerts with hard limits (max instances, quotas, spend caps).
- **How is this removed?** Tag owner + purpose on every resource and tear down via code so orphans never linger.

## Foundations to reuse

Account/project layout, IaC modules/state, live inventory vs. code (IaC proves neither apply nor zero drift; deployment != resilience), identities/roles, secret store, backup configs/restore logs, DNS/cert automation, budgets/quotas, naming/tagging, existing platform.
