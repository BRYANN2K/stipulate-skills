---
doc_type: postmortem
id: PM-YYYY-MM-DD-slug
status: accepted
owner: <incident-lead>
updated: YYYY-MM-DD
scope: [<affected-paths>]
---

# Postmortem: <Incident Title>

- **Date / Duration:** YYYY-MM-DD, `<start–end UTC>` (`<duration>`)
- **Severity & Impact:** `<users / requests / data affected>` · **Detection:** `<alert / customer report>`

## 1. Timeline (UTC)

| Time | Event | Action Taken |
|---|---|---|
| `HH:MM` | <trigger / first alert> | <response> |

## 2. Root Cause & Contributing Factors (Blameless)
- **Trigger:** <what changed or arrived>
- **Systemic gap:** <why no guardrail caught it earlier>

## 3. Permanent Guardrails

| Guardrail | Type (`test` / `CI` / `alert` / `limit`) | Owner | Stip Change ID |
|---|---|---|---|
| <concrete fix> | `test` | <owner> | `<change-id>` |
