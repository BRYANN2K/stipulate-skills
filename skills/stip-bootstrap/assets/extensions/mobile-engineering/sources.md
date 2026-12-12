# mobile-engineering — sources

Sources were accessed on 2026-12-06. Apple's documentation pages render through JavaScript; their text was read through Apple's JSON documentation endpoint. Store policies and platform thresholds change often, so check the current page before turning one into a requirement.

## Lifecycle, data and performance

- [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states) — Android Developers. What survives which event, serialization on the main thread.
- [Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first) — Android Developers. Local source of truth, write strategies, backoff.
- [Managing your app's life cycle](https://developer.apple.com/documentation/uikit/managing-your-app-s-life-cycle) — Apple. Save data when the app leaves the foreground.
- [Understanding hangs in your app](https://developer.apple.com/documentation/xcode/understanding-hangs-in-your-app) — Apple. Hang detection and its tool threshold.
- [Reducing your app's launch time](https://developer.apple.com/documentation/xcode/reducing-your-app-s-launch-time) — Apple. The launch watchdog, deferred launch work.
- [Android vitals](https://developer.android.com/topic/performance/vitals) — Android Developers. Bad-behaviour thresholds, the 28-day window, how Play counts differ from Crashlytics.

## Permissions, privacy and security

- [Request runtime permissions](https://developer.android.com/training/permissions/requesting) — Android Developers. Ask in context; a refusal becomes permanent after two denials.
- [Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission) — Android Developers. Notifications off by default from Android 13.
- [Privacy](https://developer.apple.com/design/human-interface-guidelines/privacy) — Apple Human Interface Guidelines. Request in context, purpose-string style.
- [Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files) — Apple. Declared data collection and required-reason APIs.
- [Hardcoded cryptographic secrets](https://developer.android.com/privacy-and-security/risks/hardcoded-cryptographic-secrets) — Android Developers. Extractable secrets, Keystore.
- [OWASP MASVS](https://mas.owasp.org/MASVS/) — OWASP. Mobile security verification areas, for deeper work with `security-engineering`.

## Release and updates

- [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) — Apple. Completeness, demo accounts, account deletion, purpose strings.
- [Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases) — Apple. Phased release schedule, pausing, manual downloads.
- [Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149) — Google Play Help. A halted rollout keeps updated users on the new version.
- [In-app updates](https://developer.android.com/guide/playcore/in-app-updates) — Android Developers. The immediate update flow.
- [Runtime versions](https://docs.expo.dev/eas-update/runtime-versions/) — Expo. Compatibility between over-the-air updates and native code.
- [Building Mobile Apps at Scale](https://www.mobileatscale.com/) — Gergely Orosz. Hard-to-revert mistakes, the long tail of versions, forced upgrades.

## Credit

The writing approach follows Stip's guide for agent-facing text, adapted from Matt Pocock's `writing-for-agents` skill ([mattpocock/skills](https://github.com/mattpocock/skills), MIT).

## The trade's words

- **Process death:** the system ends a backgrounded app's process, and in-memory state is lost.
- **Saved state:** small serialized UI state that the system restores after process death.
- **Single source of truth:** the local data source that the UI reads exclusively.
- **ANR / hang:** a blocked main thread, as Android and iOS respectively call it.
- **Runtime permission:** consent requested from the user at the moment of use.
- **Purpose string:** the Info.plist text explaining why the app needs an access.
- **Privacy manifest / data safety form:** Apple's and Google's declarations of collected data and sensitive API use.
- **Staged rollout / phased release:** Google Play's and the App Store's ways of shipping an update to a growing share of users, which can be halted or paused but not reversed.
- **Forced upgrade:** blocking unsupported old versions until the user updates.
- **Runtime version:** the compatibility key between an over-the-air update and the native code it needs.
