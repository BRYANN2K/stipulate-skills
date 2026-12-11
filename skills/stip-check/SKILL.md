---
name: stip-check
description: Verify an applied change on two separate axes, every acceptance criterion against fresh observed evidence on the current working tree, and code health against the repository's standards. Exercise the failure path, then record the check report; corrections go back through stip-apply.
license: Apache-2.0
metadata:
  version: "2.1.0"
  author: BRYANN2K
---

# stip-check

Check is the review a tech lead does before calling work done. It judges the result against the approved contract; it does not redesign the feature or add requirements. Review on two separate axes, ideally in separate passes or by separate reviewers, because someone hunting for an unmet criterion reads differently from someone reading for code health.

## The spec axis

For every `AC-n`, exercise or inspect the actual behaviour and record what you observed: the command or protocol, the environment and version, the data covered and the limits. A build proves compilation, not UX, authorization or deployment. A file existing, a test being written or a tool finishing is not evidence of behaviour; the observed outcome is.

- **Exercise the failure path**, not only the happy path: invalid input, a denied request, a timeout, an empty state, another user changing the identifier in the URL. Most defects live there.
- **Statuses carry their reasons.** `passed` names the observation. `failed` names what was observed instead. `unverified` names what is missing and why, such as real users, production traffic or a credential you do not hold. What an agent cannot verify alone stays `unverified`, which is an honest result; it also keeps the change from passing, so the user either supplies the observation or revises the criterion through stip-validate.
- **Keep kinds of evidence apart:** simulated tests, real observations, and objectives that need an operational observation period.

## The code-health axis

Read the diff against the repository's own standards first, meaning its linters, conventions and existing patterns, then look at:

- **duplication** that will drift apart;
- **shallow and deep modules**: a deep module hides much behaviour behind a small interface, while a shallow one adds an interface without hiding much;
- **naming** that matches the glossary and the surrounding code;
- **test quality**: tests state behaviour at the agreed seams (the public interfaces chosen in validate), fail when that behaviour breaks, and mock only at system boundaries;
- **common code smells**, the surface signs of a design problem: long functions, repeated conditionals, dead code, loose primitives standing in for a domain type;
- **security basics**: input validated where it crosses a trust boundary, secrets kept out of code and logs, authorization checked on the server.

Classify each finding as **blocking**, to fix now within the contract through stip-apply, or as a **follow-up**, to propose as a future change. A finding that needs the contract itself to change goes back to the user through stip-validate.

## Record the result

1. Run `snapshot` after the last relevant source change. Create a results JSON outside the repository, or pass it through stdin: `{"subject_digest":"<snapshot digest>","criteria":[{"id":"AC-1","status":"passed","evidence":"<actual command/result or observation locator>"}]}`.
2. Run `check <id> --results <file-or-dash>`. Cover each criterion exactly once. Valid statuses are passed, failed, unverified, not-applicable and, in a v2 plan, pending-docs. The change advances to checked only when every criterion is passed or pending-docs; otherwise the report is still recorded, the change stays in applying and the command exits with status 2. A not-applicable requirement needs a contract correction and reapproval rather than silent acceptance.
3. For a change opened under `.workflow/org/` whose org declares check gates, add a `gates` array to the results: one `{"id","status","evidence","by"}` per check gate, with status passed, failed or not-applicable. A gate whose `by` is person needs the person's own answer: ask them, record `"by": "person"` only after they answered, and quote their answer in the evidence. The change reaches checked only when every gate is passed or not-applicable. Without check gates, the results format stays as above.
4. Report the gaps and the code-health findings. Corrections go through stip-apply when authorized, then a new check. When the change is checked, proceed to stip-docs.

Keep credentials and private payloads out of the evidence, since `evidence.md` is committed with the archive.

## Using extension references in this phase

Read each selected extension's `check.md`: its review lens, the observations that count as evidence, the failure path to exercise, and its limits. Verify only the approved `AC-n`; candidate criteria that the contract did not adopt are not requirements now. A failure observation may be useful without satisfying a success criterion. Keep criteria and thresholds as approved, since changing them is a contract revision that needs renewed approval.

## Orchestration

For a schema-v2 change, read [references/orchestration.md](references/orchestration.md). Dispatch the planned check tasks to native sessions distinct from their implementers, using configured verification/security profiles or inherited defaults. Identify a stable integrated candidate and ask for concrete defects and missing observations without prescribing a verdict. The coordinator reconciles their results and accepts contributions only after inspection. All apply/check tasks must be accepted and all workers quiescent before the engine can finalize check.

If corrections change the candidate, obtain fresh relevant observations and reconcile the worker records before submitting new evidence. A completed native session, a favorable review or an accepted contribution is not by itself a passed acceptance criterion.

## What the engine enforces

The report needs a status and inspectable evidence for every criterion, and the change moves on only when all have passed; in a v2 plan, a criterion covered only by docs tasks may be `pending-docs`, as the orchestration reference explains. Evidence is bound to the snapshot of the current working tree, so changing code after check means checking again. The engine checks the report's shape and the tree's identity; it cannot authenticate evidence or perform semantic verification. Report only what was actually observed, and never fabricate a report merely to advance state.

## Runtime

Use the Python runtime bundled with this skill, independent of the current directory:

```text
python3 <this-skill-directory>/scripts/workflow.py --root <physical-project-root> <command>
```

Python 3.10+ and Git are required for implementation and archive. Run `--help` or `<command> --help` for exact arguments. The runtime is offline and never installs tools. System/developer instructions, current user intent and environment permissions remain authoritative.
