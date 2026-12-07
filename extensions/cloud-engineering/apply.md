# cloud-engineering — apply

## Method

1. **Inventory first.** List accounts, regions, resources, IaC state, identities, data stores and their backups, DNS, certificates and budgets. Compare the live inventory with the code and note drift before changing anything.
2. **Classify the data.** Rank stores by criticality, agree RTO and RPO with the owner, and choose the recovery strategy.
3. **Set identities.** People through SSO with MFA, workloads through roles, CI through OIDC, agents and development tools through non-production credentials. Grant the narrowest policy that works and widen it only for a concrete denied action.
4. **Codify a walking skeleton.** Build the smallest environment that hosts the app end to end from code: compute, database, secrets, DNS, TLS. Each later slice adds its resources to the same modules. Keep state remote and locked, and review the plan before each apply.
5. **Make environments match.** Use the same modules with different sizes and variables, and list any remaining difference explicitly.
6. **Protect state.** Turn on deletion protection and point-in-time recovery, run production data across zones, and keep backups in a separate account or project where the risk warrants it.
7. **Guard cost.** Set budget alerts that reach the owner, maximum instance counts, quotas, and provider spend caps where offered.
8. **Rehearse recovery.** Destroy and rebuild a non-production environment from code, confirm that a second apply changes nothing, and restore a backup into it, following `database-engineering`'s drill for databases.
9. **Plan teardown.** Tag owner and purpose, remove resources through code, and retire their identities and DNS records with them.

Test-first works here too. Write the restore check, the denied-access test and the "plan shows no changes" check before relying on the infrastructure they protect, and see each one fail first.

## Pitfalls, stated as practice

- When choosing backup retention, cover the time a silent corruption could go unnoticed and price the storage, because a bad write found after the oldest backup expired cannot be undone.
- When a database is replicated, keep point-in-time backups as well, because replication copies a bad delete everywhere at once.
- When an agent or development tool needs data, give it its own copy and credentials, so a mistake cannot reach production.
- When a workload needs cloud access, use a role or federation, because a leaked key is harvested within minutes.
- When trusting CI through OIDC, restrict the role's trust policy to the repository and to the branch or environment in the token's subject claim, because a condition on the issuer or audience alone lets other repositories assume the role.
- When someone changed infrastructure by hand, reconcile the drift with a refresh-only plan before applying, because mismatched state can make the tool destroy or recreate resources.
- When setting a budget, add a hard limit beside it, because a $7 budget did not stop a roughly $72,000 overnight bill driven by default autoscaling and a recursive crawl.
- When moving DNS, lower the TTLs ahead of time and note the old name servers, so you can switch back.
- When certificates are involved, automate renewal and monitor expiry, because lifetimes keep shrinking (Let's Encrypt reaches 45 days in 2028) and manual renewal fails on someone's holiday.
- When choosing a component, prefer the managed, well-known option unless the need is specific, because each new technology adds monitoring, testing and operating work.
- When a resource has no owner, find one or remove it, because orphans keep costing money and keep their access.
