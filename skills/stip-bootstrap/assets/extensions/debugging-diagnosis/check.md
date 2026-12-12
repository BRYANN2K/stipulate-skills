# debugging-diagnosis — check

## Review lens

Check reproduction first (red pre-fix, green post-fix, asserting reported symptom), then causal chain (defect → infected state → failure) and fix location. Acceptable work removes the symptom; good work fixes the owning module, pins a seam regression test, audits siblings, and closes the detection gap.

## Observations that count as evidence

- **Red, then green:** recorded failing regression run pre-fix and passing post-fix (or local revert proof).
- **Original report:** unminimised repro rerun post-fix in failing environment.
- **No weakened assertions:** full suite passes with zero weakened/removed assertions unless justified.
- **Intermittent rate:** N pre-fix runs with measured failure rate, N consecutive post-fix passes.
- **Bisection:** `git bisect` log naming first bad commit when used.
- **Cleanup:** debug-tag search finds zero leftover instrumentation.

Not evidence: "cannot reproduce" where never reproduced, post-fix test never seen red, CI skipping failing path, untested explanation.

## Failure path to exercise

Guard against symptom patches three ways: revert fix confirming test goes red, run minimal repro on neighbouring case (other value, caller, concurrency), trigger nearby error path confirming fail-closed with clear message.

## Candidate criteria

- Regression test reproduces [symptom], red pre-fix and green post-fix.
- Original [report] steps no longer trigger [symptom] in [environment].
- Change description states confirmed cause and defect-to-failure chain.
- Zero existing assertions weakened or removed.
- Sibling occurrences of [pattern] audited and fixed or listed.
- For [intermittent failure], [N] consecutive passes vs [rate] prior rate.

## Limits

Prod-only traffic/data/hardware may be unreachable, zero failures in N runs only bounds intermittent rates, and only the reporter confirms resolution; keep dependent criteria `unverified` paired with a post-release error-tracker signal.
