# release-management — check

## Review lens

Read the release as a consumer would. Does the version match the change? Can I find the breaking change and its migration in the notes within a minute? Does the artifact install and run on the platforms claimed? Do I know which licences I am receiving, and can I comply with them? Acceptable work has a version and notes. Good work has a version justified by the public-API diff, notes checked against the diff, an artifact verified by a clean install, and a licence inventory that ships inside it.

## Observations that count as evidence

- A compatibility test, or the output of an API diff tool, showing which public symbols changed, matched with the chosen bump.
- The changelog compared with the diff, with a migration step for each breaking change and deprecation.
- A clean install of the built artifact on each supported platform, with the smoke usage output and the artifact's digest.
- The SBOM produced from this build, the licence list, the notices present in the packaged artifact (from a listing of its contents), and the result of the copyleft review.
- A test in which a deprecated call still works and emits its warning.
- For a staged channel, the configured pre-release tag or phased release.

What does not count: a tag, a release page, notes written from memory, an SBOM generated from another commit, or a LICENSE file present in the repository but absent from the package.

## The failure path to exercise

Releases usually break consumers silently: a "minor" release that removes a field, an artifact that does not install on a claimed platform, a notice missing from the bundle. Exercise that path. Run the previous release's usage examples or a consumer's test suite against the new artifact. Install on the least common supported platform. Unpack the artifact and look for the notices.

## Candidate criteria

Shapes the contract can adopt as `AC-n`:

- The version change from <old> to <new> matches the public API diff, with breaking changes only in a major version.
- The changelog for <new> lists every breaking change and deprecation with its migration step.
- The artifact for <new> installs and runs <smoke usage> on <each supported platform>, and its digest matches the tested build.
- The artifact contains an SBOM and the licence notices its components require, and no component's licence conflicts with <declared distribution model>.
- Deprecated <feature> keeps working and warns until <announced version or date>.
- A bad release, if any, is deprecated or yanked, and a fixed version is available.

## Limits

An agent cannot see how real consumers react, how fast installed clients adopt the new version, or whether a licence interpretation holds legally. A licence question with legal weight stays `unverified`, with its reason, until the owner or counsel decides. Store review and phased-release progress happen after publishing and belong to the ship step's observations.
