---
doc_type: tdr
id: TDR-0001
status: draft
owner: <owner>
updated: YYYY-MM-DD
scope: [src/<module>]
links: [docs/prd/PRD-0001.md]
---

# TDR-0001: <Technical Design Title>

**TL;DR:** <What changes technically, key seam, primary risk, and rollback strategy — 3 lines max.>

## 1. Architecture & Flow (C4 / Sequence)

```mermaid
sequenceDiagram
  actor User
  participant API
  participant DB
  User->>API: Request
  API->>DB: Parameterized query
  alt Dependency fails / timeout
    API-->>User: Fail closed (generic error + log)
  else Success
    API-->>User: 200 OK
  end
```

## 2. Interfaces, Data Model & Invariants
- **Contract / Schema:** `<link to OpenAPI / JSON Schema / SQL migration>`
- **Enforced DB/Domain Invariants:** `NOT NULL`, `UNIQUE`, foreign keys, idempotency keys.
- **Test Seams:** `<exact HTTP endpoints, CLI commands, or exported functions>`

## 3. Failure Modes & Blast Radius

| Failure Mode | Blast Radius | Mitigation / Fail-Closed Behaviour |
|---|---|---|
| <mode 1> | <who/what> | <mitigation> |

## 4. Rollout, Rollback & Cost Bounds
- **Migration / Rollout:** <expand–contract steps or feature flag>
- **Rollback:** `<exact command / flag toggle>` (RTO: `<duration>`)
- **Cost & Rate Limits:** <per-actor limit, provider spending cap, worst-case latency>
