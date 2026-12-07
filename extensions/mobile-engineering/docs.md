# mobile-engineering — docs

## Readers and their needs

- **Developers** need the lifecycle map (what survives rotation, backgrounding, process death and an update), the data strategy and conflict rule, the permission moments, and how to reproduce process death and offline runs locally.
- **QA** needs the device matrix, which checks ran on a physical device and which only in a simulator, and the test accounts.
- **The release owner** needs a release runbook: signing, review notes and the demo account, the staged rollout steps, the crash and hang rates that stop it, how to halt it, and how a forced upgrade is triggered.
- **The backend team** needs the supported-version policy and the compatibility window it implies.
- **Support** needs to know how to find a user's app version, what each refused permission looks like to the user, and the minimum supported version.
- **Whoever owns the store listings** needs the privacy manifest and data safety answers kept in step with what the code collects, because a mismatch fails review or misleads users.

Release notes for users describe what changed in their words, and mention any new permission request and why it exists.
