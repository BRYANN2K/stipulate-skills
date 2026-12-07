# debugging-diagnosis — apply

## Method

Fit the depth to the bug. A deterministic local bug may take minutes and steps 2, 6 and 7. An intermittent production failure needs every step. With a beginner, explain each experiment and what its result would mean. With an experienced engineer, share the hypothesis log and the bisect result, and challenge the favourite theory.

1. **Capture.** Record the expected behaviour, the actual behaviour, the steps, the environment, the version and the frequency. If users are affected, mitigate first (roll back, or switch the feature off) and preserve the evidence.
2. **Build the feedback loop. This is the core of the craft.** Aim for one command, already run once, that drives the real code path and asserts the user's exact symptom. "Did not crash" is too weak an assertion. Try these, roughly in order:
   - a failing test at the seam closest to the bug;
   - a script against a running development server;
   - a command-line run on a fixture, compared with known-good output;
   - a headless browser script;
   - a replay of a captured request or event;
   - a throwaway harness around one function;
   - a property or fuzz loop;
   - a differential run of the old and new versions.

   Then tighten the loop. Make it faster. Make it more precise, so it asserts the symptom itself. Make it deterministic by pinning time, seeding randomness and isolating files and network. For an intermittent failure, raise the reproduction rate with repetition, parallel runs or injected delays until the failure is frequent enough to work with. If no loop can be built, say what was tried. Then ask for access to the environment that fails, a redacted artifact such as a log or a recording, or permission to add temporary instrumentation.
3. **Confirm, then minimise.** Check that the loop shows the reported failure and not a neighbouring one, because the wrong bug leads to the wrong fix. Then cut inputs, callers, configuration and steps one at a time, rerunning after each cut. Stop when removing anything makes the loop go green.
4. **Hypothesise.** Write three to five ranked hypotheses, each with its prediction: "If X is the cause, changing Y makes the failure disappear." Show the list to the user, who may re-rank it at once, and continue with your own ranking if they are away.
5. **Experiment.** Each probe tests one prediction and changes one variable. Prefer one targeted probe, such as a breakpoint or an assertion, to scattered logs. When logging, log at the boundaries that separate hypotheses, and tag each line with a unique prefix so the cleanup is a single search. When a good state exists, run `git bisect run` with the reproduction script. For a performance regression, measure a baseline before changing anything, then bisect. Keep the audit trail in the change folder as you go.
6. **Fix the cause, test-first.** Turn the minimal reproduction into a regression test at a seam that exercises the real pattern, and watch it fail. Fix the defect in the module that owns it with the smallest change, and watch the test pass. Rerun the original loop and the whole suite. If no seam can exercise the real pattern, record that as a finding for `software-architecture`, because the structure is keeping the bug from being pinned down.
7. **Close the loop.** Search for siblings of the defect. Add the cheapest guard that would have caught it earlier: a test, an assertion, a type or an alert. Remove the tagged instrumentation and any throwaway harness. State the confirmed cause in the commit message.

## Pitfalls, stated as practice

- **When the obvious fix is a retry, a catch-all, a special case for the failing value, or a null check at the crash site,** trace the bad value back to where it was created, because a patch at the symptom leaves the defect to fail somewhere else.
- **When a test fails,** keep its assertion and fix the code, unless you can show the test itself is wrong, because a loosened assertion hides the regression it exists to catch.
- **When touching error handling near the fix,** let errors surface with context and fail closed, because a swallowed exception turns a crash into silent corruption. OWASP added this class to its Top 10 in 2025.
- **When a theory feels right,** run the experiment that could disprove it, because conviction is not evidence.
- **When several things look suspicious,** change one at a time, because simultaneous changes destroy the evidence of which one mattered.
- **When a metric moves with the failure,** treat it as a lead to test, and check common causes before exotic ones. The more signals you watch, the more coincidences you will find.
- **When a retry is tempting,** retry only operations known to be transient and idempotent, because retrying a deterministic failure adds load and duplicates side effects.
- **When the work may be interrupted or handed over,** keep the hypothesis log written down, because memory fails under interruption and the next person needs the trail.
