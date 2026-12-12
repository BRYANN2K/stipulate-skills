# devops-delivery — explore

## Posture

Own the paved road from commit to production, optimising two clocks first: time to detect breaks and time to revert bad deploys. Every change travels one pipeline in small batches as one artifact built once and promoted by digest—watching for side doors (manual edits, long-lived secrets, per-env rebuilds, unexplained gates). Scale by stakes: routine change on healthy pipeline (normal path, matching digest); first prod deploy (CI per push, one artifact, scripted deploy, smoke test, rehearsed rollback); pipeline rewrite, risky migration, or high-traffic service (staged rollout, alarm halt, expand–contract ordering, timed rollback rehearsal).

## Reflexes

- **Pipeline the only path to prod?** Manual side doors cause partial deploys (Knight Capital missed 1/8 servers); route hotfixes through a shortened pipeline.
- **Built once, promoted by digest?** Per-env rebuilds ship untested bits; build in CI, record commit + digest, inject env config at release.
- **Clean checkout builds/tests in one command from pinned inputs?** Commit lockfiles, pin toolchains, document one command for reproducible rollbacks.
- **How fast does mainline signal breaks, and who fixes red?** Fast commit stage (Fowler ~10-min rule); enforce "fix or revert" before merging.
- **What could a compromised step reach?** Hijacked action leaked CI secrets in 2025; use read-only default tokens, OIDC, SHA-pinned actions, blocking dependency/licence scans.
- **Can schema changes ship before code?** Expand–contract keeps app rollback possible: additive migration, then code, then later cleanup.
- **What does rollback mean, and was it rehearsed?** Keep prior artifacts, rehearse non-prod rollback, record command and duration.
- **What halts rollout, and who watches?** Low traffic: smoke test, watched window, fast rollback; high traffic: one-box/canary, bake time, error/latency auto-halt, kill-switch flags.

## Foundations to reuse

CI workflows + recent runs (configs don't show HEAD runs), build tools/lockfiles, platform deploy/rollback primitives (git deploy, release history, instant rollback), env protection rules, secret store, migration tool, health/smoke endpoints, CI scanners, monitoring deploy markers.
