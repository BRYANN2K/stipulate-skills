# cloud-engineering — sources

Practitioner sources behind this extension, consulted on 2026-12-06. Provider pages describe their own platforms; the phase files adapt them as general craft, not as Well-Architected certification. Two incident sources are secondary, as marked.

## Resilience and recovery

- [Shared Responsibility Model for Resiliency](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/shared-responsibility-model-for-resiliency.html), AWS: resilience of versus in the cloud.
- [Reliability design principles](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel-design-principles.html), AWS Well-Architected Framework: test recovery, automate change.
- [Perform periodic recovery of the data](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/rel_backing_up_data_periodic_recovery_testing_data.html), AWS: restore tests.
- [Disaster recovery options in the cloud](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html), AWS: the recovery ladder, replication limits, quotas.
- [Data Integrity](https://sre.google/sre-book/data-integrity/), Google SRE book, ch. 26: restores matter more than backups.

## Identity and change

- [Security best practices in IAM](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html), AWS: temporary credentials, least privilege, removing unused access.
- [EleKtra-Leak](https://unit42.paloaltonetworks.com/malicious-operations-of-exposed-iam-keys-cryptojacking/), Unit 42 (2023): exposed keys used within minutes.
- [Replit's response to the SaaStr incident](https://www.theregister.com/2025/07/22/replit_saastr_response/), The Register (2025, secondary): an agent deleted a production database; development and production separated afterwards.
- [Configuring OpenID Connect in Amazon Web Services](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws), GitHub Docs: scoping the role's trust to the subject claim.
- [Manage resource drift](https://developer.hashicorp.com/terraform/tutorials/state/resource-drift), HashiCorp: refresh-only plans and reconciliation.
- [SnowflakeServer](https://martinfowler.com/bliki/SnowflakeServer.html), Martin Fowler (2012).

## Cost

- [Create, edit, or delete budgets and budget alerts](https://docs.cloud.google.com/billing/docs/how-to/budgets), Google Cloud: alerts do not cap spend.
- [Managing your costs with AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html), AWS: refresh and notification delays.
- [Google Cloud (over)Run](https://www.theregister.com/2020/12/10/google_cloud_over_run/), The Register (2020, secondary): a $72,000 overnight bill despite a $7 budget.

## Choosing and running services

- [Choose Boring Technology](https://mcfunley.com/choose-boring-technology), Dan McKinley (2015).
- [Operational Excellence design principles](https://docs.aws.amazon.com/wellarchitected/latest/operational-excellence-pillar/operational-excellence.html), AWS: use managed services.
- [Decreasing Certificate Lifetimes to 45 Days](https://letsencrypt.org/2025/12/02/from-90-to-45.html), Let's Encrypt (2025).
- [Making Route 53 the DNS service for a domain that's in use](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/migrate-dns-domain-in-use.html), AWS: lowering TTLs, the way back.
- [Email sender guidelines](https://support.google.com/a/answer/81126), Google Workspace: SPF, DKIM, DMARC.
- [The Twelve-Factor App](https://12factor.net/), Adam Wiggins: dev/prod parity, configuration in the environment.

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
