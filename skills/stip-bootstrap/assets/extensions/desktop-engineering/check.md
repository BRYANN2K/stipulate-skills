# desktop-engineering — check

## Review lens

Look first at whether the user's work survives a crash, and whether the UI stays responsive during the longest operation. Then look at the boundary: what web content and helpers can reach. Then confirm that the artifact users download is the one that was tested. Acceptable work runs in a development build. Good work passes as the signed, installed artifact on each target OS, from a fresh profile and from an upgraded one, and follows each OS's conventions.

## Observations that count as evidence

- The process killed during a save, leaving either the old or the new document intact.
- A relaunch after a forced quit that offers to recover unsaved work, when recovery is in scope.
- The longest operation in the change running with a responsive UI, visible progress and working cancellation.
- A test in which a renderer calls a privileged command outside the allow-list and is refused.
- The installed artifact, identified by version and hash, launching on each target OS. On macOS, `spctl --assess` accepts it and `xcrun stapler validate` finds the notarization ticket. On Windows, the signature verifies.
- The entitlements read from the signed binary (`codesign -d --entitlements -`) matching the declared list.
- An update from the previous public version that keeps settings and documents, and a tampered update package that is rejected.
- A file or link opened while the app runs, reaching the existing instance.

A development run is not evidence for packaging, signing, the sandbox or first-run behaviour, because it bypasses all four. A locally built app also skips Gatekeeper, because it lacks the quarantine flag that a download carries, so test a downloaded copy. A permission manifest shows intent, not that a window cannot call a dangerous channel.

## The failure path to exercise

The classic break: the binary compiles, but killing it mid-save leaves an unrecoverable draft. Start a save on a large document and kill the process, then relaunch and inspect the file.

The second break appears only when packaged. The development build reopens a recent file, but the signed, sandboxed build loses access after a relaunch because no security-scoped bookmark was stored. Run the installed artifact, pick a file, quit, relaunch and reopen it.

## Candidate criteria

- Killing the process at any point during a save leaves the previous or the new document intact.
- After a crash or forced quit, relaunching offers to recover unsaved work.
- During the longest operation in the change, the UI responds to input and offers progress and cancellation.
- A renderer call to a privileged command outside the allow-list is refused, as a test demonstrates.
- The signed installed artifact, identified by version and hash, launches on each target OS. The macOS build is notarized with its ticket stapled.
- The signed binary carries only the declared entitlements or capabilities, each with a recorded reason.
- Updating from the previous public version keeps settings and documents, a tampered package is rejected, and the rollback procedure has been rehearsed.
- Menus, shortcuts and file locations follow each target OS's conventions, and windows stay sharp across monitors with different scale factors.

## Limits

Some outcomes are beyond an agent alone. SmartScreen reputation builds only over real downloads. Notarization needs the team's Apple credentials. Target operating systems without a runner or machine cannot be observed, and neither can years-old user profiles or a staged rollout across the real user base. These criteria stay unverified with their reason, and a check run on one OS is not reported as cross-platform.
