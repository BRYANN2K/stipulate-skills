# devops-delivery — check

## Review lens

Confirm first that what runs is what was tested: trace live artifacts to digest, CI run, and commit. Acceptable work has a green pipeline and finished deploy; good work proves a gate stopped a bad change, a live smoke test passed, and a rollback was executed.

## Observations that count as evidence

- Deployed digest equals CI-tested digest, both tracing to one commit.
- Deliberately failing test/scan blocks merge/promotion; logs confirm nothing published.
- Fresh clone builds/tests via documented single command with passing exit status.
- Active workflow config shows read-only default token and SHA-pinned actions.
- Live smoke test passes on deployed URL; every instance's version endpoint returns target commit.
- Non-prod rollback executed with command, restored version, elapsed time recorded.
- Prior app version runs cleanly against migrated schema during rollout.

Not evidence: unrun pipeline file, green badge, deploy exit code alone, unexecuted rollback doc, inconsistent DORA definitions.

## Failure path to exercise

Exercise the tested-vs-running gap (promotion rebuilds, stale instances, rollback-blocking migrations, pruned artifacts): push a failing test confirming promotion stops, deploy to staging and roll back confirming old version serves, and run prior app version against migrated schema.

## Candidate criteria

- Deployed artifact in <environment> matches CI-tested digest for <commit>.
- Failing test, vulnerability above <project threshold>, or disallowed licence blocks promotion with nothing published.
- Post-deploy smoke test of <critical journey> passes on <environment>; every instance reports <version>.
- Rolling back <version> to prior release in <environment> restores service within <owner duration>.
- Default pipeline token is read-only; cloud access uses short-lived credentials.
- Migration remains compatible with previous app version.

## Limits

Live production traffic, bake-time signals, and multi-week delivery metrics need real deploys and time; report `unverified` with reason and hand to ship to collect.
