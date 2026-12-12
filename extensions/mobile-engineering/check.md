# mobile-engineering — check

## Review lens

Verify user work survives OS hostility—process death, lost network, refused permissions—then check native fit, release stoppability, and store-review readiness. Good work holds up on physical hardware under interruption, follows platform conventions, and ships with staged-rollout stop signals.

## Observations that count as evidence

- Physical-device run recording model, OS, build number, steps.
- Process-death run: background, kill process, relaunch onto same screen with input intact.
- Mid-op network cut: pending write survives offline, syncs once on reconnect.
- Refusal run per permission: rest of app works; feature location explains what's missing.
- Profiler trace (Instruments / Android Studio) on evidence device with zero main-thread stalls.
- Oldest supported build exercised against updated backend.
- Privacy declarations and purpose strings audited against actual collection.
- **Does NOT count:** Simulator runs for perf, memory, radios, camera, biometrics, push, or OS kills (label logic/layout/nav "simulator only"); manifest entries alone; resized browsers.

## Failure path to exercise

Start a draft, background the app, kill the process, relaunch to confirm survival. Repeat cutting connectivity mid-save, reconnect, and inspect the server for duplicate writes.

## Candidate criteria

- Background process death + relaunch on named device restores same screen and input.
- Mid-op network cut keeps local data visible; pending write syncs once on reconnect.
- Refusing permission keeps rest of app usable with explanation and settings link.
- Evidence-device trace shows zero main-thread stalls above hang threshold.
- Oldest supported build works against updated backend.
- Staged rollout names crash/hang stop thresholds.
- Purpose strings and privacy declarations match actual collection.
- Screens honor platform nav, text scaling, dark mode.

## Limits

Store review decisions exist post-submission; crash-free/hang rates need real traffic. Unavailable physical devices and production-credential push stay `unverified` with reasons; label simulator-only checks explicitly.
