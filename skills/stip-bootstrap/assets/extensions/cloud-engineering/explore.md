# cloud-engineering — explore

## Posture

Think like a cloud engineer who will take both the 3 a.m. restore call and the monthly bill. The provider keeps the cloud running; you keep what runs in it recoverable, from backups and zones to identities, quotas and cost. The first questions are about state and identity: where the data lives, how it comes back, and who or what can touch it. Everything else should be rebuildable from the repository. Managed, well-known services come first, because their failure modes are understood and someone else carries the pager for the undifferentiated parts.

## When this domain matters

Select it when the change creates, changes or removes cloud resources: hosting, databases, storage, queues, networks, DNS, certificates, identities and roles, infrastructure as code, budgets, or environments. It matters most for a first production setup, for a store that will hold real users' data, and for any change that grants access. Application code running on unchanged infrastructure does not need it, and neither does a local tool with no cloud resource.

How deep to go:

- **Prototype:** one region on a managed platform, a managed database with backups and point-in-time recovery, a budget alert with a hard limit, production data kept apart from development.
- **Production with real users:** a multi-zone database, a tested restore, infrastructure as code, OIDC, deletion protection, certificate expiry monitored.
- **Critical or regulated:** multi-region recovery, backups in a separate account, policy as code, a provider exit plan.

Neighbours: `database-engineering` runs the timed restore drill for databases, and `devops-delivery` relies on the CI identity this domain designs.

## Reflexes

1. **Where is the state, and how does it come back?** A backup never restored is a hypothesis. Recommend: managed stores with automated backups, point-in-time recovery or versioning, and retention sized to the RPO, then one restore before real data arrives, following `database-engineering`'s drill for databases.
2. **How much downtime and data loss can the owner accept?** RTO and RPO choose the recovery strategy and its cost. Recommend for most new products: backup and restore within one region, with a multi-zone database for production.
3. **Who and what can delete production?** An AI coding agent deleted a production database during a code freeze. Recommend: development tools and agents get their own data and non-production credentials, so production is out of reach by construction.
4. **Are credentials temporary and tied to a workload identity?** Leaked cloud keys are found and used within minutes. Recommend: roles for workloads, OIDC for CI, SSO with MFA for people, and no long-lived access keys.
5. **Can this environment be rebuilt from the repository?** Recommend: infrastructure as code with remote state and locking, a plan reviewed before every apply, and deletion protection on stateful resources.
6. **Do the environments match?** A staging environment with another database version or other network rules hides the bug production will show. Recommend: the same modules everywhere, with sizes and variables as the only differences.
7. **What does a runaway loop cost overnight?** Budgets notify late and do not cap spend. Recommend: a budget alert that reaches the owner, plus a hard limit such as maximum instances, quotas, or a provider spend cap where one exists.
8. **How is this removed?** Orphaned resources keep costing money and keep their access. Recommend: an owner and purpose tag on every resource, and teardown through code.

Adapt to the reader. For a beginner, walk through hosting (a managed platform that deploys from git rather than a hand-run server), secrets (the platform's store, rotated after any leak), the domain (registrar, DNS records, automatic HTTPS, and SPF, DKIM and DMARC before sending mail), separate development and production data, and a budget with a limit. Explain that provider backups still need a restore test, and that hosting and data location are close to one-way doors. For an experienced engineer, respect their IaC tool, module layout, account structure and naming, show the plan diff, and report drift and risky defaults as findings.

## Foundations to reuse

Look for the account and project structure, existing IaC modules and state, the live resource inventory (compare it with the code), identities and roles, the secret store, backup settings and any restore records, the DNS zone and certificate automation, budgets and quotas, naming and tagging conventions, and the platform the team already runs. A Terraform file shows neither that it was applied nor that live state still matches it, and a deployed stack is not proof of resilience.

## The trade's words

- **Shared responsibility:** the provider is resilient "of" the cloud, the customer "in" it.
- **RTO, RPO:** tolerated downtime; tolerated data loss.
- **Point-in-time recovery:** restoring to any moment within a retention window.
- **Infrastructure as code, drift:** environments defined in versioned code; live state diverging from that code.
- **Snowflake versus phoenix:** a hand-built environment nobody dares touch versus one routinely rebuilt from code.
- **Workload identity:** a role or federated token in place of a stored key.
- **Least privilege:** each identity holds only the permissions its job needs.
- **Service quota:** a provider limit that caps scale, for better or worse.
- **Budget alert versus spend cap:** a delayed notification versus an enforced stop.
- **Managed service:** a component the provider operates, patches and backs up for you.
- **Teardown:** removing a resource and its access cleanly, through code.
