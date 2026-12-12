---
doc_type: runbook
id: RUNBOOK-PRIMARY
status: accepted
owner: <on-call-owner>
updated: YYYY-MM-DD
scope: [.]
---

# Runbook: <Service Name>

- **Host / URL:** `<address>` · **Logs / Errors:** `<dashboard link>` · **Secrets:** `<secret manager location — names only>`

## 1. Deploy
```sh
# Exact deploy command (mark as [untested] if not yet exercised)
```

## 2. "It's Working If" Checks
- [ ] Health endpoint returns `200 OK`
- [ ] Core user flow succeeds end to end
- [ ] No spike in error tracker or external API spend after 15 minutes

## 3. Rollback (RTO: `<minutes>`)
```sh
# Exact rollback command + data compatibility check
```

## 4. Failure Playbooks

| Symptom | First Command to Diagnose | Mitigation |
|---|---|---|
| `<5xx spike / timeout>` | `<log or health check>` | `<toggle flag / rollback / fail closed>` |
