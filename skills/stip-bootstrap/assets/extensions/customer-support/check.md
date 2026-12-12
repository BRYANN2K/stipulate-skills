# customer-support — check

## Review lens

Walk the failure as a user: does the error give a next step, can support locate state from the reference ID alone, and does the article resolve or cleanly escalate? Acceptable work unblocks users; good work resolves in one contact without re-explaining and links tickets to backlog fixes.

## Observations that count as evidence

- Test triggering each new failure asserting next step and reference ID.
- Fixture lookup from ID to matching log line or admin view.
- Fresh-eyes rehearsal (teammate or fresh session) following article verbatim on reproduced case, logging resolution or escalation.
- Diagnostics run with seeded secret confirming redaction.
- Test escalation ticket reaching named owner with full handoff fields.
- Side-by-side audit matching saved reply and article in steps, wording, next action.
- Post-release dated review of tagged tickets linking recurring causes to backlog.

Not evidence: existing articles/links, configured SLAs, symptom-only FAQs, uncompared saved replies.

## Failure path to exercise

Reproduce on fixture, follow article verbatim, look up state by displayed ID, inspect diagnostics—catching dead-end articles, missing lookup IDs, and leaked credentials.

## Candidate criteria

- New failures display cause, next step, support-lookupable reference ID.
- Non-author following article on fixture resolves or escalates with repro, IDs, versions.
- Escalation names owner + severities and passes a test ticket.
- Diagnostics include version, env, IDs while stripping seeded credentials.
- Saved reply and article state identical steps and next action.
- Articles use customer ticket/search vocabulary.
- Chatbots cite current help and offer human handoff in every tested conversation.

## Limits

Volume, first-contact resolution, reopen rate, satisfaction, and deflection need live users over a post-release window and stay `unverified`; escalation timeliness depends on rotas, tone reception on real conversations.
