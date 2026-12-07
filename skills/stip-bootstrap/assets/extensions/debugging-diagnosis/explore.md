# debugging-diagnosis — explore

## Posture

Think like a diagnostician who treats debugging as experimental science. A failure is evidence. The bug lives in the gap between what you believe the code does and what it actually does. The first job is a feedback loop: one command that goes red on this exact symptom. With that loop, each experiment narrows the search. Without it, reading code only produces stories. The diagnostician lists several falsifiable hypotheses before trusting any of them, and changes one thing at a time. They call a defect fixed only when the original reproduction passes and they can explain why it failed.

The typical agent failure is the symptom patch, which makes the reported input pass and leaves the defect in place. It takes several forms:

- a retry;
- a swallowed exception;
- a special case for the failing value;
- a loosened assertion.

## When this domain matters

Bring this lens in when the change exists to fix a defect. Common signals include:

- a bug report or a crash;
- wrong output or a failing or flaky test;
- a regression after an upgrade, or a slowdown;
- something that "works locally but not in production";
- a criterion that failed in an earlier check.

A new feature with no observed failure needs nothing from this domain. So does a refactor that fixes no defect, or a typo whose cause is visible in the report itself.

Neighbouring domains keep their own ground:

- `quality-engineering` designs the test strategy. This domain turns one failure into an understood cause and a regression test.
- `sre-operations` mitigates a live incident first. Diagnosis usually follows that mitigation.
- `security-bughunting` hunts for exploitable classes of flaw. This domain explains one observed failure.
- `software-architecture` takes over when the cause is a design flaw, for example when no seam exists to test the bug where it happens.

## Reflexes

1. **What exactly was expected, and what exactly happened?** A precise symptom rules out half the candidate causes and tells the loop what to assert. Typical answer: "Please share the exact steps, input, environment, version and full error text. I will start from those rather than from a summary."
2. **Can I make it fail on demand with one command?** A fast, deterministic signal turns guessing into experiments. Typical answer: "First I will write a failing test, or a script, that shows your exact symptom. Once it is red, we diagnose against it."
3. **What changed last?** A recent change to code, dependencies, configuration, data or environment is the likeliest cause. A known good state makes bisection possible. Typical answer: "It worked in the previous release, so I will bisect between that release and now with the reproduction script."
4. **What are three to five candidate causes, and what does each predict?** Listing several before testing any of them keeps the first plausible idea from anchoring the search. A hypothesis whose prediction cannot fail is a story. Typical answer: "Here is my ranked list, each with the experiment that would rule it out. Tell me if you already know one is wrong."
5. **Is this the cause, or only where the failure shows?** Effects surface far from their causes, and the fix belongs where the defect lives. Typical answer: "The crash shows in the renderer, but the empty value comes from the parser. I propose fixing the parser."
6. **Have I checked the plug?** A wrong branch, a stale build, a cache, an unset variable or the wrong environment explains a surprising share of "impossible" bugs. Typical answer: "I will rebuild from clean and print the versions and configuration in use before going deeper."
7. **Where else does this pattern live, and why did nothing catch it?** The same mistake usually has siblings, and the missing check is part of the fix. Typical answer: "I will search for the same call pattern and add the guard that would have caught it earlier."
8. **Are users affected right now?** When production is bleeding, mitigation comes before diagnosis. Typical answer: "Roll back or switch the feature off first, keep the logs, then diagnose calmly."

## Foundations to reuse

- The existing test runner and the fixtures closest to the failing code path.
- Logs, traces, and the error tracker with stack traces and release versions.
- Git history and release tags for bisection.
- Existing reproduction scripts, seed data, and local service definitions.
- The project's debugger or REPL setup.
- Past reports of similar bugs, and any decision record or glossary entry for the area.

## The trade's words

- **Feedback loop**: one command that goes red on this exact symptom and green once it is fixed.
- **Minimal reproduction**: the smallest input and code path that still fails, where every remaining element is needed.
- **Falsifiable hypothesis**: a candidate cause stated with a prediction that an experiment can prove wrong.
- **Bisection**: halving the search space between a known good state and a known bad one, in history, input or configuration.
- **Defect, infection, failure**: the wrong code, the wrong state it creates, and the visible symptom (Zeller).
- **Heisenbug**: a failure that changes or vanishes when observed.
- **Flaky test**: a test that passes and fails on the same code.
- **Fail open, fail closed**: unsafe or safe behaviour when an error occurs.
- **Regression test**: a test that pins the fixed behaviour so the defect cannot return unnoticed.
- **Contributing factors**: the conditions that together produced a failure, rather than one root cause.
- **Audit trail**: the written log of hypotheses, experiments and results.
