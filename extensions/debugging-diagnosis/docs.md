# debugging-diagnosis — docs

## Readers and their needs

A fixed bug teaches something only if someone writes it down where the next person will look. Keep each note short and put it where its reader already goes.

- **The next diagnostician.** They need three things: the confirmed cause, the hypotheses that were ruled out and why, and the command that reproduces the failure. The commit message is the first place they will look, so state the cause there in a sentence or two. For a hard bug, keep the audit trail in the change folder. It saves hours when a similar symptom returns.
- **The reporter and affected users.** They need a release note or a reply saying four things: what was broken, who was affected, what changed, and any action they must take. Examples of such actions are clearing a cache, re-running an export, or re-checking data written during the faulty window. Describe the effect in their terms, not the code path.
- **Maintainers of the area.** When the bug came from a trap, leave a short note at the trap itself, or in the glossary or a decision record, so the next change does not set it off again. Examples of traps are a surprising API, an ordering constraint, a unit mismatch, or a time-zone assumption. Explain why the code is the way it is, not what it does.
- **Operators, after a production defect.** The post-incident review follows `sre-operations`. Feed it the contributing factors rather than a single root cause, the detection gap, and the follow-ups, each with an owner. Update the runbook entry for the symptom so the next on-call engineer recognises it and knows the first mitigation.
- **Anyone debugging this system next.** They need to know how to run the reproduction loop locally, where the logs, traces and error reports live, and how to get production-like data without copying personal data. When diagnosis was slow because this knowledge was missing, adding it is part of the fix.

Verify every command and path in these notes by running them. Keep secrets, tokens and personal data out of quoted logs. Write `<redacted>` in their place and keep only the lines that carry the signal.
