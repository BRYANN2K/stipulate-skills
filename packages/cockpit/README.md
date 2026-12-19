# stip-cockpit

The tech lead's view of a Stip 3 project, in the terminal. Optional: Stip works without it.

Why it exists: with Stip 3, agents build while you are away, and a night produces more than you can read. Your job becomes deciding: answer a parked question, approve a contract, merge or send back a PR. The cockpit puts those decisions first and gives each one a single key, without adding logic of its own. The engine stays the only source of truth, so bots and scripts can do through the CLI exactly what you do here.

```sh
go install github.com/BRYANN2K/stipulate-skills/packages/cockpit/cmd/stip-cockpit@stip3
cd your-project && stip-cockpit
```

From a clone: `cd packages/cockpit && go build -o stip-cockpit ./cmd/stip-cockpit`.

It reads `python3 .stip/stip.py status --json` (schema 1) and acts only through the engine's commands, shown in the key bar. See [docs/stip3.md](../../docs/stip3.md#the-cockpit).

Built like [sbx-burner](https://github.com/BRYANN2K/sbx-burner)'s TUI, on its stack and with its code (Apache-2.0, same author): the palette and layout helpers, the scroller, the markdown renderer and the embedded terminal (`creack/pty`, `vt10x`). The logo is Stip's octopus mascot drawn in braille, and it blinks like burner's.
