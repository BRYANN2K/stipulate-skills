# ux-design — check

## Review lens

Test the main task on the running build, not screenshots: can someone find actions, understand responses, and recover from the likeliest mistake? Good work keeps every state truthful, lets people back out without losing work, and responds before they wonder.

## Observations that count as evidence

Label every observation with kind, version, surface, and date:

- **Agent expert review**: cognitive walkthrough answers plus heuristic pass (location, heuristic, severity, status).
- **State replay**: every inventory state reached in build (fixture, mocked failure, throttled network), captured.
- **Automated checks**: state-seam transition tests (failure/cancel) and main-task E2E runs.
- **Owner review**: think-aloud on recorded version (1 participant).
- **Participant session**: via `user-research` when contracted.
- **Not proof**: default-state screenshots, unrun prototypes, ungrounded rationales, owner approval of prose.

## Failure path to exercise

Force mid-task unhappy paths: cut network, return server errors, time out requests, submit invalid input, go back halfway, act mid-animation. Verify users see what happened, keep input, and retry or leave; abandonment is a failure observation, never task success.

## Candidate criteria

- Cognitive walkthrough answers yes at every step with reasoning recorded.
- Every inventory state is reachable and states what happened and next steps.
- Immediate acknowledgement; noticeable waits show progress; long waits add cancel.
- Destructive actions offer timed undo, or confirm with object, consequence, and outcome-labeled buttons.
- Back/cancel preserves entered data at every step.
- Motion leaves input free and is interruptible.
- Heuristic findings list location, heuristic, severity, status; no major finding open on main task.
- Follows host conventions, or deviations record reason.
- Representative participants complete risky flows unaided.

## Limits

Agents walk through, inspect, and replay states—not real people; agent heuristic passes count as one rater. Participant criteria (task success, comprehension, satisfaction) stay `unverified` until sessions run; owner review covers one person on one version.
