# Contributing

Stip is an engine, two skills and a cockpit. The engine decides, the skills talk, the cockpit shows. Keep each one to its part: a rule that must hold belongs in the engine, never only in a skill's text.

## Where things live

| Path | What it is |
| --- | --- |
| `scripts/stip.py`, `scripts/stip_tui.py` | The engine and its monitor: Python 3.10+, standard library only. **Edit these files, never their copies.** |
| `skills/stip-define/`, `skills/stip-build/` | The two skills. Each one ships a copy of the engine. |
| `packages/cockpit/` | `stip-cockpit`, in Go. It has no logic of its own: it reads the engine's JSON and runs its commands. Its look is in [DESIGN.md](DESIGN.md). |
| `bin/install.mjs`, `scripts/install.py` | The two installers, with and without Node.js. |
| `.stip/specs/`, `tests/acceptance/` | The contracts Stip was built from, and their tests. **Both are locked**: a change needs the tech lead's approval. |
| `tests/` | The unit tests of the engine and of the installers. |

## After a change

```sh
python3 scripts/build_skills.py       # copies the engine into both skills
python3 scripts/validate_skills.py
python3 scripts/run_tests.py          # several processes; add a pattern to run fewer files
node --test tests/*.mjs               # the npx installer
(cd packages/cockpit && go vet ./... && go test ./...)
```

`bash scripts/check.sh` checks all of that in one go. `python3 .stip/stip.py verify` runs the acceptance tests of every spec, then the repository's check.

`build_skills.py` also refreshes the engine this repository runs its own builds with: when the repository has a `.stip/` folder, it copies `scripts/stip.py` and `scripts/stip_tui.py` to `.stip/`. `python3 scripts/build_skills.py --check` fails and names the file when a copy differs from `scripts/`. Do not edit `.stip/stip.py` or `.stip/stip_tui.py`: the next run overwrites them. Projects that use Stip are not affected; they install the engine with `stip.py init`.

## Expectations

- **Test what a user sees**, with the failure path. A test that never failed proves nothing: check that it fails without your change.
- **Never lose the user's work.** The engine restores, sets aside or refuses; it does not delete what it did not write.
- **Say what is verified, and what is not.** [The guide keeps that list](docs/stip3.md#verified-and-not-yet).
- **Write in English**, and match each example to a real command.
- **The two skills and the engine's commands and JSON are the public interface.** A change that breaks one of them says so, and says how to migrate.
- **Pull requests** follow [the template](.github/pull_request_template.md): a Conventional Commits title, then why, what changes, how to test and the risk.

The seven skills of Stip 2 are archived on the [`stip-2` branch](https://github.com/BRYANN2K/stip/tree/stip-2), and take no more changes.
