# customer-support — apply

## Method

Ship a walking skeleton for one failure end to end (error + next step + reference ID → log lookup → help article → matching saved reply → named escalation), then slice in others:

1. **Pull signals:** top contact reasons, tags, reviews, existing articles/saved replies.
2. **Test error seam first:** assert cause, next step, reference ID; seed a secret in diagnostics asserting redaction.
3. **Make errors resolve:** state problem in user words, next step, reference ID (`content-design` owns house wording).
4. **Give support eyes:** add "copy diagnostics" or doctor command (version, env, config, recent errors—credentials/private URLs stripped), request-ID lookup, and where warranted, audited view-as-user and recovery actions.
5. **Write symptom-titled articles:** one task each, simplest fix first, ending with contact trigger and required attachments.
6. **Write empathetic saved replies:** acknowledge, own our faults, give fix/workaround, state next step and timing (*"Sorry, that's on us. Sync stops above the limit; fix ships next release. Until then, exclude it in Settings → Sync. I'll write once out."*), personalised before sending.
7. **Rehearse on fixture:** reproduce as user, follow article verbatim, verify resolution or escalation (minimal repro, expected vs actual, IDs, versions).
8. **Close loop:** tag release tickets, link recurring causes to backlog with counts, evolve articles on reuse, draft fix-shipped note.

Solo founders: one channel with honest auto-reply, FAQ from real questions, "contact us with code X" errors, answer tickets directly; experienced teams: integrate helpdesk, tiers, SLAs, voice, adding code IDs and diagnostics.

## Pitfalls

- Don't close tickets on workarounds without linking the root-cause fix.
- Don't accuse in basic checks; let users save face ("unplug cable, blow dust out").
- Don't escalate vague reports; require minimal repro, expected vs actual, IDs, versions.
- Don't collect raw dumps; strip credentials/private URLs from diagnostics.
- Don't judge speed alone; pair with resolution, reopen rate, contacts/affected user.
- Don't ship ungrounded chatbots; cite help + human handoff (Air Canada ruling).
- Don't publish unstaffed SLAs/hours.
- Don't go silent on our faults; own plainly with next-update time.
