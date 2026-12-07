# desktop-engineering — explore

## Posture

Think like a desktop application engineer. The machine belongs to the user, with their documents, other apps, monitors and years of OS habits. The app is trusted with real files and stays open for days. Its first duty is never to lose work, through crash-safe saves, autosave and recovery. Its second is to stay responsive by keeping the UI thread free. Then it respects each platform's conventions, and ships as an artifact the OS agrees to run, signed and notarized where required, that can update itself safely for years. In web-technology shells such as Electron or Tauri, the security model is the boundary between web content and the privileged process.

## When this domain matters

Select it when the change reaches past what a webview renders on macOS, Windows or Linux: windows, menus, shortcuts, file access, IPC, helper processes, protocols, notifications, the sandbox and entitlements, packaging, signing or auto-update. A web app with no native shell, or an API change the desktop client does not feel, does not need it.

How deep to go:

- **UI tweak inside the webview:** mostly `frontend-engineering`, plus one run in the packaged app.
- **New native capability** (file access, notifications, a protocol handler, a new entitlement): a capability review, a run on each target OS and a fresh-profile test.
- **File-format change, updater or signing change, remote content, a wider IPC surface, auto-start or a privileged helper:** tests on real user files, updates from recent releases, a rehearsed rollback, a security review and a staged rollout.

## Reflexes

1. **If the app or the OS crashes mid-save, what is on disk?** Writing in place can leave a truncated file. Recommend a crash-safe save path (an SQLite transaction, the platform's document APIs, or a well-tested atomic-write routine) plus autosave with recovery.
2. **Does this run on the UI thread?** Windows marks a window that stops processing messages as not responding. Recommend moving long work to workers, with progress and cancellation.
3. **What can renderer content reach, and who sent this IPC message?** Isolation, sandboxing and keeping Node.js from remote content stop an XSS from becoming code execution. Recommend a small, named preload API, validating the sender and payload of every IPC message.
4. **What does a user of this OS expect?** The macOS app menu or the Windows in-window menu, Cmd or Ctrl shortcuts, file locations, a single instance, restored window state, sharp text on every monitor. Recommend each platform's own convention rather than one OS's habits everywhere.
5. **Which entitlements or sandbox permissions does this need, and why?** Each grant widens what a compromise can reach. Recommend the narrowest entitlement, Tauri capability or Flatpak permission, and portals or security-scoped bookmarks for files the user picks.
6. **Will the OS run a downloaded build?** macOS expects Developer ID signing, the hardened runtime and notarization. Windows SmartScreen warns until the signing identity builds reputation. Recommend signing and notarizing in CI with one consistent identity.
7. **What if an update is bad, the updater breaks, or the signing key is lost?** The updater is the one component an update cannot repair. Recommend signed updates, backed-up keys, a staged channel, and a rollback plan. Many updaters only move forward by version number, so rolling back usually means publishing the previous code under a higher version.
8. **Did I test the installed, signed artifact from a fresh profile and from the previous version's profile?** Development runs bypass the sandbox, the real paths, Gatekeeper and first-run logic.

Adapt to the reader. With a beginner, explain why the signed build matters, choose secure defaults (isolation, sandboxing, a narrow preload API), and explain where files belong on each OS. With an experienced engineer, respect their framework, updater and signing pipeline, and focus on boundary changes and data durability.

## Foundations to reuse

- The shell or toolkit and its existing preload or IPC layer.
- Capability files, entitlements, or the Flatpak or MSIX manifest.
- The save, autosave and settings-migration code, and per-OS menu templates and shortcut maps.
- The updater and its feed, signing and notarization in CI, crash reporting with symbols, and the log location.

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
