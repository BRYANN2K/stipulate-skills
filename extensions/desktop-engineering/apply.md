# desktop-engineering — apply

## Method

1. **Map processes and boundaries.** List the UI thread, renderers or webviews, the main or core process, helpers and IPC channels, and what each one may touch.
2. **Map user data.** Note where documents, settings, state and caches live on each OS, the save strategy, autosave and recovery, and how settings migrate between versions.
3. **Stand up the walking skeleton as a real artifact.** Produce a packaged, signed build of the change that installs and launches on one target OS through the CI path. A walking skeleton is the thinnest version that runs through every layer. Signing, entitlement and path problems then surface early rather than on release day.
4. **Write tests first at the seams.** Test the IPC handler (a renderer call outside the allow-list is refused), the save routine (a process killed mid-write leaves the old or the new file intact) and the settings migration, then make them pass.
5. **Keep the UI thread free.** Move long work to workers, and give any operation the user waits on progress and cancellation.
6. **Narrow privileges.** Grant capabilities or allow-lists per window and validate every IPC message. Set a CSP, restrict navigation and new windows, and validate URLs before opening them externally. Request only the entitlements the feature uses.
7. **Integrate with each OS.** Follow its menu and shortcut conventions, register file associations or protocols, and add single-instance handling, window-state restoration and per-monitor DPI support.
8. **Package and run the real artifact.** Sign it, notarize it, install it, then run it from a fresh profile and from a profile created by the previous version.
9. **Prove the update path.** Update from the last public version, check that a tampered package is rejected, release through a staged channel, and rehearse the rollback.

## Pitfalls, stated as practice

### Data and responsiveness

- When saving a document, go through a crash-safe path and keep the previous version until the new one is complete. Prefer SQLite or the platform's document APIs, because a hand-rolled write-then-rename is only safe when it flushes the file before the rename and the directory after it, a step that is easy to miss.
- When work may take longer than a moment, run it off the UI thread with progress and cancellation, because users conclude a frozen app is broken and kill it.
- When writing files, use each platform's designated directories, because backups, roaming profiles and cleanup tools rely on the split between data and cache.

### Boundaries and the sandbox

- When web content needs a native feature, expose a small, named function through the preload or context bridge and validate its arguments. Passing `ipcRenderer` or its callbacks through hands out privileged access.
- When loading remote content, use a sandboxed, isolated context without Node.js, with navigation restricted, because an XSS there otherwise becomes code execution on the user's machine.
- When a sandboxed macOS app must reopen a file the user picked, store a security-scoped bookmark, because access granted through an open panel does not survive a relaunch.
- When a feature needs a new entitlement or sandbox permission, write down why next to it, so that reviewers can tell a deliberate grant from leftover scaffolding.

### Conventions

- When adding shortcuts and menus, use the platform's standard ones and structure, because users bring muscle memory from every other app.
- When a window moves between displays, re-render at the scale factor the OS reports, so that it stays sharp and correctly sized.

### Shipping and updates

- When signing, use the same identity for every release, and notarize macOS builds with the hardened runtime and a secure timestamp. SmartScreen reputation follows the identity and the file hash.
- When configuring the updater, back up its signing keys and test updates from earlier versions, because a broken updater or a lost key strands every installed copy.
- When a release goes wrong, pause the staged channel and ship a fixed build under a higher version, because most updaters do not move installed copies backwards.
