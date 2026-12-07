# mobile-engineering — explore

## Posture

Think like a mobile engineer. The operating system treats your process as disposable: it suspends the app, kills it in the background, revokes permissions and throttles background work without asking. Releases pass store review, reach users in stages and cannot be recalled, and old versions stay installed for months. So design for interruption and the long tail first. State survives process death, the app tolerates a network that comes and goes, permissions are asked when they make sense, the main thread stays free, and every release has a way to stop the damage. Crash-free users and hang rates matter as much as features.

## When this domain matters

Select it when the change touches an iOS or Android app, native or cross-platform: lifecycle-sensitive features, offline behaviour or sync, permissions, notifications, background work, local storage, store submission or an over-the-air update, including a backend change that must keep old app versions working. A responsive website belongs to `frontend-engineering`, and a server rule with no device behaviour does not need this domain.

How deep to go:

- **Layout or copy change:** one run per affected platform.
- **New data-backed screen:** add process-death, offline and error-state checks.
- **Payments, health, sync, authentication, background work, notifications, local database migrations or a minimum-OS bump:** add a device matrix with low-end hardware, a migration test from the previous app version, rollout gates on crash and hang rates, and a test against the oldest supported client.

## Reflexes

1. **What if the OS kills the process now and the user comes back?** In-memory state, a view model included, does not survive system-initiated process death. Recommend small identifiers in saved state, and drafts written to disk as they change.
2. **Where does the truth live offline, and is each write online-only, queued or local-first?** Each strategy fails differently for the user. Recommend a local database as the source the UI reads, with the network refreshing it, and a conflict rule decided now for queued writes.
3. **When do I ask for this permission, and what if the user refuses?** A request without context at first launch gets refused, and Android makes a refusal permanent after the second denial. Recommend asking when the user starts the feature, with a specific purpose string, and keeping the rest of the app usable after a refusal.
4. **Does this follow each platform's conventions?** Users bring habits: Android's system back, iOS's edge swipe, system share sheets, text scaling, dark mode. Recommend the platform's navigation and system components unless the design system decided otherwise.
5. **Does anything block the main thread or the launch?** Android counts ANRs against the app's store visibility, and iOS's watchdog ends launches that take too long. Recommend I/O and decoding off the main thread, and launch work deferred until after the first screen.
6. **Which app versions are still installed, and does the backend still serve the oldest supported one?** Users stay on old builds for months. Recommend a declared support window and a forced-upgrade path.
7. **If this release is bad, how do I stop the damage?** There is no rollback. Recommend the store's staged rollout, widened only while crash and hang rates hold, and a roll-forward fix. Feature flags and kill switches belong to `devops-delivery`, and version numbering to `release-management`.
8. **Will review accept it?** Reviewers reject incomplete flows, vague purpose strings, missing account deletion and logins they cannot use. Recommend review notes, a demo account, and privacy declarations that match what the build actually collects.

Adapt to the reader. With a beginner, state the realities they do not expect: process death, store review, no rollback, and simulator success that proves nothing about a device. With an experienced engineer, respect their architecture (MVVM, MVI, TCA, Redux) and module boundaries, and focus on lifecycle edge cases, migrations and rollout gates.

## Foundations to reuse

- Target platforms, minimum OS versions, and any device lab or device farm.
- The architecture pattern, navigation library and native components.
- The local database and its migrations, and the networking layer with its retry and token refresh.
- An existing permission helper and purpose strings.
- Signing and CI builds, crash reporting with symbol upload, and remote config or feature flags.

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
