# customer-support — check

## Review lens

Walk the failure as the user. Does the message say what to do next? Does the article resolve the case, or reach escalation with everything the owner needs? Can support find the user's state from the reference ID alone? Acceptable work gives the user a way forward. Good work resolves in one contact, with no re-explaining, and leaves a trail from ticket to backlog.

## Observations that count as evidence

- A test that triggers each new failure mode and asserts the message's next step and reference ID.
- A lookup from that reference ID to the matching log line or admin view, performed on a fixture.
- A rehearsal in which someone who did not write the article (a teammate or a fresh-context session) follows it literally on the reproduced case, noting where it resolves or escalates.
- Diagnostics output produced with a seeded secret, showing the secret stripped.
- A test escalation ticket that reaches the named owner with the handoff fields filled in.
- The saved reply read beside the article: same steps, same words, same next action.
- After release, tagged tickets reviewed over a dated window, with recurring causes linked to backlog items.

These do not count: an article that exists, a link to it, a configured service level, an FAQ that describes the symptom without resolving it, or a saved reply that was written but never compared with the article.

## The failure path to exercise

This domain usually breaks in one of three ways: help content that describes the symptom but whose steps neither recover nor escalate; an error with no reference ID, so support cannot find the user's state; or diagnostics that leak a credential into a ticket. Exercise them by reproducing the failure on a fixture, following the article word for word, looking the case up from the ID the user saw, and inspecting what the diagnostics would attach.

## Candidate criteria

- Every new failure mode shows the user a message with the cause, the next step and a reference ID that support can look up.
- Someone who did not write the troubleshooting article, following it on a fixture, resolves the reproduced case or reaches the escalation path with the reproduction, IDs and versions.
- The escalation path names an owner and severity levels and has been exercised with a test ticket.
- Diagnostics capture version, environment and IDs, and a seeded credential does not appear in their output.
- The saved reply and the help article give the same steps and next action.
- Help articles use the words customers use in tickets and searches for the same problem.
- An automated assistant's answers cite current help content and offer a human handoff in every tested conversation.

## Limits

Ticket volume, first contact resolution, reopen rate, satisfaction and deflection need real users over a dated window after release; before that they stay `unverified` with the reason. Whether the escalation owner actually responds in time depends on people and rotas, not code. How a real customer receives the tone of a reply can only be observed from real conversations.
