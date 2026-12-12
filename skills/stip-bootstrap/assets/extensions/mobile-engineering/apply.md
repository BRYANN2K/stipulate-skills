# mobile-engineering — apply

## Method

1. **Pin matrix:** Platforms, min OS, evidence devices (include low-end Android); mark physical vs. simulator checks.
2. **Device walking skeleton:** Install signed CI build on real phone opening the screen with fixture/real data day one to catch signing, provisioning, capability issues.
3. **Map lifecycle state:** Transient UI in view model, small IDs in saved state, user data on disk across rotation, backgrounding, process death, updates.
4. **Data strategy, test first at repo seam:** Local source of truth, write strategy, backoff, conflict rule; sync test first (queue write, cut network, restore, expect one server write).
5. **Permissions:** Trigger, rationale, post-refusal path, concrete purpose strings.
6. **Platform conventions:** System back/nav, text scaling, safe areas, dark mode, native share sheets/pickers.
7. **Free main thread:** Move I/O, decoding, DB off main thread; defer launch work.
8. **Physical stress-test:** Airplane mode mid-op, background kill + resume (Xcode stop backgrounded; `adb shell am kill` or "Don't keep activities"), deny permissions, largest text, slow network.
9. **Release prep:** CI signing, privacy manifest/data safety form, review notes + demo account, symbols, staged-rollout stop signals.

## Pitfalls

- **Lost drafts:** Save on edit/leaving foreground; termination callbacks aren't guaranteed.
- **Heavy saved state:** Small IDs only—main-thread serialization drops frames.
- **Network-only UI:** Read local store, refresh from network for instant offline UI.
- **Blind retries:** Backoff connectivity errors; stop on 401/auth.
- **Harsh refusals:** Ask in context, keep app usable, link settings.
- **Early notifications:** Wait for clear value (off by default Android 13+).
- **Vague purpose strings:** Active-sentence concrete reason or App Review rejects.
- **Binary secrets:** Server-side secrets, Keychain/Keystore user creds.
- **Unversioned APIs:** Version APIs + forced-upgrade (Play immediate update; iOS server-driven min version).
- **Blind rollout widening:** Expand only while crash/hang rates hold—halting never reverts updated users.
- **OTA/native drift:** Bump runtime version on native changes.
- **Laptop signing:** Team secret store + CI signing only.
