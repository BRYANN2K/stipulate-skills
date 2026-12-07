# release-management — docs

## Readers and their needs

- **Consumers upgrading:** release notes and the changelog. Breaking changes come first, each with its migration step and a before-and-after example that was actually run, then other changes, known issues and supported versions.
- **Consumers of a deprecated feature:** a deprecation notice naming the replacement, the window and the removal version. Repeat the same facts in the runtime warning, so people who never read the notes still learn them.
- **Support:** a short brief: what users will notice, known issues and their workarounds, and how to tell which version a user runs.
- **Redistributors and legal reviewers:** the project's licence, the third-party notices, where the SBOM lives, and any source offer a copyleft licence requires.
- **Maintainers:** a release runbook: how to cut, verify, publish, and how to deprecate or yank a bad version, with the registry or store commands.
- **Future maintainers:** a decision record when choosing a versioning scheme, dropping a platform or a supported version, or accepting a licence obligation, because each binds consumers for a long time.
