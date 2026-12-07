# desktop-engineering — docs

## Readers and their needs

- **Developers** need the process map, the preload or IPC API with what each call may do, the list of entitlements or capabilities with the reason for each, the data directories per OS, and the save and recovery strategy.
- **Support** needs the log location on each OS, where documents and settings live, what recovery offers after a crash, how to collect a crash report, and how to uninstall cleanly.
- **The release owner** needs a signing and notarization runbook, who holds the signing and updater keys and where they are backed up, the update channels and staged percentages, the rollback procedure, and the steps to take if a key is compromised.
- **Users** need release notes in their words, any new permission the app asks for and why, and where their files live if they back them up.

Keep the entitlements list next to the configuration that grants them, because a reason recorded elsewhere drifts the first time someone adds a permission.
