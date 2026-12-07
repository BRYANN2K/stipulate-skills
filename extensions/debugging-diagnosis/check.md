# debugging-diagnosis — check

## Review lens

Look first for the reproduction. Does a test or script exist that failed before the fix and passes after it, and does it assert the symptom the user reported? Then read the explanation. Can the change state the causal chain in plain sentences: the defect, the wrong state it creates, and how that state becomes the failure? Then look at where the fix sits.

Acceptable work makes the symptom disappear. Good work goes further:

- It explains the cause.
- It fixes the cause in the module that owns it.
- It pins the cause with a regression test at the right seam.
- It searches for siblings of the defect.
- It closes the gap that let the defect escape.

## Observations that count as evidence

- **Red, then green.** The regression test was red before the fix and green after it. Show this with a recorded run, or by reverting the fix locally and rerunning the test.
- **The original report.** The original, unminimised reproduction was rerun after the fix, in the environment where the failure was seen.
- **No weakened assertion.** The full suite passes, and the diff shows no assertion weakened or removed. Any test changed carries a demonstrated reason.
- **Intermittent failures.** The loop was run a stated number of times before the fix, with a measured failure rate, and the same number of times after it with no failure.
- **Bisection.** When bisection was used, its log names the first bad commit.
- **Clean-up.** A search for the debug tag finds no leftover instrumentation.

Some things do not count as evidence:

- "Cannot reproduce any more", from a setup that never reproduced the failure in the first place.
- A green test written after the fix and never seen red.
- A CI run that never exercised the failing path.
- An explanation without the experiment that confirmed it.

## The failure path to exercise

The typical failure is the symptom patch. The reported input passes, and the defect stays. Exercise it in three ways:

- Revert the fix and watch the regression test go red, which proves the test reaches the bug.
- Run the minimal reproduction with a neighbouring case: another value, another caller, or two runs at once. This shows whether the cause was fixed or only the reported instance.
- Trigger the error path near the fix and confirm it still fails closed, with a message that names what went wrong.

## Candidate criteria

Shapes the contract can adopt as `AC-n`. Fill in the brackets:

- A regression test reproduces [symptom]. It fails on the code before the fix and passes after it.
- The reproduction steps from [report] no longer produce [symptom] in [environment].
- The change description states the confirmed cause and the chain from defect to failure.
- No existing assertion was weakened or removed to make the suite pass.
- Sibling occurrences of [pattern] were searched for, and each was fixed or listed.
- For [intermittent failure], [N] consecutive runs of the reproduction loop pass, against a measured failure rate of [rate] before the fix.

## Limits

Some failures appear only under production traffic, data or hardware that the agent cannot reach. Zero failures in N runs of an intermittent bug only bounds its rate. It does not prove the bug is absent. And only the person who reported the bug can confirm their problem is gone. Criteria that depend on these stay `unverified`, with the reason. Pair them with a production signal to watch after release, such as an error-tracker query for the original symptom.
