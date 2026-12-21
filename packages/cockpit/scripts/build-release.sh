#!/usr/bin/env bash
# Cross-build the cockpit's release archives and their checksums.
#   build-release.sh <version> <outdir>
# <version> is semver without a leading "v" (1.2.3, 1.2.3-rc.1). Writes to <outdir> one
# stip-cockpit_<version>_<os>_<arch>.tar.gz per target (the binary and the LICENSE) and
# checksums.txt in the sha256sum format. The release workflow signs checksums.txt.
set -euo pipefail

usage() { echo "usage: build-release.sh <version> <outdir>   (version: semver without a leading v, e.g. 1.2.3)" >&2; exit 1; }

[ "$#" -eq 2 ] || usage
version=$1
outdir=$2

num='(0|[1-9][0-9]*)'
ident='[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*'
if ! [[ "$version" =~ ^$num\.$num\.$num(-$ident)?(\+$ident)?$ ]]; then
  echo "build-release.sh: '$version' is not a semver version without a leading v" >&2
  exit 1
fi
[ -n "$outdir" ] || usage

cockpit=$(cd "$(dirname "$0")/.." && pwd)
license="$cockpit/../../LICENSE"
[ -f "$license" ] || { echo "build-release.sh: no LICENSE at $license" >&2; exit 1; }

if command -v sha256sum >/dev/null 2>&1; then
  sha256() { sha256sum "$@"; }
elif command -v shasum >/dev/null 2>&1; then
  sha256() { shasum -a 256 "$@"; }
else
  echo "build-release.sh: needs sha256sum or shasum" >&2
  exit 1
fi

mkdir -p "$outdir"
outdir=$(cd "$outdir" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

archives=()
for os in darwin linux; do
  for arch in amd64 arm64; do
    stage="$work/${os}_${arch}"
    mkdir -p "$stage"
    echo "building $os/$arch" >&2
    (cd "$cockpit" && CGO_ENABLED=0 GOOS=$os GOARCH=$arch go build -trimpath \
      -ldflags "-s -w -X main.version=$version" -o "$stage/stip-cockpit" ./cmd/stip-cockpit)
    cp "$license" "$stage/LICENSE"
    name="stip-cockpit_${version}_${os}_${arch}.tar.gz"
    # COPYFILE_DISABLE keeps macOS tar from adding ._ resource-fork entries.
    COPYFILE_DISABLE=1 tar -czf "$work/$name" -C "$stage" stip-cockpit LICENSE
    archives+=("$name")
  done
done

# Publish only once every target built, so a failed build leaves no partial release.
for name in "${archives[@]}"; do mv "$work/$name" "$outdir/$name"; done
(cd "$outdir" && sha256 "${archives[@]}" > checksums.txt)
echo "wrote ${#archives[@]} archives and checksums.txt to $outdir" >&2
