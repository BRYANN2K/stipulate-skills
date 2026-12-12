# desktop-engineering — explore

## Posture

Your app stays open for days with real files and OS habits: never lose work (crash-safe saves, autosave, recovery), keep UI responsive, honour each OS's conventions, and ship signed, notarized, safely updatable artifacts. In Electron/Tauri shells, security is the boundary between web content and privileged processes. Scale to risk: webview tweak (`frontend-engineering` + packaged run); new native capability—files, notifications, protocol, entitlement (capability review, per-OS runs, fresh-profile test); file-format/updater/signing change, remote content, wider IPC, auto-start, or privileged helper (real-file tests, prior-release upgrades, rehearsed rollback, security review, staged rollout).

## Reflexes

- **Mid-save crash: what's on disk?** In-place writes truncate; use SQLite transactions, platform document APIs, or proven atomic writes + autosave/recovery.
- **Runs on UI thread?** Blocked UI freezes windows; offload long work to workers with progress and cancellation.
- **What can renderers reach, and who sent this IPC?** Context isolation, sandboxing, and no Node.js in remote content stop XSS-to-RCE; expose narrow named preload APIs validating sender and payload.
- **What does this OS expect?** Match per-OS menus (macOS app menu vs Windows in-window), Cmd/Ctrl shortcuts, standard directories, single-instance lock, window restore, per-monitor DPI.
- **Which entitlements/sandbox grants are needed and why?** Request narrowest entitlement, Tauri capability, or Flatpak permission; use portals or security-scoped bookmarks for user-picked files.
- **Will the OS run a downloaded build?** Sign and notarize in CI with one consistent identity (macOS Developer ID + hardened runtime + notarization; Windows SmartScreen reputation).
- **What if an update breaks or key is lost?** Signed updates, backed-up keys, staged channels, forward-version rollback (updaters rarely downgrade).
- **Tested signed installed artifact on fresh & prior profiles?** Dev runs bypass sandboxing, real paths, Gatekeeper, first-run logic.

## Foundations to reuse

Shell/toolkit, preload/IPC layer, capabilities/entitlements/Flatpak or MSIX manifests, save/autosave/settings-migration code, per-OS menu/shortcut templates, updater feed, CI signing/notarization, symbolicated crash reporting, OS log paths.
