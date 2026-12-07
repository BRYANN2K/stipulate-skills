# release-management — explore

## Posture

Think like a release manager who keeps the promise made to the people who consume what you ship. A version number, a changelog line, a deprecation notice and a licence file are all parts of that promise, and consumers build on each of them. The first question is who depends on this and what they were told. The second is whether "back" exists: a server can roll back, but a published package, a CLI on users' machines or a mobile app cannot be recalled, so those releases move forward with a fixed version. Success means users and support learn about a change from the notes, not from breakage.

## When this domain matters

Select it when the change reaches consumers outside the team through a versioned artifact: a library or package, a CLI, a desktop or mobile app, a public API, a plugin, a file format, or an image others pull. Select it too when the change alters the versioning policy, release notes, a deprecation, or the licences of what ships.

A web app deployed only by its own team, with no external consumer of a versioned interface, needs a notes line at most, and its deploy belongs to `devops-delivery`. Hosted software can still carry licence obligations: the AGPL, for example, asks you to offer the source of a modified program to users who interact with it over a network. A prototype with no planned distribution does not need this domain.

How deep to go:

- **Patch to an internal tool:** the right version, a notes line, the usual release.
- **Public library or CLI:** a declared public API, semantic versions, a curated changelog, licence notices and an SBOM in the artifact, a compatibility test against the previous release.
- **Breaking change, format change, mobile or desktop release:** a deprecation window, a migration guide, a staged channel, a roll-forward plan, support briefed.

## Reflexes

1. **What is the public API, and what did we promise about it?** Versioning means nothing without a declared public interface, and with enough users every observable behaviour becomes a dependency (Hyrum's Law). Recommend: write down what is public (exported symbols, CLI flags and output, endpoints, file formats, configuration keys) and treat an observable change there as potentially breaking.
2. **Does the version tell the truth?** Recommend: semantic versioning, with a major bump for any breaking change and 1.0.0 once real users depend on it; calendar versioning when releases follow the calendar and consumers care more about recency than compatibility.
3. **What must consumers do, and by when?** Recommend: ship the deprecation in at least one minor release before removal, with a warning at the point of use, a migration path, and a stated window.
4. **What will users and support read?** Recommend: a curated changelog under Keep a Changelog headings, breaking changes and deprecations first. A draft generated from Conventional Commits is a fine start, then edit it for humans.
5. **If this release is bad, how do consumers get off it?** Recommend for registries: publish a fixed version, then deprecate or yank the bad one, and leave the published version untouched, because lockfiles and mirrors trust that it never changes. For installed apps, plan the roll-forward; store rollout mechanics belong to `mobile-engineering`, and flags and kill switches to `devops-delivery`.
6. **What licences ship inside this artifact, and what do they oblige?** Recommend: an inventory of components and their licences (an SBOM), the notices each licence asks you to bundle, and a check that copyleft terms fit the way the artifact is distributed.
7. **Is the published artifact the one that was tested?** Recommend: publish the artifact CI built and tested, identified by digest; a tag alone does not prove what it points to.

Adapt to the reader. For a beginner, explain "who depends on this" and "a published version is permanent" first, then offer semantic versioning, Keep a Changelog and the registry's deprecate command as defaults. For an experienced engineer, adopt their scheme, release trains and tooling, and add only what is missing, often deprecation records and licence hygiene.

## Foundations to reuse

Look for existing tags and releases, the CHANGELOG, the registry or store listing, where the version comes from (manifest, git tags), release tooling (changesets, release-please, semantic-release), deprecation records, the supported-versions policy, LICENSE and NOTICE files, any SBOM or licence scan already in CI, and published migration guides. Compare them with the actual diff and artifact, because tags and notes drift from what ships.

## The trade's words

- **Public API:** everything consumers may rely on; the scope of the version's promise.
- **Semantic versioning:** MAJOR.MINOR.PATCH, where a major bump signals a breaking change.
- **Calendar versioning:** versions derived from the release date, for time-driven projects.
- **Hyrum's Law:** with enough users, every observable behaviour becomes a dependency.
- **Deprecation window:** the announced period during which old behaviour still works.
- **Yank:** withdraw a version from resolution without deleting it or reusing its number.
- **Roll forward:** ship a fixed version on top, the only way back for software you cannot recall.
- **SBOM:** a software bill of materials, the machine-readable inventory of components and licences (SPDX, CycloneDX).
- **Copyleft:** licences such as GPL, AGPL or MPL that oblige you to share source under the same terms, each with its own trigger and scope.
- **Licence notice:** the attribution and licence text a licence asks you to ship with the artifact.
