# devops-delivery — sources

Practitioner sources behind this extension, consulted on 2026-12-06. The phase files adapt them as craft; they are not certifications by the cited organizations.

## Delivery practice

- [Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html), Martin Fowler (rev. 2024): CI practices, fix a broken build first, the ten-minute build.
- [Continuous delivery patterns](https://continuousdelivery.com/implementing/patterns/), Jez Humble: the deployment pipeline, build once, deploy the same way everywhere, smoke tests.
- [The Twelve-Factor App](https://12factor.net/), Adam Wiggins: build, release, run; configuration in the environment; dev/prod parity.
- [Release Engineering](https://sre.google/sre-book/release-engineering/), Google SRE book, ch. 8: hermetic builds, good practice from the start.
- [Parallel Change](https://martinfowler.com/bliki/ParallelChange.html), Danilo Sato (2014): expand, migrate, contract.

## Safe deployment

- [Automating safe, hands-off deployments](https://builder.aws.com/content/3ErTKQOTKc5NIw031UePBPxTQ6I/automating-safe-hands-off-deployments), Clare Liguori, AWS (2020): one-box, waves, bake time, alarm-triggered rollback, staffed windows.
- [Going faster with continuous delivery](https://builder.aws.com/content/3F08Mhh186qOa4VhG19egs06NJa/going-faster-with-continuous-delivery), Mark Mansour, AWS: the cost of manual waits, automatic rollback.
- [Friday deploy freezes](https://charity.wtf/2019/05/01/friday-deploy-freezes-are-exactly-like-murdering-puppies) (2019) and [On Friday deploys](https://charity.wtf/p/on-friday-deploys-sometimes-that) (2025), Charity Majors: small, watched deploys; when freezes make sense.
- [Order 34-70694, Knight Capital](https://www.sec.gov/litigation/admin/2013/34-70694.pdf), U.S. SEC (2013): a manual deploy that missed one server.

## Research on delivery performance

- [Software delivery performance metrics](https://dora.dev/guides/dora-metrics/), DORA (updated 2026-01-05): five measures, per-service use, pitfalls.
- [Working in small batches](https://dora.dev/capabilities/working-in-small-batches/), [Trunk-based development](https://dora.dev/capabilities/trunk-based-development/) and [Database change management](https://dora.dev/capabilities/database-change-management/), DORA capabilities.
- [Announcing the 2024 DORA report](https://cloud.google.com/blog/products/devops-sre/announcing-the-2024-dora-report) and [the 2025 report](https://cloud.google.com/blog/products/ai-machine-learning/announcing-the-2025-dora-report), Google Cloud: AI adoption and delivery stability.
- [Not all AI-assisted programming is vibe coding](https://simonwillison.net/2025/Mar/19/vibe-coding/), Simon Willison (2025): reviewed, tested code versus vibe coding.

## Pipeline security

- [Security hardening for GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions), GitHub Docs: SHA pinning, token scope, OIDC.
- [Supply chain compromise of a third-party GitHub Action (CVE-2025-30066)](https://www.cisa.gov/news-events/alerts/2025/03/18/supply-chain-compromise-third-party-github-action-cve-2025-30066), CISA (2025).
- [About dependency review](https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/about-dependency-review), GitHub Docs: blocking vulnerable dependencies and disallowed licences in pull requests.
- [Deployment environments](https://docs.github.com/en/actions/concepts/workflows-and-actions/deployment-environments), GitHub Docs: environment protection rules and secrets.
- [SLSA specification v1.2](https://slsa.dev/spec/v1.2/), SLSA: provenance levels, as depth shared with security-engineering.

## The trade's words

- **Deployment pipeline:** the automated, staged path that turns each commit into a release candidate.
- **Build once, promote:** one immutable artifact crosses environments; only configuration changes.
- **Hermetic build:** output depends only on declared, pinned inputs.
- **Smoke test:** a post-deploy check that the release serves and its dependencies are reachable.
- **Expand–contract (parallel change):** a breaking change shipped as backward-compatible steps.
- **Progressive delivery:** widening exposure in stages (one-box, canary, percentage, flag) while watching signals.
- **Bake time:** the wait at each stage for slow-burning signals before promoting.
- **Feature flag / kill switch:** code deployed dark, so exposure becomes a separate, reversible step; a kill switch is a flag kept to turn a feature off in production without a deploy.
