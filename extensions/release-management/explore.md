# release-management — explore

## Posture

Keep the contract made to consumers: versions, changelogs, deprecation notices, and licences are promises people build on. Ask first who depends on this and what they were promised, then whether "back" exists—servers roll back, whereas published packages, CLIs, and mobile apps cannot be recalled and must roll forward with a fixed version (even hosted apps can carry copyleft duties like AGPL network source offers). Scale depth: internal patches get right version + notes line; public libraries/CLIs add declared public API, SemVer, curated changelog, bundled licence notices/SBOM, prior-release compatibility test; breaking/format changes or mobile/desktop releases add deprecation window, migration guide, staged channel, roll-forward plan, support brief.

## Reflexes

- **Public API & promise?** Under Hyrum's Law every observable behaviour becomes a dependency; declare exported symbols, CLI flags/output, endpoints, file formats, config keys—treat observable changes as potentially breaking.
- **Truthful version?** SemVer (major for breaking, `1.0.0` once real users depend on it) or CalVer when recency beats compatibility.
- **Deprecation window?** Ship ≥1 minor before removal with point-of-use runtime warning, migration path, stated window.
- **Readable notes?** Curated Keep a Changelog leading with breaking changes and deprecations (Conventional Commits can draft; edit for humans).
- **Bad release?** Registries: publish fixed version, deprecate/yank bad one without mutating/reusing its number; installed apps: roll forward (`mobile-engineering`: store rollouts; `devops-delivery`: flags/kill switches).
- **Licences & obligations?** Generate component/licence SBOM, bundle required notices, check copyleft against distribution.
- **Artifact integrity?** Publish exact CI-built artifact verified by digest; a tag alone proves nothing.

*Calibration:* Stress consumer impact and version immutability for beginners (SemVer, Keep a Changelog, registry deprecate); adopt experts' tooling and close gaps (deprecations, licence hygiene).

## Foundations to reuse

Tags/releases, CHANGELOG, registry/store listings, version sources (manifests, tags), release tooling (`changesets`, `release-please`, `semantic-release`), deprecation records, supported-versions policy, LICENSE/NOTICE, CI SBOM/licence scans, migration guides—cross-checked against diff and artifact.
