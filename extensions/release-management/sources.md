# release-management — sources

Practitioner sources behind this extension, consulted on 2026-12-06. The phase files adapt them as craft; they are not legal advice or certification by the cited organizations.

## Versions, changelogs and deprecation

- [Semantic Versioning 2.0.0](https://semver.org/): public API, immutable published versions, 0.y.z, deprecation before removal.
- [Calendar Versioning](https://calver.org/): when calendar-based versions fit.
- [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/): change types, Unreleased, yanked releases, against commit-log dumps.
- [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/): commit types mapped to version bumps and generated changelogs.
- [Hyrum's Law](https://www.hyrumslaw.com/), Hyrum Wright: observable behaviour becomes the contract.
- [npm Unpublish Policy](https://docs.npmjs.com/policies/unpublish), npm Docs: version numbers are never reused; deprecate instead.

## Releasing what cannot be recalled

- [Canary Release](https://martinfowler.com/bliki/CanaryRelease.html), Danilo Sato (2014): the caveat for client-installed software.
- [Feature Toggles](https://martinfowler.com/articles/feature-toggles.html), Pete Hodgson (2017): release toggles, kill switches, carrying cost.
- [Ensuring rollback safety during deployments](https://builder.aws.com/content/3F04j2yRAAMBuPSPs50xwXZqg01/ensuring-rollback-safety-during-deployments), Sandeep Pokkunuri, AWS: readers before writers, two-phase changes.
- [Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases/), Apple: phased release, pause, manual downloads.
- [Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149), Google Play Console Help: halting keeps updated users on the version.
- [Reliable Product Launches at Scale](https://sre.google/sre-book/reliable-product-launches/), Google SRE book, ch. 27: launch checklists, client compatibility.
- [Order 34-70694, Knight Capital](https://www.sec.gov/litigation/admin/2013/34-70694.pdf), U.S. SEC (2013): a repurposed flag and a missed server.

## Licence hygiene

- [SPDX](https://spdx.dev/) and [CycloneDX](https://cyclonedx.org/): SBOM formats and licence identifiers.
- [The Minimum Elements for an SBOM](https://www.ntia.gov/report/2021/minimum-elements-software-bill-materials-sbom), NTIA (2021): what an SBOM records.
- [REUSE](https://reuse.software/), FSFE: declaring copyright and licence for every file.
- [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0), section 4: redistribution and NOTICE obligations.
- [GNU Affero General Public License v3](https://www.gnu.org/licenses/agpl-3.0.html), Free Software Foundation, section 13: source offered to users over a network.
- [GNU licences FAQ](https://www.gnu.org/licenses/gpl-faq.html), Free Software Foundation: copyleft obligations when distributing.
- [Choose a License appendix](https://choosealicense.com/appendix/), GitHub: licence conditions side by side.
- [Open Source Security and Risk Analysis](https://www.blackduck.com/resources/analyst-reports/open-source-security-risk-analysis.html), Black Duck (vendor research, 2026): licence conflicts in audited codebases and AI-assisted "licence laundering".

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
