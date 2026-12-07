# devops-delivery — apply

## Method

1. **Map the real path.** Read pipeline files, recent runs, deploy scripts and the manual steps people describe. Separate what ran on the current commit from what is only declared.
2. **Make mainline trustworthy.** One command builds and tests a clean checkout, and the commit stage stays fast. A flaky test gets an owner and a fix date rather than an automatic retry, because retries teach everyone to ignore red.
3. **Produce one identified artifact.** Record commit, lockfile and digest. Inject environment configuration at release time, so the same artifact serves every environment.
4. **Harden the pipeline.** Scope the token per job, use OIDC for cloud access, pin actions to a SHA, mask secrets, and keep untrusted pull requests out of privileged triggers. Run dependency and licence scans here, so a known vulnerability or a disallowed licence stops the build before an artifact exists. The project's policy, or release-management for distributed artifacts, says which licences are acceptable.
5. **Deploy a walking skeleton first.** When the project has never been deployed, ship the smallest end-to-end version: the artifact reaches the target, a health endpoint answers, a smoke test passes, and the previous release can be restored. Each later vertical slice travels the same road.
6. **Deploy identically everywhere.** Staging and production run the same steps, and each deploy ends with a smoke test against the deployed instance and a version check on every instance.
7. **Make the way back real.** Keep previous artifacts. Rehearse one rollback outside production and record how long it took. Split schema changes into expand, migrate and contract across separate deploys.
8. **Add progressive gates by risk.** Flags default off and double as kill switches, one-box or canary, bake time, alarm-triggered halt and rollback, deploys while responders are present.
9. **Write the deploy plan the ship step will use.** Target, artifact digest, migrations and their order, configuration and flag changes, exposure stages, the signals that halt the rollout, the rollback trigger and its command. Make it concrete enough to run without improvising.

Test-first fits this domain well. Write the smoke test and the gate before the pipeline that should satisfy them, then break the build on purpose once and watch the gate stop promotion.

## Pitfalls, stated as practice

- When a hotfix is urgent, send it through the pipeline on a shortened path, because manual steps create partial deploys and drift that the next deploy inherits.
- When a promotion step rebuilds for production, replace it with promotion by digest, because a rebuild silently ships untested bits.
- When adding a third-party action, treat it as code that runs with your secrets: pin it to a SHA and scope the token, because a moved tag changes what you run without a diff.
- When a migration drops or renames something, ship it as expand, migrate, contract over separate deploys, because a destructive migration in the same deploy removes the way back.
- When mainline is red, fix or revert before anyone merges, because each new failure hides behind the first.
- When the deploy job finishes, check that the release serves: a smoke test against the deployed instance and the reported version on every instance, because "the job succeeded" and "the new version serves traffic" are different facts.
- When an AI-generated change is large, split it into small batches, because DORA's research ties AI adoption to lower delivery stability and names small batches as the counterweight.
- When configuration differs by environment, keep it out of the artifact and in the environment's store, because baking it in forces a rebuild per environment.
- When the team debates Friday deploys, aim for the shared ground: deploy when someone can watch the change bake, and freeze merges rather than deploys when nobody can.
