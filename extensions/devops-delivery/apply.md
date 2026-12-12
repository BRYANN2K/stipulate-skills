# devops-delivery — apply

## Method

Write smoke tests and gates first, then break the build once on purpose to prove promotion halts:

1. **Map real path:** workflows, recent runs, deploy scripts, manual steps; separate HEAD runs from declarations.
2. **Trustworthy mainline:** one command builds/tests clean checkouts fast; assign flaky tests owner + fix date rather than auto-retries (retries normalise red).
3. **One identified artifact:** record commit, lockfile, digest; inject env config at release so one artifact serves all environments.
4. **Harden pipeline:** job-scoped tokens, OIDC cloud access, SHA-pinned actions, masked secrets, untrusted PRs off privileged triggers, blocking dependency/licence scans (per policy or `release-management`).
5. **Walking skeleton deploy:** ship thinnest end-to-end artifact (health answers, smoke passes, prior release restores); send slices down the same road.
6. **Deploy identically:** same staging/prod steps ending with live smoke test and per-instance version check.
7. **Real rollback:** retain prior artifacts, rehearse non-prod rollback recording duration, split breaking DB changes into expand/migrate/contract deploys.
8. **Risk-scaled gates:** default-off kill-switch flags, one-box/canary, bake time, alarm halt/rollback, staffed windows.
9. **Ship deploy plan:** target, digest, migrations/order, config/flag changes, exposure stages, halt signals, rollback trigger/command.

Beginners: explain each piece, default to platform-native CI/deploy proving AI-assisted code in small slices; experienced engineers: extend existing pipeline, branching model, tools, naming via minimal diffs.

## Pitfalls

- Don't bypass CI for hotfixes; use a shortened pipeline against partial deploys and drift.
- Don't rebuild on promotion; promote by immutable digest.
- Don't pin third-party actions by tag; pin commit SHAs with scoped tokens.
- Don't ship destructive drops/renames with code; use multi-deploy expand–contract.
- Don't merge onto red mainline; fix or revert first.
- Don't equate green deploy jobs with live health; verify smoke tests and every instance's version.
- Don't ship giant AI batches; use small batches (DORA links AI adoption to lower stability unless countered).
- Don't bake env config into artifacts; inject from environment store.
- Don't treat Friday freezes as dogma; deploy when watched to bake, freeze merges when unstaffed.
