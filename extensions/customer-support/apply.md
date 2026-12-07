# customer-support — apply

## Method

The walking skeleton is one failure mode carried end to end: the user sees an error with a next step and a reference ID, support looks that ID up in the logs, the help article resolves the case, the saved reply matches the article, and the case escalates to a named owner when the article runs out. Once that path works for one failure, add the others as thin slices through the same path.

1. **Start from real signals.** Pull the top contact reasons, tags and reviews for the affected area, and the articles and saved replies that already cover it.
2. **Write the test first at the error seam.** Trigger the failure in a test and assert what the user receives: what happened, what to do next, and a reference ID. Add a test that seeds a secret into the diagnostics and asserts it is stripped.
3. **Make the error resolve.** Each message names the problem in the user's words, gives the next action, and carries the ID. `content-design` owns the house conventions for wording.
4. **Give support eyes.** Provide a "copy diagnostics" action or a doctor-style command reporting version, environment, configuration and recent errors, without credentials or private URLs. Add a lookup by request ID and, where the stakes justify it, an audited view-as-user mode and recovery actions.
5. **Write the help article.** One task per article, titled by the symptom, simplest fix first, ending with when to contact support and what to include.
6. **Write the saved reply with empathy and precision.** Acknowledge in one line, own it when the fault is ours, give the step or the workaround, then say what happens next and when. For example: "Sorry, that one is on us. Sync stops on files above the upload limit; the fix ships in the next release. Until then, exclude the file under Settings → Sync. I'll write as soon as the fix is out." The writer personalises it before sending.
7. **Rehearse on a fixture.** Reproduce the failure as a user, follow the article literally, and confirm it either resolves the case or reaches escalation with the minimal reproduction, expected versus actual, the IDs and the versions.
8. **Close the loop.** Tag tickets for the release, link recurring causes to backlog items with their ticket counts, improve articles each time they are reused, and prepare the note telling affected users that the fix shipped, for the owner or the support team to send.

Depth scales with risk. A copy change needs the affected article and saved reply updated. A new feature or flow needs troubleshooting content, diagnostics fields, tags and a briefing for whoever answers. Billing, data-loss risk, migrations, outages or vulnerable users need severity levels, incident templates agreed with `sre-operations`, a recovery runbook, a compensation policy and a complaint process.

## Pitfalls, stated as practice

- When a ticket closes with a workaround, open or link the fix for the cause, because the same failure will otherwise come back as new tickets.
- When a troubleshooting step checks something basic, phrase it as an action that lets the customer save face, such as "unplug the cable and blow the dust out of the connector", because it gets the cable checked without implying they forgot to plug it in.
- When escalating, include the minimal reproduction, expected versus actual, the IDs and the versions, because a vague "it doesn't work" bounces back and doubles the time to resolution.
- When collecting diagnostics, take only what the diagnosis needs and strip credentials and private URLs, because tickets are stored, forwarded and read by many people.
- When reporting support metrics, put resolution, reopen rate and contacts per affected user beside response speed, because fast wrong answers and customers who gave up look like success on a speed-only dashboard.
- When an automated assistant answers customers, ground it in current help content, show its source, and offer a human handoff, because a tribunal held Air Canada to a refund policy its chatbot invented.
- When published hours or response targets are set, match them to the staffing that exists, because a missed promise costs more trust than a modest one kept.
- When the fault is ours, say so plainly and give the time of the next update, because a short apology with a time beats silence.
