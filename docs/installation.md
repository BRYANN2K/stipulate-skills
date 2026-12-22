# Installation

Stip is two skills for your coding client, `stip-define` and `stip-build`. They carry the engine, which copies itself into your project on first use.

## Requirements

- **Git** and **Python 3.10+** for the engine. It has no other dependency.
- **Node.js 22.20+** for the installer. [Without Node.js](#without-nodejs), use the Python installer.
- **An agent CLI** that the engine can start. It is Claude Code (`claude`) by default; [any CLI that reads a prompt on stdin](stip3.md#configuration-stipconfigjson) can replace it.
- For pull requests on GitHub, the [GitHub CLI](https://cli.github.com) (`gh`), signed in.

Two tools are optional: [`stip-cockpit`](../packages/cockpit/README.md), the terminal app for your decisions, and [sbx-burner](https://github.com/BRYANN2K/sbx-burner), which runs the agents in a disposable VM.

## One command

Run it from your project's folder:

```sh
npx github:BRYANN2K/stip
```

| Option | What it does |
| --- | --- |
| `--agent <client> ...` | The clients that get the skills: `claude-code` (the default), `codex`, `opencode`, or several of them. |
| `--global` | Installs them for all your projects, instead of this one. |
| `--yes` | Asks nothing. |
| `--dry-run` | Prints what it would install, and changes nothing. |

The installer checks Python, then runs the [skills CLI](https://github.com/vercel-labs/skills), at a fixed version, to copy the two skills. It adds no hook, no configuration and no command file; the skills CLI keeps its own record in `skills-lock.json`. The skills CLI also works on its own: `npx skills add BRYANN2K/stip`.

For a fixed version, name a commit: `npx "github:BRYANN2K/stip#<commit>"`.

## First use

Open your coding client in the project and bring an idea:

```text
/stip-define I want to export my links as CSV. Challenge me.
```

In Codex, type `$stip-define`. The first time, the skill runs `stip.py init`, which writes `.stip/`, a few `.gitignore` lines and deny rules in `.claude/settings.json`. Commit those files. The [guide](stip3.md#quick-start) goes on from there.

## Without Node.js

From a clone of this repository:

```sh
python3 scripts/install.py --destination <skills folder> --dry-run
python3 scripts/install.py --destination <skills folder>
```

The skills folder is `.claude/skills` in a project for Claude Code, or `~/.claude/skills` for all your projects. Give its full path. The installer refuses to replace a folder it did not write, or one you have changed.

## Updates

Run the same command again. It updates the skills, not the engine already in your project. To update that one too, run the new skill's `init` from the project, then commit:

```sh
python3 <skills folder>/stip-define/scripts/stip.py init
```

It keeps your `.stip/config.json`.

## Coming from Stip 2

Stip 2 was seven skills: `stip-bootstrap`, `stip-explore`, `stip-validate`, `stip-apply`, `stip-check`, `stip-docs` and `stip-archive`. It was archived in December 2026.

- **What you installed keeps working.** It gets no more updates. The installer leaves it in place and tells you when it finds it.
- **To install it again**, use the branch that keeps it: `npx "github:BRYANN2K/stip#stip-2" --agent claude-code`. [Its guide](https://github.com/BRYANN2K/stip/blob/stip-2/docs/installation.md) covers the extensions, the OpenCode plugin and the Claude Code mod.
- **To move on**, follow the [migration guide](migration-stip3.md). When no change is open in `.workflow/`, remove the old skills:

  ```sh
  npx skills remove stip-bootstrap stip-explore stip-validate stip-apply stip-check stip-docs stip-archive
  ```

  Add `--global` if you installed them for all your projects.

**The repository was renamed at the same time.** It was `BRYANN2K/stipulate-skills`. GitHub redirects the old address, so your links and clones keep working. The cockpit's Go path changed with it: [reinstall it](../packages/cockpit/README.md).

## Removal

```sh
npx skills remove stip-define stip-build     # add --global for a global install
```

To take Stip out of a project too, follow [Rollback](migration-stip3.md#rollback) in the migration guide.

## Troubleshooting

- **`/stip-define` does not appear.** Restart the client. Then check that the skills are in the folder it reads: `npx skills list`.
- **`Stip needs Python 3.10 or later`.** The `python3` on your PATH is older, as macOS's own is: install a newer one.
- **`Unknown option`, or an option that belongs to Stip 2.** The options above are the only ones. The others went with [Stip 2](#coming-from-stip-2).
