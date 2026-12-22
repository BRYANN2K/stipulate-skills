---
doc_type: guide
id: DOC-INSTALLATION
status: accepted
owner: stip-core
updated: 2026-12-22
---

# Installation

The GitHub launcher installs the complete Stip package for OpenCode v2: seven skills, 32 bundled domain extensions, seven lifecycle commands, and the native plugin. The plugin adds the workflow sidebar, worker tracking, and `/stip-settings` without adding an eighth lifecycle skill.

## Requirements

- Python 3.10+ and Git for the workflow.
- Node.js 22.20+/npm for the npx installer, including skill-only installation: the pinned skills CLI requires this version. The standalone Python installer does not need Node.js.
- OpenCode v2 for the native plugin. The package pins its plugin API dependency to `0.0.0-beta-19296`; later beta API compatibility must be checked when updating.
- Your existing provider and model configuration. Installation does not connect providers or change permissions.

## One command

Run from the target repository:

```sh
npx "github:BRYANN2K/stip#stip-2"
```

For all projects:

```sh
npx "github:BRYANN2K/stip#stip-2" --global
```

To install the skills for several clients in the same run:

```sh
npx "github:BRYANN2K/stip#stip-2" --agent opencode codex claude-code
```

`--yes` selects unattended skills installation. `--dry-run` validates destinations and prints the intended changes without creating files or downloading dependencies. `--no-opencode-plugin` installs only skills and commands; use it for an OpenCode client that does not support the v2 plugin API. Selecting only Codex or Claude Code does not install the OpenCode plugin.

`--preview` also installs the two [Stip 3 preview](stip3.md) skills, `stip-define` and `stip-build`. Without it, the launcher installs the seven core skills only.

For a reproducible revision, replace the repository suffix with a tag or full commit:

```sh
npx github:BRYANN2K/stip#<revision>
```

## What each client gets

| `--agent` | What the launcher installs |
| --- | --- |
| `opencode` (the default) | The skills, seven `/stip-*` command files and the native plugin: workflow sidebar, native worker tracking and `/stip-settings`. `--no-opencode-plugin` skips the plugin. |
| `codex` | The skills only. Grok Build discovers this project-local installation too. |
| `claude-code` | The skills, then the optional `stipulate` mod. The launcher runs `claude plugin install stipulate --marketplace BRYANN2K/stip#stip-2 --scope project`, or `--scope user` with `--global`. |

For Claude Code, `--dry-run` prints the exact mod command without running it. If the `claude` CLI is not on the PATH, the launcher prints this line instead; type it at the prompt of a Claude Code terminal session:

```text
/plugin install stipulate --marketplace BRYANN2K/stip#stip-2
```

The launcher has no flag to skip the mod for `claude-code`. Use the skill-only command below if you want the skills alone. Mod scopes, the desktop app and updates are covered in the [Claude Code mod guide](claude-code-plugin.md#install).

## Skill-only installation

The standard skills CLI installs the seven skills without Stip's command wrappers, OpenCode plugin or Claude Code mod:

```sh
npx skills add "BRYANN2K/stip#stip-2" --skill stip-bootstrap stip-explore stip-validate stip-apply stip-check stip-docs stip-archive --agent codex
```

Replace `codex` with `claude-code` or `opencode`, or list several IDs. `--skill '*'` also installs the Stip 3 preview skills. To install only those, run `--skill stip-define stip-build`. The 32 domain extensions travel inside `stip-bootstrap`; bootstrap makes them available in the project, and each change selects its own during explore. This command still needs Node.js. Without Node.js, use the Python installer from a clone, described in the [getting started guide](getting-started.md#3-alternative-install-without-nodejs). For per-client checks, see [client setup](clients.md).

## What is installed

| Resource | Project scope | Global scope |
| --- | --- | --- |
| Skills and bundled extensions | Client paths selected by skills CLI | Client user paths selected by skills CLI |
| OpenCode commands | `.opencode/commands/` | `<OpenCode config>/commands/` |
| Native plugin package and dependencies | `.opencode/plugins/stipulate/` | `<OpenCode config>/plugins/stipulate/` |

For global commands and the plugin, `OPENCODE_CONFIG_DIR` takes precedence over `$XDG_CONFIG_HOME/opencode/`, with `~/.config/opencode/` as the default. Hosts such as Orca set `OPENCODE_CONFIG_DIR` for their own OpenCode sessions: run the global installer from that host's shell terminal so it targets the same directory. Installing from an ordinary terminal can otherwise leave the host's plugin and commands absent. Project-local installation remains local even when the host sets this variable. Skill locations are selected separately by skills CLI.

The plugin is copied out of npm's temporary download directory and includes its own locked dependencies.

OpenCode v2 discovers immediate package directories under `plugins/`; the package carries root `index.ts`, `tui.tsx`, and `rpc.ts` entrypoints for the local-directory resolver, alongside its npm package exports. These root entries are required by the beta-19296 local-directory resolver; the `src/` files and package exports alone are insufficient. The TUI entrypoint loads the terminal UI. Stip therefore leaves `opencode.json`, `opencode.jsonc`, and `cli.json` unchanged, including comments and other plugins. Existing OpenCode rules that disable plugins still apply.

Dependencies are prepared outside the discovered `plugins/` directory with `npm ci --omit=dev --ignore-scripts`. The prepared directory is activated only after installation succeeds. No npm lifecycle hook runs the Stip installer.

## Start using it

1. Run `/restart` in an existing OpenCode session. Restart the CLI if the TUI contribution has not loaded.
2. Invoke `/stip-bootstrap` to adopt the repository. Installing the package does not bootstrap every project automatically.
3. Open `/stip-settings` to choose role models and concurrency. Unset model assignments inherit the coordinator model. Effort and Fast are available only when the chosen model exposes a compatible variant.
4. Use `/stip-explore` to discuss a change with the coordinator and its relevant domain extensions.
5. Review the spec and execution plan before approval and apply.

Native worker configuration for Codex and Claude Code is described in [native agent configuration](native-agents.md). Those clients use their own file formats; the OpenCode plugin does not launch either client as a worker runtime.

## OpenCode plugin at a glance

In OpenCode v2, explore with the main agent, then agree on an execution plan alongside the spec during validation. The coordinator delegates bounded tasks to native subagents, reviews their contributions, and takes the change through check, docs and archive.

The **STIPULATE** panel appears after the MCP section of the sidebar. It shows the selected change, its seven stages, its extensions and its tracked workers. Click a stage to read its document. Click the change name to switch between active and archived changes. Returned work stays pending until the coordinator accepts it; completion alone does not pass the check.

| Workflow sidebar | Change selector |
| --- | --- |
| <img src="../assets/screenshots/opencode-sidebar.png" alt="Stipulate sidebar showing Bootstrap and Explore complete, Validate awaiting approval, two selected extensions, and no tracked workers yet." width="280"> | <img src="../assets/screenshots/opencode-change-picker.png" alt="Change selector listing active documented and draft changes, followed by an archived change." width="440"> |

`/stip-settings` sets a default worker profile or a model per role: backend, frontend, API, security, verification, documentation and others. **Inherit** uses the coordinator's model. The picker lists the models of your OpenCode configuration, and effort and Fast follow what the selected model supports. Phase overrides give a role other settings during implementation or review. Save shared choices at project scope, or keep personal overrides local.

| Worker settings | Model selector |
| --- | --- |
| <img src="../assets/screenshots/opencode-settings.png" alt="Stipulate project settings with inherited specialist profiles, phase overrides, concurrent worker settings, and configuration scope." width="360"> | <img src="../assets/screenshots/opencode-model-picker.png" alt="Backend model selector offering inheritance from the coordinator and models from configured OpenCode providers." width="360"> |

The screenshots show one user's configuration, so your model list and concurrency value can differ. Installing the plugin downloads locked JavaScript dependencies, and native worker calls use the providers configured in OpenCode. The integration was exercised in an isolated terminal project through archive, including native subagents, model and effort settings and visual UI checks; see the [qualification report](verification.md). The [OpenCode interface guide](opencode-plugin-ui.md) details the panel, `/stip-status` and the settings flow.

## Private CLI runs

For an isolated terminal run, OpenCode supports a private backend through `opencode2 run --standalone`. When using this one-shot mode, ask the coordinator to pass `background: false` to each `stip_delegate` call. This forwards the native subagent tool's foreground option and waits for the child result before the coordinator continues.

Background delegation is the default for an ongoing OpenCode session. A private one-shot backend can stop when its parent command exits, so a background dispatch response alone is not evidence that its worker completed. Keep the session alive or use foreground delegation, then inspect and accept the returned contribution before advancing the workflow.

The installer changes the machine and scope where it runs. It does not deploy the server plugin to a remote OpenCode host. The OpenCode integration always uses native OpenCode child sessions; it does not start Codex or Claude Code processes.

## Updates and local customization

**Renamed in December 2026.** The repository was `BRYANN2K/stipulate-skills`. GitHub redirects the old address, so your links, your clones and what you installed keep working; new installs use `BRYANN2K/stip`. The cockpit's Go path changed with it: [reinstall it](../packages/cockpit/README.md) with the new one.

Rerun the same launcher to update the installed package. Managed plugin files carry hashes in `.stipulate-install.json`. Modified, extra, unowned, or symlinked plugin files block replacement so that local work is preserved. Resolve a reported collision by saving your changes separately or choosing another installation scope; the installer has no force-overwrite mode.

The plugin stage preserves the active installation if dependency preparation fails. The entire launcher is not a transaction across the external skills CLI, command helper, and plugin installer: skills or commands may already have been installed when a later step fails. Resolve the reported error and rerun the command.

Changing plugin settings does not change an already dispatched worker's model. Project workflow data remains in `.workflow/`, independently of the installed plugin package. See the [orchestration contract](orchestration-contract.md) for approval and migration rules.

## Removal

Close OpenCode or stop using the plugin before removing it. Delete the managed `stipulate` directory under the installation scope's `plugins/` directory to remove the native plugin and its dependencies. This leaves skills, command wrappers, and `.workflow/` records available.

To remove the complete OpenCode integration, also remove the seven `stip-*.md` command files and the seven installed `stip-*` skill directories in that scope, after preserving any customizations. Do not remove other plugins or shared workflow records.

## Troubleshooting

- **Commands missing:** run `/restart` and check whether project command files override global commands.
- **Commands exist but no sidebar/settings:** confirm OpenCode v2, restart the CLI, and inspect its plugin diagnostics. A configured plugin-disable rule may prevent loading.
- **Unsupported model option:** select a model variant exposed by the current OpenCode catalog; effort and Fast are not universal model options.
- **Update blocked:** the installer names the conflicting command or plugin file. Preserve the customization before retrying.
- **Registry or dependency failure:** the active plugin remains available; check network access and the required Node version, then retry.

References: [OpenCode v2 plugin discovery](https://opencode.ai/v2/docs/plugins/), [CLI plugin exports](https://opencode.ai/v2/docs/build/plugins/cli/).
