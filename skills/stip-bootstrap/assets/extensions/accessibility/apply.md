# accessibility — apply

## Method

1. **Scope:** critical tasks, surfaces, platforms, AT pairings, declared standard/level, legal context.
2. **Design annotations:** headings, landmarks, focus order, accessible names, states, keyboard model, motion alternatives; prefer native elements and test informative APG patterns before relying on them.
3. **Walking skeleton:** complete the main task keyboard-only with accurate names before styling; add per-state accessibility-tree snapshot tests at the component seam for CI.
4. **Details:** label every control; manage focus on open/close/route change; tie and announce field errors; size/space targets; add single-pointer drag alternatives; avoid memory-puzzle sign-in and re-asking entered data.
5. **Reduced motion:** preserve arrival/state meaning via fades/instant swaps instead of travel, zoom, parallax, or animated blur; stop interaction motion; let auto-moving content pause.
6. **Forced colours:** use borders/outlines for boundaries and focus because shadows/backgrounds disappear.
7. **Automated & manual checks:** scan as triage ("needs review" = manual), keyboard walkthrough, tree snapshots, zoom/reflow, per-theme contrast, reduced-motion/forced-colours emulation; log tool, version, state, date.
8. **AT checks:** test declared screen-reader + browser/platform pairings on critical paths, navigating by headings first.

*Surfaces:* **Terminal/TUI** — static progress text over spinners, speakable prompts, 16-colour palette, list form for tables. **Native** — system SR, voice control, full keyboard access, dynamic text size, preserve system shortcuts.
*Tailoring:* Beginners get human-impact framing and safe defaults (native elements, visible labels/focus); experienced engineers get criteria-to-test maps, library reuse, tree snapshots, and reproducible defects.

## Pitfalls

- Native over ARIA: roles promise behaviour, and ARIA-heavy pages correlate with more detected errors.
- Fix basics first (contrast, alt text, labels, empty buttons): top recurring failures.
- Green scans are triage only: automation misses keyboard flow and announcements.
- Keep toggle labels stable, changing state attributes only: changing both confuses users.
- Mark menu-styled navigation as link lists: match user intent, not appearance.
- Claim only tested conformance: overlays/auto-fixes are not conformance and draw regulatory penalties.
- Retest critical paths after design-system/framework upgrades: shared regressions hit every consumer.
