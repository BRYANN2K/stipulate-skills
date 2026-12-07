# ux-design — check

## Review lens

Start with the main task on the running build, not with screenshots. Can someone find each action, understand each response and recover from the likeliest mistake? Acceptable work completes the happy path. Good work keeps every state truthful, lets the person back out at any step without losing work, and feels responsive because feedback arrives before the person wonders.

## Observations that count as evidence

Label each observation with its kind, version, surface and date, and report each kind as itself:

- **Agent expert review.** A cognitive walkthrough recording the answer to each question at each step, and a heuristic pass listing location, heuristic, severity and status for each finding.
- **State replay.** Each state in the inventory reached in the build (by fixture, mocked failure or throttled network) and captured.
- **Automated checks.** Transition tests at the state seam, failure and cancel included; end-to-end runs of the main task.
- **Owner review.** A think-aloud on a recorded version, counted as one participant.
- **Participant session.** Run through `user-research` when the contract calls for it.

A default-state screenshot, a prototype file nobody ran, a rationale without a rendered location, and an owner's approval of a description show intent, not a usable flow.

## The failure path to exercise

Interaction design breaks on the unhappy path. Force a failure mid-task: cut the network, return a server error, time out a request, submit invalid input, go back halfway, act during an animation. Watch whether the person learns what happened, keeps their input, and can retry or leave. An abandonment recorded in a session is a failure observation and does not satisfy a task-success criterion.

## Candidate criteria

Shapes the contract can adopt as `AC-n`:

- A cognitive walkthrough of the main task answers yes to each question at every step, with the reasoning recorded.
- Every state in the inventory is reachable in the build and says what happened and what to do next.
- Actions acknowledge immediately; noticeable waits show progress; long waits show progress and a way to cancel.
- Destructive actions are undoable for a stated period, or confirmed by a dialog naming object and consequence with outcome-labelled buttons.
- The person can go back or cancel at every step without losing entered data.
- Motion leaves input free and can be interrupted.
- Heuristic findings carry location, heuristic, severity and status, and no major finding stays open on the main task.
- Interaction follows host conventions, or each deviation is recorded with its reason.
- For flows the contract marks as risky, representative participants complete the main task without help.

## Limits

An agent can walk through, inspect and replay states; it cannot observe real people. One evaluator also misses problems that several would catch, so an agent's heuristic pass counts as a single rater. Criteria that need participants (task success with the target segment, comprehension, satisfaction) stay `unverified` with that reason until a session runs. Owner review is evidence about one person on one version, not a usability study.
