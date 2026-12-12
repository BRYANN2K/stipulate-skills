# release-management — check

## Review lens

Read the release as a consumer: does version match the observable public-API diff, are breaking changes and migrations clear within a minute, does the artifact install/run on claimed platforms, and are bundled licences accurate and compliant? Good work justifies the bump via API diff, verifies notes against diff, confirms clean installs by digest, and bundles a complete licence inventory.

## Observations that count as evidence

- Compatibility test or API-diff output aligning changed public symbols with version bump.
- Changelog checked against diff with migrations for every breaking change and deprecation.
- Clean install per supported platform with smoke output and artifact digest.
- Build-generated SBOM, licence list, archive listing confirming bundled notices, copyleft review.
- Test proving deprecated call succeeds and warns.
- Configured pre-release tag or phased-release channel when staged rollout applies.
- **Does NOT count:** Git tags/release pages alone, memory-written notes, stale-commit SBOMs, repo `LICENSE` missing from package.

## Failure path to exercise

Run prior-release usage examples or a consumer suite against the new artifact to catch silent breaks in minor bumps. Clean-install on the least common supported platform and unpack the artifact to verify notices and SBOM.

## Candidate criteria

- Version `<old>` → `<new>` matches public-API diff; breaking changes only in major versions.
- Changelog lists every breaking change and deprecation with migrations.
- `<new>` installs and runs `<smoke usage>` on `<supported platforms>` with matching tested-build digest.
- Artifact bundles SBOM and required notices with no licence conflicting with `<distribution model>`.
- Deprecated `<feature>` works and warns until `<version/date>`.
- Bad releases are deprecated/yanked with a fixed version published.

## Limits

Consumer reactions, adoption speed, and legal licence validity cannot be verified by an agent—legal licence calls stay `unverified` with reason until owner/counsel decides. Store review and phased-release progress occur post-publish under ship observations.
