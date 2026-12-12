# cloud-engineering — apply

## Method

1. **Inventory first:** accounts, regions, resources, IaC state, identities, stores/backups, DNS, certs, budgets; diff live state vs. code to expose drift.
2. **Classify data:** rank stores by criticality, agree RTO/RPO with owner, pick recovery tier.
3. **Identities:** SSO + MFA for humans, roles for workloads, OIDC for CI, non-prod creds for agents/dev tools; start narrowest, widen only for concrete denials.
4. **Walking skeleton in IaC:** smallest end-to-end env (compute, DB, secrets, DNS, TLS), remote locked state, plan review per apply; grow in same modules.
5. **Match environments:** identical modules varying sizes/variables; document remaining differences.
6. **Protect state:** deletion protection, PITR, multi-zone prod data, separate-account backups where warranted.
7. **Guard cost:** owner-reaching budget alerts, max instances, quotas, provider spend caps.
8. **Rehearse recovery:** destroy/rebuild non-prod from code, confirm second apply is a no-op, restore backup (`database-engineering` drill for DBs).
9. **Teardown:** tag owner + purpose, remove via code, retire identities and DNS records.

*Test-first & tailoring:* Write restore, denied-access, and no-op plan checks first (see each fail). Guide beginners on git-deployed managed hosting, platform secrets (rotated on leak), DNS/auto-HTTPS + SPF/DKIM/DMARC before email, dev/prod split, spend caps, restore drills, one-way doors (hosting/data location); for experienced engineers, match IaC/modules/naming, show plan diffs, flag drift/risky defaults.

## Pitfalls

- Size backup retention past silent-corruption detection time.
- Keep PITR alongside replication: replication copies bad deletes everywhere.
- Isolate agent/dev data and credentials from prod.
- Roles/federation over stored keys: leaked keys are harvested in minutes.
- Scope CI OIDC trust to repo + branch/env in `sub` (never issuer/audience alone).
- Reconcile manual drift via refresh-only plan before applying.
- Pair budget alerts with hard caps: a $7 budget missed a ~$72k overnight autoscaling/crawl bill.
- Lower DNS TTLs pre-migration and record old name servers.
- Automate TLS renewal and monitor expiry (Let's Encrypt hits 45 days in 2028).
- Prefer managed, well-known services unless specifically required.
- Tag every resource with an owner or delete it.
