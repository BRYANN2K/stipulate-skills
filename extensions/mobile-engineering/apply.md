# mobile-engineering — apply

## Method

1. **Pin the matrix.** List platforms, minimum OS versions and evidence devices, with a low-end Android device when Android is in scope. Note which checks will run on a physical device and which only in a simulator or emulator.
2. **Stand up the walking skeleton on a device.** A signed build that installs on a real phone and opens the new screen with real or fixture data, through the CI path if there is one. A walking skeleton is the thinnest version that runs through every layer. Signing, provisioning and capability problems then surface on the first day rather than the last.
3. **Map lifecycle-sensitive state.** Decide what survives rotation, backgrounding, process death and an app update. Transient UI stays in the view model, identifiers go to saved state, and user data goes to disk.
4. **Choose the data strategy, test first at the repository seam.** Pick the local source of truth, the write strategy, backoff on connectivity errors and the conflict rule. Write the sync test before the code: queue a write, cut the network, restore it, and expect exactly one server write.
5. **Design the permission moments.** Choose the trigger, the rationale and the path after a refusal, then write the purpose strings.
6. **Follow each platform's conventions.** Use system back and navigation, text scaling, safe areas, dark mode, and the system share sheet and pickers.
7. **Keep the main thread free.** Move I/O, decoding and database work off it, and defer launch work.
8. **Verify on a device under stress.** Switch to airplane mode mid-operation. Kill the app from the background and resume: stop it from Xcode while backgrounded, or use `adb shell am kill` or the "Don't keep activities" developer option on Android. Deny each permission, use the largest text size and a slow network.
9. **Prepare the release.** Sign in CI, update the privacy manifest or data safety form, write review notes with a demo account, upload symbols, and plan the staged rollout with its stop signals.

## Pitfalls, stated as practice

### Lifecycle and data

- When the user types or edits, persist the draft as it changes, because termination callbacks are not guaranteed. Apple advises saving data when the app leaves the foreground.
- When restoring UI after process death, keep only small values such as identifiers in saved state, because it is serialized on the main thread and large objects drop frames.
- When a screen shows remote data, read it from the local store and let the network refresh it, so that the screen appears instantly offline and stays consistent.
- When a request fails, retry connectivity errors with backoff and stop on authorization errors, because retrying a 401 only spends battery and data.

### Permissions and platform

- When a feature needs access, ask as the user starts it, and keep the rest of the app usable after a refusal, with a route to settings.
- When asking for notifications, wait for a moment of clear value, because they are off by default for new installs on Android 13 and later.
- When writing a purpose string, name the concrete reason in an active sentence, because Apple's guidelines and its reviewers reject vague ones.

### Security and release

- When the app needs a secret, keep it on the server and keep user credentials in Keychain or Keystore, because anything in the binary can be extracted.
- When changing the API, version it and keep a forced-upgrade path: Play's immediate in-app update, and a server-driven minimum version on iOS.
- When a rollout starts, widen it only after watching crash and hang rates, because halting it does not revert users who already updated.
- When shipping an over-the-air update, bump the runtime version whenever native code changed, because an update that calls missing native code crashes.
- When setting up signing, keep the credentials in a team-owned secret store and sign in CI, so that no single laptop or person can block a release.
