# desktop-engineering — apply

## Method

1. **Map processes & boundaries:** UI thread, renderers/webviews, main/core process, helpers, IPC channels, permissions.
2. **Map user data:** per-OS paths (documents, settings, state, caches), save/autosave/recovery, settings migration.
3. **Walking skeleton as real artifact:** build, sign, install, launch via CI on one target OS so signing, entitlement, and path breaks surface early.
4. **Test seams first:** assert IPC allow-lists refuse unapproved calls, mid-write kills preserve old/new files intact, settings migrate cleanly.
5. **Keep UI thread free:** move long work to workers with progress and cancellation.
6. **Narrow privileges:** per-window capabilities/allow-lists, validate IPC sender/payload, set CSP, restrict navigation/new windows, validate external URLs, request only used entitlements.
7. **Integrate per OS:** native menus/shortcuts, file associations/protocols, single-instance lock, window-state restore, per-monitor DPI.
8. **Run real artifact:** sign, notarize, install, test from fresh and prior-version profiles.
9. **Prove updates:** upgrade from last public release, verify tampered packages fail, ship staged channel, rehearse rollback.

Beginners: explain why signed builds matter, pick secure defaults (isolation, sandboxing, narrow preload API), clarify OS paths; experienced engineers: keep framework, updater, signing pipeline, focusing on boundaries and durability.

## Pitfalls

- Don't hand-roll write-then-rename without flushing file and directory; prefer SQLite or platform document APIs.
- Don't block UI thread; users kill frozen apps.
- Don't mix data and cache paths; use OS-designated directories.
- Don't expose `ipcRenderer` or raw callbacks; use narrow named context-bridge functions validating args.
- Don't give remote content Node.js or open navigation; isolate/sandbox against XSS-to-RCE.
- Don't assume open-panel access survives relaunch on sandboxed macOS; store security-scoped bookmarks.
- Don't add entitlements/permissions without inline rationale.
- Don't force one OS's shortcuts, menus, or DPI onto another; re-render per display scale.
- Don't rotate signing identities or skip macOS hardened runtime/notarization/timestamps (SmartScreen tracks identity + hash).
- Don't skip updater key backups or prior-version upgrade tests; broken updaters strand users.
- Don't expect downgrades; pause staged channels, ship previous/fixed code under a higher version.
