# devops-delivery — check

## Review lens

The first question is whether what runs is what was tested. Trace the running artifact back to its digest, its CI run and its commit. Acceptable work has a green pipeline and a deploy job that finished. Good work also shows a gate stopping a bad change, a smoke test passing against the deployed instance, and a rollback that someone has actually performed.

## Observations that count as evidence

- The digest of the deployed artifact equals the digest that passed tests, and both trace to one commit.
- A deliberately failing test or scan blocks merge or promotion, and the run log shows that nothing was published after it.
- A fresh clone builds and tests with the documented command, with its exit status.
- The default token permissions and the pinned action SHAs, read from the active workflow configuration.
- A smoke test run against the deployed URL, and each instance's version endpoint returning the intended commit.
- A rollback performed in a non-production environment: the command, the restored version, the elapsed time.
- During a rollout with a migration, the previous application version running against the new schema.

What does not count: a pipeline file with no run on this commit, a green badge, a deploy job's exit status on its own, a rollback section that nobody has executed, or DORA figures whose definitions differ between services.

## The failure path to exercise

Delivery usually breaks in the gap between "tested" and "running": a rebuild during promotion, one instance left on the old version, a migration that blocks rollback, or a rollback that fails because the previous artifact was pruned. Exercise that gap. Push a commit with a failing test and watch promotion stop. Deploy to staging, roll back, and confirm the old version serves. Run the previous application version against the migrated schema.

## Candidate criteria

Shapes the contract can adopt as `AC-n`:

- The artifact deployed to <environment> has the digest of the artifact that passed CI for <commit>.
- A failing test, a known vulnerability above <project threshold>, or a disallowed licence stops promotion, and no artifact is published.
- After deploy, a smoke test of <critical journey> passes against <environment>, and every instance reports <version>.
- Rolling back from <version> to the previous one in <environment> restores service within <duration the owner states>.
- The pipeline's default token is read-only, and cloud access uses short-lived credentials.
- The migration in this change works with the previous application version.

## Limits

An agent can rehearse a rollback in staging and prove the gates locally. Production behaviour under real traffic, bake-time signals, and delivery metrics over weeks need the real deploy and time. Report them as `unverified` with that reason, and hand them to the ship step as the observations it must collect.
