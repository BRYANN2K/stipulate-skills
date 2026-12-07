# release-management — apply

## Method

1. **Classify the release.** What changes for whom (API, behaviour, data format, CLI output, configuration), and through which channel (registry, store, download, image).
2. **Set the version from the public API.** Derive the bump from what consumers can observe, not from the size of the diff. Where practical, the compatibility test is this domain's seam: run the previous release's public usage, or an API diff tool, against the new code. Write it before the change and see it fail when compatibility breaks.
3. **Plan the deprecation.** Emit a warning at the point of use, document the replacement, record the removal version or date, and keep the old path working through the window.
4. **Assemble the licence picture.** Generate the SBOM from the lockfile or the build, list the licences, bundle the notices they require (LICENSE, NOTICE, third-party attributions), and compare copyleft obligations with how the artifact is distributed. When a licence is unclear or two licences conflict, bring it to the owner with the options, because licence acceptance is a legal decision.
5. **Write the notes.** Move Unreleased entries under the version. Breaking changes and deprecations come first, each with its migration step and an example that was run. Add known issues and how to report problems.
6. **Verify the artifact.** Install the built artifact in a clean environment on each supported platform, run the smoke usage, compare its digest with the tested build, and list the package contents to confirm the notices and SBOM are inside.
7. **Prepare the publish and the way forward.** Write the publish command and the channel's staging (pre-release tag, beta track, phased release), and the roll-forward plan: who cuts the fix, how the bad version is deprecated or yanked, how consumers hear about it.
8. **Close out.** Update supported versions, mark deprecated or yanked releases, and schedule the removal the deprecation announced.

## Pitfalls, stated as practice

- When a published version turns out wrong, publish a new one and deprecate or yank the bad one, because consumers' lockfiles and mirrors trust that a version never changes; npm never reuses a version number.
- When judging whether a change breaks consumers, look at observable behaviour (output format, ordering, error messages, defaults) as well as the documented contract, because someone depends on it.
- When the commit log is the only changelog, curate it, because a raw dump buries the breaking change in noise.
- When a dependency arrives or changes its licence, check it before release, because a copyleft obligation found after distribution is costly to meet. AI-suggested code can also carry snippets whose licence nobody recorded, so ask where large pasted blocks came from.
- When a data or wire format changes, ship readers before writers, so older consumers can still read what newer ones write.
- When the version is below 1.0, say what stability consumers can expect, because 0.y.z promises nothing by definition.
- When the release depends on a server change, release the server side first and keep it compatible with clients still on the old version, because installed clients update slowly.
