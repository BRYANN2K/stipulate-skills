# Contributing

The core owns the lifecycle; domain practices remain extensions. Changes must preserve user intent, scoped commits, and the distinction between reported evidence and actual observations.

The canonical engine is `scripts/workflow.py`; the Stip 3 preview engine is `scripts/stip.py`, packaged into `stip-define` and `stip-build`. Copies inside each skill support independent installation; do not edit them directly. The bootstrap helpers are canonical in `scripts/setup_stip.py`, `scripts/install_extensions.py` and `scripts/scan_project.py`; the domain catalog is canonical in `extensions/`. Do not edit generated resources in `skills/stip-bootstrap/assets/extensions/`. After changing the engine, helpers, or catalog:

```sh
python3 scripts/build_skills.py
python3 scripts/validate_skills.py
python3 scripts/validate_extensions.py
python3 -m unittest discover -s tests -v
```

`build_skills.py` also refreshes the engine this repository runs its own builds with: when the repository has a `.stip/` folder, it copies `scripts/stip.py` and `scripts/stip_tui.py` to `.stip/`. `python3 scripts/build_skills.py --check`, which `bash scripts/check.sh` runs, fails and names the file when either copy differs from `scripts/`. Do not edit `.stip/stip.py` or `.stip/stip_tui.py` directly: the next run overwrites them. Projects that use Stip are not affected; they install the engine with `stip.py init`.

Test relevant behavior, failure paths, and preservation of existing work. Skill descriptions should select a specific task. Avoid testing exact wording unless a format requirement makes it necessary. The seven `stip-*` skills are the public interface; changes to that set must document compatibility and migration.

Keep repository documentation, skill instructions, extension references, and human-readable JSON descriptions in English. Use **Stip** for the product, `stip-*` for public skills, and `.workflow/` for project state. Preserve internal compatibility identifiers and the technical term "specification" where appropriate. Match documentation examples to actual CLI arguments and distinguish verified behavior from planned work.

Do not add a domain to the core. Provide isolated fixtures without private data or real services. Schema changes must explain compatibility and migration. Preserve licenses for reused resources.

The GitHub npx entrypoint is `bin/install.mjs`, declared in `package.json`. It copies packages through skills CLI 1.5.25 and installs explicit OpenCode commands. Test the packed artifact in an isolated project before changing this installation path. No npm lifecycle hook performs installation.

The native OpenCode plugin lives in `packages/opencode/`. Its root `index.ts`, `tui.tsx` and `rpc.ts` are required by OpenCode's local plugin discovery. Use Node.js 22.20+ for its development and installation tools:

```sh
npm ci --ignore-scripts --prefix packages/opencode
npm run typecheck --prefix packages/opencode
node --test packages/opencode/tests/*.test.mjs tests/*.mjs
```

Keep the dependency lockfile and the bundled offline workflow engine in sync. Native host qualification uses an isolated CLI project and includes visual inspection of the sidebar/settings. Unit tests with a fake host do not establish that the native host integration works.
