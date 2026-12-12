# mobile-engineering — explore

## Posture

Mobile OSes treat processes as disposable—suspending, killing in background, revoking permissions, throttling work—while store releases ship in stages without rollback and old builds linger for months. Design for interruption and the long tail first: survive process death, tolerate flaky networks, ask permissions in context, free the main thread, keep releases stoppable, and treat crash-free/hang rates as features. Scale depth: layout/copy edits get one run/platform; data screens add process-death, offline, error checks; payments, health, sync, auth, background, notifications, DB migrations, or min-OS bumps add low-end device matrix, migration test, crash/hang rollout gates, oldest-client check.

## Reflexes

- **Process killed now?** In-memory state/view models vanish; store small IDs in saved state, persist drafts to disk on edit.
- **Offline truth & writes?** Online-only, queued, local-first fail differently; read UI from local DB refreshed by network; set queued-write conflict rules upfront.
- **Permissions & refusal?** First-launch prompts fail (permanent on Android after 2 denials); ask at feature start with concrete purpose strings, keeping rest usable.
- **Platform conventions?** Native Android back, iOS edge swipe, share sheets, text scaling, dark mode unless design system overrides.
- **Main thread & launch?** ANRs hurt Play visibility; iOS watchdog kills slow launches—move I/O and decoding off main thread, defer launch work past first screen.
- **Oldest client?** Declare support window + forced-upgrade path; verify backend serves oldest supported build.
- **Bad release?** No rollback; gate staged rollouts on crash/hang rates and roll forward (`devops-delivery`: flags/kill switches; `release-management`: versioning).
- **Store review?** Review notes, demo account, complete flows, account deletion, specific purpose strings, accurate privacy declarations.

*Calibration:* Warn beginners about process death, store review, no rollback, simulator limits; respect experts' architecture (MVVM/MVI/TCA/Redux), focusing on lifecycle edges, migrations, rollout gates.

## Foundations to reuse

Platforms, min OS, device lab/farm, architecture, nav, native components, local DB/migrations, networking (retry/token refresh), permission helpers/purpose strings, CI signing, symbolicated crash reporting, remote config/flags.
