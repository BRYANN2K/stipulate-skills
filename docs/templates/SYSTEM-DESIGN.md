---
doc_type: system-design
id: SYSTEM-DESIGN
status: accepted
owner: <owner>
updated: YYYY-MM-DD
scope: [.]
links: [docs/INDEX.md]
---

# System Design

**TL;DR:** <What this system does, primary stack, deploy target, and core invariants — 3 lines max.>

## 1. C4 Level 1–2: Containers & Trust Boundaries

```mermaid
flowchart TB
  user["Users"] -->|"HTTPS"| app["Web / CLI"]
  subgraph boundary["Trust Boundary: Backend"]
    app -->|"Auth + API"| svc["Core Service"]
    svc -->|"SQL"| db[("Primary DB")]
  end
  svc -->|"API Key + Spend Cap"| ext["External API"]
```

## 2. Components & Ownership

| Component | Code Path | Responsibility | Data Owned |
|---|---|---|---|
| `<name>` | `src/<dir>` | <one-line job> | <tables/stores> |

## 3. Production & Security Invariants
- **Auth & Access:** <where identity and per-object authorization are enforced>
- **Secrets & Config:** <secret manager / env names only — never values>
- **Backups & Recovery:** <backup schedule, last tested restore date, RPO/RTO>
- **Observability:** <logs, error tracker, key alerts>

## 4. Key Architecture Decisions
- Link active ADRs under `docs/decisions/` rather than duplicating their rationale here.
