# stip-cockpit

The tech lead's view of a Stip 3 project, in the terminal. Optional: Stip works without it.

Why it exists: with Stip 3, agents build while you are away, and a night produces more than you can read. Your job becomes deciding: answer a parked question, approve a contract, merge or send back a PR. The cockpit puts those decisions first and gives each one a single key, without adding logic of its own. The engine stays the only source of truth, so bots and scripts can do through the CLI exactly what you do here.

```sh
go install github.com/BRYANN2K/stipulate-skills/packages/cockpit/cmd/stip-cockpit@stip3
cd your-project && stip-cockpit
```

From a clone: `cd packages/cockpit && go build -o stip-cockpit ./cmd/stip-cockpit`.

## Install a signed binary

No Go toolchain needed. Each release holds one archive per platform (`darwin` and `linux`, `amd64` and `arm64`), a `checksums.txt`, and `checksums.txt.sigstore.json`: the checksums signed keylessly by this repository's release workflow (Sigstore). You need [cosign](https://docs.sigstore.dev/cosign/system_config/installation/) to verify.

1. From the [releases](https://github.com/BRYANN2K/stipulate-skills/releases) page, pick a `cockpit-v<version>` release and download, into one directory, the archive for your platform, `checksums.txt` and `checksums.txt.sigstore.json`. With `gh`:

   ```sh
   VERSION=1.2.3 OS=darwin ARCH=arm64   # OS: darwin or linux, ARCH: amd64 or arm64
   gh release download "cockpit-v$VERSION" --repo BRYANN2K/stipulate-skills \
     --pattern "stip-cockpit_${VERSION}_${OS}_${ARCH}.tar.gz" --pattern 'checksums.txt*'
   ```

2. Check that `checksums.txt` was signed by this repository's workflow `.github/workflows/cockpit-release.yml`, run on a `cockpit-v` tag:

   ```sh
   cosign verify-blob checksums.txt \
     --bundle checksums.txt.sigstore.json \
     --certificate-identity-regexp '^https://github\.com/BRYANN2K/stipulate-skills/\.github/workflows/cockpit-release\.yml@refs/tags/cockpit-v' \
     --certificate-oidc-issuer https://token.actions.githubusercontent.com
   ```

   It must print `Verified OK`. Stop if it does not.

3. Check your archive against the verified checksums:

   ```sh
   sha256sum -c --ignore-missing checksums.txt               # Linux
   shasum -a 256 -c --ignore-missing checksums.txt           # macOS
   ```

4. Unpack and install:

   ```sh
   tar -xzf "stip-cockpit_${VERSION}_${OS}_${ARCH}.tar.gz" stip-cockpit
   install -m 0755 stip-cockpit /usr/local/bin/   # or any directory on your PATH
   stip-cockpit --version
   ```

macOS binaries are not notarized: one fetched with a browser is quarantined by Gatekeeper, one fetched with `gh` or `curl` is not.

### Cut a release

For maintainers. The tag carries the version, semver after the `cockpit-v` prefix:

```sh
git tag cockpit-v1.2.3
git push origin cockpit-v1.2.3
```

The push starts `.github/workflows/cockpit-release.yml`, which builds with `scripts/build-release.sh`, signs `checksums.txt` and creates the GitHub release. It runs `go vet` and `go test` first, and a failure stops the release. A version with a pre-release part (`cockpit-v1.2.3-rc.1`) is published as a pre-release, so it never becomes the latest release. To try the build locally: `bash packages/cockpit/scripts/build-release.sh 1.2.3 dist`.

## The home

The header's run line ends with the run's cost, then the tokens of every spec: `$8.94 · tokens 2.41M in 186k out 1.92M cache`. `in` is what the agents read, `out` what they wrote, `cache` what they read again from the cache. A count is written plain under 1,000, in thousands under a million (`186k`), then in millions (`2.41M`, `1.1M`).

The right column details the selected spec. Among its rows:

- `COST`: the spec's cost, its build attempts and the time spent, as `$2.56 · try 1/6 · 28 min`.
- `TOKENS`: the spec's own tokens, as `612k in · 41k out · 498k cache`.
- `try`, the try row: where your manual try of the PR stands, from the engine's checklist. `· not tried 0/5 checks · p opens the checklist` when no scenario is marked, `✗ 1 failed` as soon as one failed, `✓ tried 5/5 ok` when all are ok. A spec without try scenarios has no try row.
- `ACCEPTANCE CRITERIA`: one line per criterion, with its sign (`✓` proven, `✗` failed, `·` not run yet), its id and its title, or its text when it has no title.

The cockpit shows what the engine prints. With an engine that prints no `tokens` or no `try.checks`, those figures and rows are left out, and the rest works as before.

`h` opens the help: a box over the home, which stays dimmed behind it, explaining the list, the signs, the header and the keys. `h` or `esc` closes it. `h` no longer moves to the left column: `←` does, and `→` or `tab` moves to the right one.

## Print a frame: `--once` and `--keys`

`stip-cockpit --once` prints one frame of the home and exits; `--width` and `--height` set its size (140 by 44 by default). It is how a script or a test reads a screen.

`--keys` replays keys before the frame is printed, to reach another screen or to act:

```sh
stip-cockpit --once --keys right,down            # the second spec of the list, selected
stip-cockpit --once --keys h                     # the home with its help open
stip-cockpit --once --keys "r,not ready,enter"   # runs: stip.py reject <id> "not ready"
```

The list is comma-separated. An item is a key name (`enter`, `esc`, `tab`, `space`, `up`, `down`, `left`, `right`, `backspace`, `pgup`, `pgdown`, `home`, `end`, `ctrl+r`, `comma`), or else text, typed one character at a time. Each engine command a key starts runs to its end before the next key, and the project is read again after it, so the frame shows the result. These commands are real: `--keys m` merges. A command that would open the cockpit's terminal (`d`, `t`) runs without a terminal and without input. `--keys` needs `--once`.

## How it works

It reads `python3 .stip/stip.py status --json` (schema 1) and acts only through the engine's commands, shown in the key bar. See [docs/stip3.md](../../docs/stip3.md#the-cockpit).

Built like [sbx-burner](https://github.com/BRYANN2K/sbx-burner)'s TUI, on its stack and with its code (Apache-2.0, same author): the palette and layout helpers, the scroller, the markdown renderer and the embedded terminal (`creack/pty`, `vt10x`). The logo is Stip's octopus mascot drawn in braille, and it blinks like burner's.
