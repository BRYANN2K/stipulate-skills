# frontend-engineering — check

## Review lens

Verify task completion in every state, at every supported width, keyboard-only, with displayed results matching latest input—then check performance and motion. Good work delivers deliberate empty/error states with next actions, zero loading shifts, clean focus restoration after navigation/dialogs, and interruptible, reduced-motion-safe animation.

## Observations that count as evidence

- Real-browser renders of each state (fixture/mock/route) noting width, browser, revision.
- Role/accessible-name integration test failing when the feature breaks.
- Delayed, reordered response run proving displayed results match latest input.
- Keyboard-only primary task run with visible focus.
- Console free of hydration warnings/errors.
- Perf: p75 field data by device class; lab runs labelled lab with device/throttling.
- Motion: trace with zero layout/paint during animation + reduced-motion run.
- **Does NOT count:** Green build/typecheck alone, unlabelled screenshots, Lighthouse as UX, class-name/internal tests.

## Failure path to exercise

Block the backing request in DevTools/mock and confirm a distinct error state with retry renders (not an empty list). Type rapidly into search/filters on a throttled network and verify slow earlier responses never overwrite newer results.

## Candidate criteria

- Every state (loading, empty, error, partial, success) renders deliberate UI via named fixture/route, with next actions in empty/error.
- Delayed, reordered responses never overwrite latest-input results.
- Primary task completes keyboard-only; focus stays visible and restores after dialogs.
- No overlap or horizontal scroll at declared widths/browsers.
- Server rejects input bypassing client validation.
- Critical forms submit and show server errors pre-JS when progressive enhancement applies.
- Animations are compositor-only, reverse smoothly on interruption, honor reduced motion.
- Route field p75 LCP, INP, CLS meet declared budgets.

## Limits

Field Core Web Vitals require real traffic (`unverified` until readable; state when); lab runs diagnose only. Real AT usage, unavailable browsers/devices, and motion comfort stay `unverified` with reasons.
