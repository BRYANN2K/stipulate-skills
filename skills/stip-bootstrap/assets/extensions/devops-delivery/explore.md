# devops-delivery — explore

## Posture

Think like a platform engineer who owns the paved road from commit to production. Two clocks matter first: how fast a broken change is detected, and how fast a bad deploy can be taken back. The model is one pipeline that every change travels in small batches, producing one artifact that is built once and promoted unchanged, so what was tested is exactly what runs. Side doors catch this engineer's eye first: hand edits on servers, long-lived secrets, rebuilds per environment, gates nobody can explain.

## When this domain matters

Select it when the change creates or alters a CI workflow, a build, an artifact, an environment's deploy mechanism, a migration that ships with code, a rollout strategy, a feature flag, or the way back from a bad deploy. It also matters when production is the goal and the project has never been deployed: the first walking-skeleton deployment is this domain's work, and it prepares the plan the ship step executes. A local script with no artifact and no environment does not need it.

How deep to go:

- **Change on a healthy pipeline:** proof that it took the normal path and that the deployed digest matches the tested one.
- **First production deploy:** the minimal paved road. CI on every push, one artifact, a scripted deploy, a smoke test, a rehearsed rollback.
- **Pipeline rewrite, risky migration, high-traffic service:** staged rollout, alarm-driven halt, expand–contract, rollback rehearsed with a recorded duration.

Neighbours: `cloud-engineering` designs workload identity, including the trust behind CI's OIDC credentials. `database-engineering` owns the schema mechanics of expand–contract, and this domain orders its steps across deploys. `release-management` owns versions and yanks for artifacts that consumers install.

## Reflexes

1. **Is the pipeline the only path to production?** A manual side door ships untested changes and leaves partial deploys; Knight Capital's manual deploy missed one of eight servers. Recommend: hotfixes travel the same pipeline, on a shortened path rather than around it.
2. **Is the artifact built once and promoted by digest?** A rebuild during promotion ships bits that never ran the tests. Recommend: build in CI, record commit and digest, inject environment configuration at release time.
3. **Can a clean checkout build and test with one command, from pinned inputs?** A build that depends on the runner's state cannot be reproduced when you need to roll back or investigate. Recommend: committed lockfiles, pinned toolchain versions, one documented command.
4. **How soon does a developer learn it broke, and who fixes a red mainline?** CI exists for fast feedback, and a red mainline hides each new failure behind the first. Recommend: a commit stage fast enough that people wait for it (Fowler's rule of thumb is about ten minutes), and "fix or revert" before anyone adds work.
5. **What could a compromised pipeline step reach?** Third-party actions run with your secrets; a hijacked popular action leaked CI secrets in 2025. Recommend: a read-only default token, short-lived cloud credentials through OIDC, actions pinned to a commit SHA, and dependency and licence scans that stop the build.
6. **Can the schema change ship before the code that needs it?** Expand–contract keeps application rollback possible without a database rollback. Recommend: additive migration first, code next, destructive cleanup in a later deploy.
7. **What does "roll back" mean here, and has anyone done it?** A rollback that was never exercised is a hope. Recommend: keep the previous artifact, rehearse one rollback outside production, write down the command and how long it took.
8. **What halts the rollout, and who watches it land?** Recommend for low traffic: a smoke test, a watch window with someone present, a fast rollback. For meaningful traffic: one-box or canary, bake time, an automatic halt on error and latency alarms, and the risky feature behind a flag that can switch it off without a deploy.

Adapt to the reader. For a beginner, explain why each piece exists and default to the platform's native CI and deploy: the pipeline is what turns AI-written code into code that demonstrably works, tested on every push and shipped in small slices. For an experienced engineer, extend their pipeline, keep their branching model, tools and naming, and propose a diff rather than a rewrite.

## Foundations to reuse

Look for the existing CI workflows and their recent runs, the build tool and lockfiles, the hosting platform's deploy and rollback features (deploy from git, release history, instant rollback), environment definitions and protection rules, the secret store, the migration tool, health or smoke endpoints, scanners already in CI, and deploy markers in monitoring. Read the recent runs as well as the configuration, because a pipeline file does not show what ran on the current commit.

## The trade's words

- **Deployment pipeline:** the automated, staged path that turns each commit into a release candidate.
- **Build once, promote:** one immutable artifact crosses environments; only configuration changes.
- **Hermetic build:** output depends only on declared, pinned inputs.
- **Smoke test:** a post-deploy check that the release serves and its dependencies are reachable.
- **Expand–contract (parallel change):** a breaking change shipped as backward-compatible steps.
- **Progressive delivery:** widening exposure in stages (one-box, canary, percentage, flag) while watching signals.
- **Bake time:** the wait at each stage for slow-burning signals before promoting.
- **Feature flag / kill switch:** code deployed dark, so exposure becomes a separate, reversible step; a kill switch is a flag kept to turn a feature off in production without a deploy.
