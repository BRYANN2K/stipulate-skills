# stip-cockpit

The tech lead's view of a Stip 3 project, in the terminal. Optional: Stip works without it.

```sh
go install github.com/BRYANN2K/stipulate-skills/packages/cockpit/cmd/stip-cockpit@stip3
cd your-project && stip-cockpit
```

From a clone: `cd packages/cockpit && go build -o stip-cockpit ./cmd/stip-cockpit`.

It reads `python3 .stip/stip.py status --json` (schema 1) and acts only through the engine's commands, shown in the key bar. See [docs/stip3.md](../../docs/stip3.md#the-cockpit).

Built with Bubble Tea and Lip Gloss. The palette, the scroller and the text helpers come from [sbx-burner](https://github.com/BRYANN2K/sbx-burner) (Apache-2.0, same author).
