# release-management — apply

## Method

1. **Classify release:** What changes for whom (API, behaviour, format, CLI output, config) and via which channel (registry, store, download, image).
2. **Version from public API:** Derive bump from consumer-observable change, not diff size; write a compatibility test (prior release usage or API diff) first and watch it fail on breaks.
3. **Plan deprecations:** Point-of-use runtime warnings, replacement docs, removal version/date, old path working through window.
4. **Licence picture:** Generate SBOM from lockfile/build, list licences, bundle notices (LICENSE, NOTICE, third-party attributions), check copyleft vs. distribution, escalate unclear/conflicting licences to owner (legal decision).
5. **Curated notes:** Move `Unreleased` under version, breaking changes and deprecations first with tested migration steps and run examples, plus known issues and bug-reporting path.
6. **Verify artifact:** Clean-install on every supported platform, run smoke usage, match digest to tested CI build, inspect archive for notices and SBOM.
7. **Publish & roll-forward:** Publish command, channel staging (pre-release tag, beta, phased release), roll-forward plan (fix owner, deprecate/yank command, consumer notice).
8. **Close out:** Update supported versions, mark deprecated/yanked releases, schedule announced removal.

## Pitfalls

- **Mutating/reusing versions:** Ship a fixed version and deprecate/yank the bad one—lockfiles/mirrors assume immutability (npm never reuses versions).
- **Undocumented observables:** Output format, ordering, error messages, defaults break consumers too.
- **Raw commit dumps:** Curate changelogs so breaking changes aren't buried.
- **Unchecked dependency/AI licences:** Audit new/changed dependency licences pre-release and check provenance of large pasted AI blocks.
- **Writers before readers:** Ship readers first on format changes so older consumers parse new payloads.
- **Vague `0.y.z` stability:** State stability expectations below `1.0.0`.
- **Client before server:** Deploy backward-compatible server changes first because installed clients upgrade slowly.
