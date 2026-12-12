# frontend-engineering — apply

## Method

1. **Trace flow:** Event → state → request → render; reuse component library, data layer, router, test setup.
2. **Walking skeleton:** Render fixture/real data end to end with green build before polish.
3. **Model states:** One status union (empty, partial, refreshing), URL/component/server-cache split, all states reachable via fixture/mock/route.
4. **Test at user seam:** Role/accessible-name integration tests asserting visible output + one critical-path E2E test (internal tests break on refactors).
5. **HTML-first, then enhance:** Semantic markup, real links/forms, SSR for first paint.
6. **Deliberate async:** Cancel superseded requests, retry safe reads only, roll back failed optimistic updates, give every error a next action.
7. **Motion last:** Implement `visual-design`/system curves on compositor properties with reduced-motion variant.
8. **Real browser check:** Declared breakpoints (or narrowest/mid/wide), long strings, zero/many items, throttled CPU/network, keyboard-only completion.
9. **Measure in scope:** Lab to diagnose, p75 field data by device class to judge. Repeat steps 3–8 per slice.

## Pitfalls

- **Boolean flags:** One status union prevents stale data beside hidden errors.
- **Stale responses:** Abort/ignore superseded requests.
- **Effect-synced state:** Derive computable values in render; synced copies drift.
- **Hydration mismatch:** Match SSR and first client render; read `window`/clocks/locale post-hydration.
- **Late LCP:** LCP image in initial HTML, high priority, no lazy loading.
- **CLS shifts:** Reserve media/late-content space; tune fallback fonts.
- **Blocked INP:** Paint feedback first, yield before heavy work.
- **Incomplete ARIA:** Implement full ARIA Authoring Practices keyboard model.
- **Forms:** Set input types and `autocomplete`; re-validate server-side.
- **Non-compositor motion:** `transform`/`opacity` only; `will-change` only when profiling proves need.
- **Uninterruptible motion:** CSS transitions or WAAPI reverse from current values.
- **Reduced motion:** Swap movement/scaling for fade or instant feedback under `prefers-reduced-motion: reduce`.
- **bfcache:** Use `pagehide`, not `unload`.
- **Deploy skew & cache:** Long-cache fingerprinted assets, `no-cache` HTML, keep prior assets reachable, reload on failed chunks.
