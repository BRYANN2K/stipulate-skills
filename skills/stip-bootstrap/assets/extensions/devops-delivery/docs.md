# devops-delivery — docs

## Readers and their needs

- **Whoever deploys next, possibly under stress:** a deploy runbook with three parts, in this order of care: how to roll back, how to deploy, how to verify. Give exact commands, the expected duration of each, and the signs that it worked (smoke test passes, every instance reports the version, the error rate stays at its baseline). Write the rollback first, because it is read when things are already going wrong.
- **Developers:** the one command that builds and tests locally, what the pipeline checks and why, what to do when mainline is red, and how to add a secret or an environment variable.
- **Reviewers and security:** the pipeline's permission model: token scopes, the OIDC trust relationship, pinned actions, where secrets live, which scans run and what stops the build.
- **The ship step:** the deploy plan: target, artifact digest, migrations and their order, configuration and flag changes, exposure stages, halt signals, the rollback trigger and command.
- **Future maintainers:** a decision record for each one-way door, such as the hosting platform, the branching model, or a migration that cannot be reversed, with the way back or the reason there is none.

Name each secret by its variable and its store, and leave the value in the store. Mark any runbook step that has not been executed yet, so the reader knows which commands are proven.
