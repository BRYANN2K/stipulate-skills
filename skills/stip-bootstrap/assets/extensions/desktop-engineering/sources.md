# desktop-engineering — sources

Sources were accessed on 2026-12-06, and the sandbox, entitlement and update-rollout sources on 2026-12-07. Apple's documentation pages render through JavaScript; their text was read through Apple's JSON documentation endpoint.

## Web-technology shells

- [Security](https://www.electronjs.org/docs/latest/tutorial/security) — Electron. Isolation, sandboxing, no Node.js for remote content, IPC sender validation, CSP, navigation limits.
- [Inter-Process Communication](https://www.electronjs.org/docs/latest/tutorial/ipc) — Electron. Narrow per-feature APIs, `invoke` and `handle`, leaking `ipcRenderer`.
- [Performance](https://www.electronjs.org/docs/latest/tutorial/performance) — Electron. Keeping the main process unblocked, deferred loading.
- [Updating Applications](https://www.electronjs.org/docs/latest/tutorial/updates) — Electron. Update mechanisms, packaged-only updates, error handling.
- [app](https://www.electronjs.org/docs/latest/api/app) — Electron. Single-instance lock, `open-file` and `open-url`.
- [Security](https://v2.tauri.app/security/) and [Updater](https://v2.tauri.app/plugin/updater/) — Tauri. Trust boundary, capabilities, mandatory update signatures, consequences of a lost key.

## Platform integration

- [Notarizing macOS software before distribution](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution) — Apple. Developer ID, hardened runtime, secure timestamp, stapling.
- [App Sandbox](https://developer.apple.com/documentation/security/app-sandbox) — Apple. Containing damage through access requested by entitlements.
- [Entitlements](https://developer.apple.com/documentation/bundleresources/entitlements) — Apple. Rights embedded in the code signature.
- [Accessing files from the macOS App Sandbox](https://developer.apple.com/documentation/security/accessing-files-from-the-macos-app-sandbox) — Apple. Open panels, security-scoped bookmarks.
- [Keyboards](https://developer.apple.com/design/human-interface-guidelines/keyboards) — Apple Human Interface Guidelines. Standard shortcuts keep their meaning.
- [Preventing Hangs in Windows Applications](https://learn.microsoft.com/en-us/windows/win32/win7appqual/preventing-hangs-in-windows-applications) — Microsoft. Hang detection, ghost windows, UI-thread rules, cancellation.
- [SmartScreen reputation](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation) — Microsoft. Reputation from identity and file hash.
- [High DPI desktop application development on Windows](https://learn.microsoft.com/en-us/windows/win32/hidpi/high-dpi-desktop-application-development-on-windows) — Microsoft. DPI awareness modes, Per-Monitor V2.
- [Sandbox Permissions](https://docs.flatpak.org/en/latest/sandbox-permissions.html) — Flatpak. Minimal permissions, portals over static filesystem access.
- [XDG Base Directory Specification](https://specifications.freedesktop.org/basedir/latest/) — freedesktop.org. Config, data, state and cache locations.

## Data durability and updates

- [Files are hard](https://danluu.com/file-consistency/) — Dan Luu. The hard parts of crash consistency and the limits of rename-based saves.
- [SQLite as an Application File Format](https://www.sqlite.org/appfileformat.html) — SQLite (an interested party). Atomic, crash-resistant application files.
- [Publishing an update](https://sparkle-project.org/documentation/publishing/) — Sparkle. Signed updates, phased group rollouts, critical updates.

## Credit

The writing approach follows Stip's guide for agent-facing text, adapted from Matt Pocock's `writing-for-agents` skill ([mattpocock/skills](https://github.com/mattpocock/skills), MIT).

## The trade's words

- **Main process / renderer:** the privileged process versus the processes that host web content.
- **Context isolation / preload:** separate JavaScript worlds for the page and the preload script, which exposes a narrow API through the context bridge.
- **Capability:** Tauri's per-window grant of permissions and scopes.
- **Entitlement / App Sandbox:** a signed declaration of what a macOS app may access, enforced by the sandbox.
- **Code signing / notarization:** proof of the publisher's identity, plus Apple's automated malware check on a hardened-runtime build.
- **SmartScreen reputation:** Windows trust built from the signing identity and the file hash.
- **Crash consistency:** the state on disk survives a crash at any moment.
- **Per-monitor DPI awareness:** rendering at each display's own scale factor.
- **XDG base directories:** the Linux locations for config, data, state and cache.
- **Security-scoped bookmark:** persisted file access for a sandboxed macOS app.
