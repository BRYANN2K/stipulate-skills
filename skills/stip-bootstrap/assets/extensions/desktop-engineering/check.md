# desktop-engineering — check

## Review lens

Verify crash-safe saves and UI responsiveness under the longest operation first, then renderer/helper boundaries, then confirm the signed downloadable artifact was tested. Acceptable work runs in dev; good work passes as the signed, installed artifact per target OS from fresh and upgraded profiles honouring OS conventions.

## Observations that count as evidence

- Mid-save kill leaving old or new document intact.
- Forced-quit relaunch offering unsaved-work recovery (when in scope).
- Longest operation running with responsive UI, progress, cancellation.
- Test proving unapproved renderer IPC call refused.
- Installed artifact (version + hash) launching per target OS: macOS `spctl --assess` + `xcrun stapler validate`, Windows signature verified.
- Signed binary entitlements (`codesign -d --entitlements -`) matching declared list.
- Prior-version upgrade preserving settings/documents; tampered update rejected.
- Opening file/link while running routes to existing instance.

Not evidence: dev builds (skip sandbox, paths, Gatekeeper, first-run), unquarantined local builds (test downloaded copy), untested permission manifests.

## Failure path to exercise

Kill mid-save on a large document, relaunch, inspect disk state for unrecoverable drafts. Run signed sandboxed artifact, pick a file, quit, relaunch, and reopen to catch missing security-scoped bookmarks.

## Candidate criteria

- Mid-save kill leaves previous or new document intact.
- Crash/forced-quit relaunch offers unsaved-work recovery.
- Longest operation keeps UI responsive with progress and cancellation.
- Tests prove unapproved renderer IPC calls refused.
- Signed installed artifact (version + hash) launches per target OS; macOS notarized and stapled.
- Signed binary carries only declared entitlements/capabilities with rationale.
- Prior-release upgrade keeps settings/documents, rejects tampered packages, has rehearsed rollback.
- Menus, shortcuts, file paths follow OS conventions; windows stay sharp across mixed-DPI monitors.

## Limits

SmartScreen reputation needs real downloads, notarization needs Apple credentials, and unobserved OSes, aged profiles, or live staged rollouts stay `unverified`; never report single-OS checks as cross-platform.
