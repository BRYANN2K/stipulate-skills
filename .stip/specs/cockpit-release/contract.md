# cockpit-release: Signed cockpit binaries on a cockpit-v tag

## Why
Today the cockpit installs only with `go install`, so every user needs a Go toolchain, and nobody can check that a binary was built from this repository. The bots' machines and Bryan's teammates should get a prebuilt binary they can verify. A release built in CI from a tag, with checksums signed keylessly by the workflow's own identity (Sigstore cosign), gives both. Without it, the cockpit stays a developer-only tool and any binary passed around is unverifiable.

## Scope
- `packages/cockpit/scripts/build-release.sh <version> <outdir>` cross-builds `./cmd/stip-cockpit` with `CGO_ENABLED=0` for darwin and linux, amd64 and arm64, with `-trimpath` and `-ldflags "-s -w -X main.version=<version>"`.
- It writes to `<outdir>` one archive per target, `stip-cockpit_<version>_<os>_<arch>.tar.gz`, holding the `stip-cockpit` binary and the repository's `LICENSE`, plus `checksums.txt` with one `sha256  <archive name>` line per archive (the `sha256sum` format).
- It refuses a version that is not semver without a leading `v` (`1.2.3`, `1.2.3-rc.1`) and exits 1 without writing archives.
- A workflow `.github/workflows/cockpit-release.yml` runs only on pushed tags matching `cockpit-v*`. It derives the version from the tag (`cockpit-v1.2.3` → `1.2.3`), runs the script, signs `checksums.txt` with `cosign sign-blob --yes --bundle checksums.txt.sigstore.json` (keyless, through the workflow's OIDC token), and creates the GitHub release for the tag with `gh release create`, attaching the archives, `checksums.txt` and the bundle.
- Its permissions are `contents: write` and `id-token: write`, and nothing else. Its actions are pinned to a full commit SHA.
- `packages/cockpit/README.md` gains a section `## Install a signed binary`: download, `cosign verify-blob` with `--bundle`, `--certificate-identity-regexp` naming this repository's release workflow and `--certificate-oidc-issuer https://token.actions.githubusercontent.com`, then `sha256sum -c` (or `shasum -a 256 -c` on macOS), and how to cut a release (`git tag cockpit-v<version>`, push the tag).
- A plain `go build` without ldflags still reports the dev version (`0.1.0-dev`).

## Out of scope
- Windows builds, Homebrew taps, package managers, notarization of macOS binaries.
- Pushing a tag or publishing a release: that is Bryan's act.
- Signing the Python engine or the skills.
- goreleaser or any new Go dependency.

## Acceptance criteria (EARS)
- AC-1: When a maintainer runs `build-release.sh 1.2.3 <outdir>`, the system shall write the four archives `stip-cockpit_1.2.3_{darwin,linux}_{amd64,arm64}.tar.gz` and a `checksums.txt` whose lines match the archives' SHA-256.
- AC-2: When the archive for the current platform is unpacked, the system shall provide a `stip-cockpit` binary that prints `stip-cockpit 1.2.3` for `--version`, and the `LICENSE` file.
- AC-3: If the version is not semver without a leading `v`, then the script shall exit 1 and write no archive.
- AC-4: When a tag `cockpit-v<version>` is pushed, the workflow shall build with the version taken from the tag, sign `checksums.txt` keylessly with cosign into a bundle, and create the GitHub release with the archives, the checksums and the bundle; it shall run on no other event.
- AC-5: The workflow shall request only `contents: write` and `id-token: write`, and every `uses:` shall be pinned to a 40-character commit SHA.
- AC-6: When a user reads packages/cockpit/README.md, the section `## Install a signed binary` shall give the `cosign verify-blob` command with the bundle, the certificate identity of this repository's workflow and the GitHub OIDC issuer, and the checksum check.
- AC-7: When the cockpit is built without ldflags, `stip-cockpit --version` shall still print `stip-cockpit 0.1.0-dev`.

## Builders' latitude
- Decide alone: the script's internals, the archive layout inside the tarball root, the workflow's job names and steps, which SHAs to pin (current releases of actions/checkout, actions/setup-go and sigstore/cosign-installer), unit tests.
- Park: any new dependency, any change to the cockpit's behaviour, other platforms, publishing anything, any change to an acceptance test.

## Risks and rollback
- A wrong certificate identity in the docs makes verification fail for users: AC-6 pins its shape, and the first release is checked by hand.
- Pinned SHAs go stale: acceptable, Dependabot or a later spec can bump them.
- Rollback: revert the merge; delete a bad release and its tag on GitHub.
