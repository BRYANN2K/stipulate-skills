# stip-cockpit

The tech lead's view of a Stip 3 project, in the terminal. Optional: Stip works without it.

Why it exists: with Stip 3, agents build while you are away, and a night produces more than you can read. Your job becomes deciding: answer a parked question, approve a contract, merge or send back a PR. The cockpit puts those decisions first and gives each one a single key, without adding logic of its own. The engine stays the only source of truth, so bots and scripts can do through the CLI exactly what you do here.

```sh
go install github.com/BRYANN2K/stip/packages/cockpit/cmd/stip-cockpit@latest
cd your-project && stip-cockpit
```

From a clone: `cd packages/cockpit && go build -o stip-cockpit ./cmd/stip-cockpit`.

## Install a signed binary

No Go toolchain needed. Each release holds one archive per platform (`darwin` and `linux`, `amd64` and `arm64`), a `checksums.txt`, and `checksums.txt.sigstore.json`: the checksums signed keylessly by this repository's release workflow (Sigstore). You need [cosign](https://docs.sigstore.dev/cosign/system_config/installation/) to verify.

1. From the [releases](https://github.com/BRYANN2K/stip/releases) page, pick a `cockpit-v<version>` release and download, into one directory, the archive for your platform, `checksums.txt` and `checksums.txt.sigstore.json`. With `gh`:

   ```sh
   VERSION=1.2.3 OS=darwin ARCH=arm64   # OS: darwin or linux, ARCH: amd64 or arm64
   gh release download "cockpit-v$VERSION" --repo BRYANN2K/stip \
     --pattern "stip-cockpit_${VERSION}_${OS}_${ARCH}.tar.gz" --pattern 'checksums.txt*'
   ```

2. Check that `checksums.txt` was signed by this repository's workflow `.github/workflows/cockpit-release.yml`, run on a `cockpit-v` tag:

   ```sh
   cosign verify-blob checksums.txt \
     --bundle checksums.txt.sigstore.json \
     --certificate-identity-regexp '^https://github\.com/BRYANN2K/stip/\.github/workflows/cockpit-release\.yml@refs/tags/cockpit-v' \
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

The left column is one list of every spec, in groups, so the whole project shows at a glance:

| Group | What it lists | What a row says |
|---|---|---|
| `NEEDS YOU` | Everything that waits for you, in the engine's order | The reason (`review`, `question`, `CI red`, `approve`…) and the PR number |
| `BUILDING` | Specs that build or resume, and PRs that do not need you yet | The build's step, or `CI 5/11` while a PR's CI still runs |
| `WAITING` | Approved specs that have not started | What it waits for, in the engine's words (`waits for beta (building)`) |
| `DRAFTS` | Drafts that are not already under `NEEDS YOU` | `draft` |
| `MERGED` | Merged specs, the latest first | The PR number |

A title is followed by the number of its rows. A spec is listed once: one that needs you is under `NEEDS YOU` alone, whatever its state, and a draft is not repeated when its spec already has a group. An empty `NEEDS YOU` says `nothing waits for you`, another empty group says `none`, and `DRAFTS` is left out when there is no such draft. `↑` `↓` move the cursor from spec to spec through every group, never onto a title; a list longer than the screen scrolls with the cursor. When the project is read again, the cursor stays on its spec, even if the spec changed group. `←`, `→` and `tab` do nothing on the home: there is one list, and the keys (`enter`, `c`, `p`, `l`, …) act on the selected spec at once. Under 100 columns the home shows the list alone.

The right column details the selected spec. Among its rows:

- `COST`: the spec's cost, its build attempts and the time spent, as `$2.56 · try 1/6 · 28 min`.
- `TOKENS`: the spec's own tokens, as `612k in · 41k out · 498k cache`.
- `try`, the try row: where your manual try of the PR stands, from the engine's checklist. `· not tried 0/5 checks · p opens the checklist` when no scenario is marked, `✗ 1 failed` as soon as one failed, `✓ tried 5/5 ok` when all are ok. A spec without try scenarios has no try row.
- `ACCEPTANCE CRITERIA`: one line per criterion, with its sign (`✓` proven, `✗` failed, `·` not run yet), its id and its title, or its text when it has no title.

The cockpit shows what the engine prints. With an engine that prints no `tokens` or no `try.checks`, those figures and rows are left out, and the rest works as before.

`h` opens the help: a box over the home, which stays dimmed behind it, explaining the list, the signs, the header and the keys. `h` or `esc` closes it.

## The contract: comment it, send it, read the revision

`c` on the home opens a spec's contract. You read it, comment its lines, send the comments to the LLM, then read what it changed, without leaving the cockpit.

**Comment.** The left pane, `CONTRACT`, is `contract.md` with a cursor on one line. The right pane, `HOW IT IS TESTED`, says how each criterion is tested in plain words: its id and title, its numbered steps, then each expected result after `→`. A criterion whose test plan is empty shows `no steps written`.

| Key | What it does |
|---|---|
| `↑` `↓` | Move to the previous or next non-blank line. `pgup`/`pgdn` move by a page, `g`/`G` to the first or last line |
| `c` | Comment the selected line: type under it, `enter` saves, `esc` cancels. It runs `stip.py comment <id> --line <n> "<text>"`, with `n` the line of `contract.md` |
| `s` | Send the open comments to the LLM: `stip.py revise <id>`. With no open comment it says so and runs nothing |
| `tab` | Contract ↔ tests: `↑` `↓` then scroll the tests |
| `a` | Approve, once both panes were read to the end |
| `e` | Open `contract.md` in your editor |
| `h` | This screen's help |

A saved comment shows under its line as `◆ you <text>`, and the top right counts them: `read 35 % · 2 comments · s sends them to the LLM`. After `s`, a wait screen says `the LLM revises <id> from your 2 comments`; this is an LLM run and can take minutes. If it fails, the screen keeps the engine's words; your comments are kept and the draft is unchanged.

**The revised view.** When the engine reports a revision, the same screen shows it:

- Left, `CONTRACT` with `2 changes · n next change`: the whole contract as a diff. `− ` is a line the LLM removed, `+ ` a line it wrote; the other lines did not change. The change under the cursor is highlighted.
- Right, `ACCEPTANCE CRITERIA`: one line per criterion; one whose line the revision added or rewrote is marked `+`, with its steps, its results and its test.
- `THE LLM`: what the revision cost, as `stip-define · 1 run · $0.42 · 2 min`, then its tokens. `the previous approval no longer holds` appears when the spec was approved before.
- `YOUR COMMENTS`: `✓` and what the LLM did for each comment it applied, `✗` and its reason for each one it did not.

| Key | What it does |
|---|---|
| `n` | Jump to the next change, back to the first after the last |
| `a` | Approve this version (`stip.py approve <id>`), once the diff was read to the end; `G` jumps there |
| `c` | Comment a line again, as above; `s` then sends it. A removed line cannot be commented: it is no longer in `contract.md` |
| `u` | Undo the revision: `stip.py revise <id> --undo` |
| `tab` | Focus the right column, to scroll it |

The comments, the test plan and the diff come from the engine (`comments`, `revision`, and each criterion's `title`, `steps`, `expect` and `tests` in `status --json`). An engine older than them rejects `comment` and `revise`: the cockpit shows its error, as for any failed command, and criteria show `no steps written`.

## The PR: check it by hand, then merge it or send it back

`p` on the home opens a spec's PR (`enter` too, on a spec whose PR waits for you). The crumb gives its facts: `PR #8 · 517 lines · try 1/6 · $2.56 · 612k in · 41k out`, that is the PR, the size of its diff, the build attempts, the cost and the tokens read and written.

**Left, what the engine and the agents did.** `PROVEN BY THE ENGINE` lists each acceptance criterion with its sign (`✓` proven, `✗` failed, `·` not run yet), its id and its title. `EVIDENCE` says what the engine ran to prove them, `on <commit>` (the first 10 characters of the commit it tested): one line per command with its exit code, as `✓ <command> → exit 0` or `✗ <command> → exit 2`, `· no check` when the project has no check command, then each doc the spec had to update, as `✓ <path>` or `✗ <path> missing`. Below: `CI`, `REVIEW` with the reviewer's findings and then the reviewer's note, `WHAT THE BUILDER DECIDED` with each decision and its why under it, then the PR's link, the project inputs the spec cites and its history. `pgup`/`pgdn` scroll this column.

A review that ended without a verdict but left a note (a reviewer that timed out, say) shows `· no verdict` and the note under it; `· not reviewed yet` means there is no review at all.

The PR on GitHub holds only its public description, so these notes are read here; the engine also writes them to `.stip/state/<id>/notes.md`. The evidence comes from the spec's `evidence` in `status --json`: an engine older than it shows no `EVIDENCE` block.

**`CRITERIA CHECK`, first in the left column.** With `agents.checker` set, an agent uses the product before the PR opens and gives each criterion a verdict (see [Checking the criteria](../../docs/stip3.md#checking-the-criteria)). The block says which commit it checked, `on <commit>`, then one line per criterion:

| Sign | Verdict | What is under it |
|---|---|---|
| `✓` | `held` | Nothing: the agent saw it work |
| `✗` | `not held` | Its evidence. The line quotes the words that do not hold: `✗ AC-2 not held · “exit 2”` |
| `?` | `unclear` | Both ways to read the quoted words (`reads as: …`, `or as: …`), then its evidence |
| `?` | `not proven` | What stopped the agent, and what it would take |

Then come the agent's notes, on what no criterion says. When the tests are red, the block gives the reason; when you opened the PR anyway, it gives yours. A spec without a check has no such block.

**A spec that is held back.** When a criterion is not held, or when the tests stay red, the engine opens no PR and waits for you. The home's detail says `held back`, and the PR screen `held back: no pull request`. Read the block, then press one key. Each one asks for a line of text: `enter` sends it, `esc` cancels, and an empty line runs nothing.

| Key | When | What it runs |
|---|---|---|
| `a` | Something has to change: say what. A builder corrects it, then every criterion is checked again | `stip.py answer <id> "<text>"` |
| `s` | It is fine as it is: say why. The criteria are checked again with your answer, and no builder changes the code. It does nothing when the tests are red | `stip.py answer <id> "<text>" --as-is` |
| `o` | You want the PR anyway: say why. It opens as a draft, `NOT PROVEN`, and its description gives your reason, which is public | `stip.py open <id> "<text>"` |
| `r` | Its contract has to change: say why | `stip.py reject <id> "<text>"` |

After `a` or `s`, the next run does the work. For red tests, the block `QUESTION` keeps the end of their output.

**Right, `TRY IT`: the checklist.** One item per try scenario of the spec, and the count in the title: `1/5 ok · 1 failed`. `✓` is a scenario you marked ok, `·` one you have not tried, `✗` one you marked failed, with your note under it as `you: <note>`. The selected scenario shows the try command as `$ <command>`. A spec without try scenarios shows `No try scenario to check.`

**Under 100 columns, one column.** A terminal narrower than 100 columns has no room for two readable columns, so the PR screen shows one: `TRY IT` and `DECIDE` first, then the left column's sections (`PROVEN BY THE ENGINE`, `EVIDENCE`, `CI`, `REVIEW`, …), each at the full width. `pgup`/`pgdn` (or the mouse wheel) scroll the whole column, so `pgdn` reaches the engine's sections under a long checklist. `↑` `↓` still move between the scenarios and bring the selected one back into view; `enter`, `space`, `x`, `m`, `r` and the other keys work as on the wide screen. From 100 columns up, the two columns stay side by side.

| Key | What it does |
|---|---|
| `↑` `↓` | Move between the scenarios |
| `enter` | Run the try command in the cockpit's terminal: `stip.py try <id> --run` |
| `space` | Mark the selected scenario ok: `stip.py try <id> --ok <n>` |
| `x` | Mark it failed: type a note, `enter` saves, `esc` cancels. It runs `stip.py try <id> --failed <n> --note "<note>"` |
| `m` | Merge into the base branch, by the merge rule below |
| `r` | Send the PR back: type why, then `stip.py reject <id> "<why>"`. The engine adds the failed scenarios and their notes |
| `d` `o` | Read the diff · open the PR on GitHub. On a spec that is held back, `o` opens its PR anyway |
| `s` | On a spec held back by its criteria: it is fine as it is |
| `c` `l` `a` | The contract · the live log · answer a parked question |
| `h` | This screen's help |
| `esc` | Back to the home |

**The merge rule.** `m` merges at once (`stip.py accept <id>`) when every scenario is ok, or when the spec has none. With a scenario untried or failed, it asks why and runs `stip.py accept <id> --reason "<why>"`; the engine keeps the reason in the spec's history. It asks too after a failed QA, and when a criterion of the check is not held, for instance after a CI fix that broke it: the prompt names them. It does not ask about the criteria of a PR you opened anyway: you already said why. `m` on the home follows the same rule. The engine enforces it: a merge it refuses stays on the wait screen with its reasons.

The marks live in the engine (`try.checks` in `status --json`), so a mark made with the CLI shows here, and the screen is read again after each mark. With an engine older than the checklist, the scenarios all show untried, and `--ok`, `--failed` and `--reason` are refused: the cockpit shows the engine's error, as for any failed command.

## Print a frame: `--once` and `--keys`

`stip-cockpit --once` prints one frame of the home and exits; `--width` and `--height` set its size (140 by 44 by default). It is how a script or a test reads a screen.

`--keys` replays keys before the frame is printed, to reach another screen or to act:

```sh
stip-cockpit --once --keys right,down            # the second spec of the list, selected
stip-cockpit --once --keys h                     # the home with its help open
stip-cockpit --once --keys "r,not ready,enter"   # runs: stip.py reject <id> "not ready"
stip-cockpit --once --keys p,down,space          # the PR's checklist: marks its second scenario ok
```

The list is comma-separated. An item is a key name (`enter`, `esc`, `tab`, `space`, `up`, `down`, `left`, `right`, `backspace`, `pgup`, `pgdown`, `home`, `end`, `ctrl+r`, `comma`), or else text, typed one character at a time. Each engine command a key starts runs to its end before the next key, and the project is read again after it, so the frame shows the result. These commands are real: `--keys m` merges. A command that would open the cockpit's terminal (`d`, `t`, `enter` on the checklist) runs without a terminal and without input. `--keys` needs `--once`.

## How it works

It reads `python3 .stip/stip.py status --json` (schema 1) and acts only through the engine's commands, shown in the key bar. See [docs/stip3.md](../../docs/stip3.md#the-cockpit).

Built like [sbx-burner](https://github.com/BRYANN2K/sbx-burner)'s TUI, on its stack and with its code (Apache-2.0, same author): the palette and layout helpers, the scroller, the markdown renderer and the embedded terminal (`creack/pty`, `vt10x`). The logo is Stip's octopus mascot drawn in braille, and it blinks like burner's.
