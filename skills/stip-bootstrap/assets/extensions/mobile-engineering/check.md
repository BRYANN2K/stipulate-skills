# mobile-engineering — check

## Review lens

Look first at whether the user's work survives the operating system: a killed process, a lost network, a refused permission. Then look at whether each screen feels native on each platform. Then ask whether this release can be stopped if it goes wrong, and whether review will accept it. Acceptable work runs the happy path in one simulator. Good work holds up on a physical device under interruption, follows each platform's conventions, and ships with a rollout plan and its stop signals.

## Observations that count as evidence

- A run on a named physical device, recording the model, OS version and build number, with the steps followed.
- A process-death run: background the app, kill the process, relaunch, and land on the same screen with the input intact.
- A network cut mid-operation, after which the pending write survives and syncs once, without duplicates.
- A refusal of each permission, after which the rest of the app works and the feature's place explains what is missing.
- A profiling trace (Instruments, Android Studio profiler) on the evidence device, showing no main-thread stall in the changed flow.
- The oldest supported app version exercised against the new backend.
- Privacy declarations and purpose strings compared with the data the build actually collects.

A simulator or emulator run is real evidence for logic, layout and navigation, and it is reported as "simulator only". It does not show device performance, memory pressure, real radios, camera, biometrics, push delivery, or how the OS kills apps under pressure. A permission declared in the manifest does not show that the request is understandable, and a resized browser does not show that an app works.

## The failure path to exercise

The classic break: the screen works in the simulator, but after process death in the background the operation in progress is lost. Start a draft, send the app to the background, kill the process, and relaunch. Then do the same with the network cut mid-save, restore it, and check the server for duplicate writes.

## Candidate criteria

- After the process is killed in the background and the app relaunched, the user returns to the same screen with the specified input intact, on the named device.
- With the network cut mid-operation, local data stays visible and the pending write survives. It syncs exactly once when the network returns.
- Refusing the specified permission leaves the rest of the app usable, with a specific explanation and a route to settings where the feature would be.
- A trace on the evidence device shows no main-thread stall above the platform's hang threshold in the changed flow.
- The oldest supported app version keeps working against the new backend.
- The release has a staged rollout plan naming the crash and hang rates that stop it.
- Purpose strings and privacy declarations match the data the build actually collects.
- The affected screens follow each platform's navigation, text scaling and dark mode.

## Limits

Some outcomes are out of an agent's reach. The review decision exists only after submission. Crash-free and hang rates exist only once real users run the release. Devices the agent cannot reach, and push delivery that needs production credentials, cannot be observed. These criteria stay unverified with their reason, and any check that ran only in a simulator says so.
