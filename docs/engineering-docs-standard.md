---
doc_type: standard
id: STIP-DOCS-001
status: accepted
owner: stip-core
updated: 2026-12-12
token_budget: 4200
---

# Engineering Documentation Standard (Human + Agent)

**TL;DR:** Every engineering document in a Stip repository serves **two readers at once**: a busy human who needs clarity in 30 seconds, and an AI coding agent with a finite context window. One index (`docs/INDEX.md`), strict YAML frontmatter, token budgets per doc type, text-native C4 + Mermaid diagrams, and lifecycle triggers by lane (`bug` / `fast` / `full`) eliminate doc drift and wasted tokens.

---

## 1. Core Design Principles (Dual-Audience)

| Principle | For Humans | For AI Agents |
|---|---|---|
| **Progressive disclosure** | TL;DR + decision table at the top; details below | Read `docs/INDEX.md` (~200 tok) first, then load **only** the 1–2 matching docs |
| **Strict YAML frontmatter** | Instant status, owner, and date | Deterministic routing (`doc_type`, `status`, `supersedes`, `links`, `scope`) without scanning prose |
| **Token budget per doc type** | Forces sharp thinking; no 15-page walls of text | Guarantees predictable, low context cost per read |
| **Text-native diagrams (C4 + Mermaid)** | Renders natively in GitHub, IDEs, and PR diffs | Parsed directly as text — **0 image tokens**, diffable in Git |
| **Single source of truth** | Never contradicts code or another doc | Link to code/schemas (`file:line` or schema path), never copy-paste them |
| **Truthfulness & drift check** | Separates verified facts from proposals/limits | `scan_project.py` catches broken links and stale paths automatically |

---

## 2. Canonical Directory Layout

```text
docs/
  INDEX.md                         # Routing table for humans & agents (≤ 300 words)
  architecture/
    system-design.md               # Living C4 L1/L2 + boundaries + data flows (≤ 900 words)
    c4-components-<area>.md        # Optional C4 L3 for complex subsystems (≤ 600 words)
  prd/
    PRD-NNNN-<slug>.md             # Product Requirements Document (why, who, metrics, scope)
  tdr/
    TDR-NNNN-<slug>.md             # Technical Design Record (how: interfaces, data, seams, rollout)
  decisions/
    ADR-NNNN-<slug>.md             # Architecture Decision Record (one-way doors only)
  contracts/
    <interface>.md                 # Link to OpenAPI / AsyncAPI / JSON Schema + invariants
  runbooks/
    <service-or-flow>.md           # Deploy, verify ("it's working if"), rollback, incident steps
  postmortems/
    PM-YYYY-MM-DD-<slug>.md        # Blameless root cause, timeline, permanent guardrails
```

### Mandatory YAML Frontmatter (every doc under `docs/`)

```yaml
---
doc_type: prd | system-design | c4 | tdr | adr | contract | runbook | postmortem | index
id: ADR-0007                       # Unique stable ID
status: draft | proposed | accepted | superseded | deprecated
owner: <team-or-handle>
updated: YYYY-MM-DD
scope: [path/or/module]            # Code paths this doc governs (for agent routing!)
supersedes: ADR-0002               # Optional; forms an explicit decision chain
links: [docs/tdr/TDR-0004-auth.md] # Related canonical docs
---
```

> **Agent rule:** If `status` is `superseded` or `deprecated`, stop reading and jump directly to `superseded_by`. Never treat a `draft` or `proposed` doc as implemented truth.

---

## 3. Document Taxonomy: Exact Role, When Required & Token Budget

| Doc Type | Answers | Required When | Max Budget | Stip Phase |
|---|---|---|---:|---|
| **`docs/INDEX.md`** | Where does every truth live? | Always (created at `bootstrap`, updated at `docs`) | ~300 w (~450 tok) | `bootstrap`, `docs` |
| **PRD** (`PRD-NNNN`) | **Why** build it, for **whom**, what **success** looks like | New product, major user-facing bet, or multi-change initiative | ~600 w (~900 tok) | `explore` (`full` lane) |
| **System Design** (`system-design.md`) | **What** the system is: C4 L1/L2, data stores, trust boundaries, SLOs | Every repo with a deployed service (living doc, updated on boundary changes) | ~900 w (~1,350 tok) | `foundations`, `docs` |
| **TDR** (`TDR-NNNN`) | **How** a non-trivial change is built: seams, schema, failure modes, rollout | Complex change crossing ≥2 modules, data models, or external APIs | ~800 w (~1,200 tok) | `explore` → `validate` |
| **ADR** (`ADR-NNNN`) | **Why we chose X over Y** on a **one-way door** | Irreversible/costly choice: DB, hosting, auth/IdP, public API, language, license | ~400 w (~600 tok) | `validate` → `docs` |
| **C4 + MMD** | **Visual mental model** (Context, Container, Component, Sequence, ERD, State) | Embedded inside System Design / TDR / ADR — never an orphan diagram | ≤ 25 nodes / diagram | `explore`, `validate`, `docs` |
| **Contract** (`contracts/`) | **Exact interface** (HTTP, events, CLI, schemas) + compatibility rules | Any public/cross-team API, event bus, or shared schema | Link to schema + ≤ 300 w | `validate` → `docs` |
| **Runbook** (`runbooks/`) | **How to operate & recover**: deploy, health checks, rollback, alerts | Any production service or stateful change | ~500 w (~750 tok) | `docs` |
| **Postmortem** (`PM-...`) | **Why production broke** and what **permanent guardrail** prevents repeat | Any user-impacting incident or sev-1/sev-2 outage | ~600 w (~900 tok) | `explore` (feeds next change) |

### Lane Matrix (Zero Bureaucracy Rule)

| Lane | PRD | TDR | ADR | System Design / C4 | Runbook |
|---|---|---|---|---|---|
| **`bug`** | No | No | Only if fix takes a one-way door | Only if boundary changed | Update if rollback/alert changed |
| **`fast`** | No | No | No | No | Only if deploy/ops changed |
| **`full`** | If new product bet | If multi-module / stateful | Required for every one-way door | Update living C4 if container/boundary changed | Required if production-facing |

---

## 4. Strict Templates (Copy-Paste Ready)

### 4.1 `docs/INDEX.md` (The Agent Router)

```markdown
---
doc_type: index
id: DOCS-INDEX
status: accepted
owner: <owner>
updated: YYYY-MM-DD
---

# Documentation Index

| Area / Code Path | Read First | Type | Status |
|---|---|---|---|
| Whole system | [system-design.md](architecture/system-design.md) | system-design | accepted |
| `src/auth/` | [ADR-0001-idp.md](decisions/ADR-0001-idp.md) | adr | accepted |
| `src/billing/` | [TDR-0003-webhooks.md](tdr/TDR-0003-webhooks.md) | tdr | accepted |
| Production ops | [runbooks/api.md](runbooks/api.md) | runbook | accepted |
```

### 4.2 PRD (`docs/prd/PRD-NNNN-<slug>.md`) — *Why & What (no implementation)*
1. **TL;DR (3 lines):** Problem, target user, expected outcome.
2. **Problem & Current Coping:** Evidence of pain (tickets, interviews, logs) + why buy vs. build was decided.
3. **Target Users & Jobs-to-be-Done:** Table of personas + primary job.
4. **Scope & Non-Goals:** Explicit V1 table (`In Scope` | `Explicitly Out of Scope` | `Later`).
5. **Success Metrics & Guardrails:** Leading metric, lagging production signal, guardrail metric (what must NOT regress).
6. **Constraints & Open Questions:** Deadlines, appetite, legal/privacy/WCAG limits.

### 4.3 TDR (`docs/tdr/TDR-NNNN-<slug>.md`) — *Technical Design Record (How)*
1. **TL;DR & Scope:** 3-line summary + link to PRD / `.workflow/changes/<id>/spec.md`.
2. **C4 / Sequence Diagram (Mermaid):** Exact component boundaries, trust boundaries, and hot path.
3. **Interfaces & Data Model:** Link to OpenAPI/JSON Schema/SQL migration + key invariants (`NOT NULL`, `UNIQUE`, idempotency keys).
4. **Test Seams:** Exact public boundaries where tests attach (endpoints, CLI commands, exported functions).
5. **Failure Modes & Blast Radius Table:**

   | Failure Mode | Likelihood | Blast Radius | Mitigation / Fail-Closed Behaviour |
   |---|---|---|---|
   | Dependency timeout | High | Single request | 3s timeout, fail closed, generic error + log |

6. **Rollout & Rollback Plan:** Expand–contract steps, feature flags, exact rollback command/criteria.
7. **Cost & Capacity Bounds:** Worst-case latency, rate limits, API/DB budget caps.

### 4.4 ADR (`docs/decisions/ADR-NNNN-<slug>.md`) — *One-Way Doors Only*
1. **Context (≤ 5 lines):** Facts and constraints forcing a decision now.
2. **Decision (1–2 lines, bold):** Exact choice taken.
3. **Options Considered (table):**

   | Option | Pros | Cons / Lock-in | Verdict |
   |---|---|---|---|
   | Option A | ... | ... | **Chosen** |
   | Option B | ... | ... | Rejected (reason) |

4. **Consequences & Reversal Cost:** What becomes easier, what becomes harder, and what it would take to reverse.
5. **Review Trigger:** Condition or date that warrants revisiting this decision.

### 4.5 System Design + C4 / Mermaid Rules (`docs/architecture/system-design.md`)
Always use **strict Mermaid** (never ASCII art, never unversioned screenshots, never > 25 nodes per diagram):
- **C4 Level 1 (System Context):** `flowchart LR` — Users/Actors → System → External Systems (with trust boundary `subgraph`).
- **C4 Level 2 (Containers):** `flowchart TB` — Web/CLI, API, Worker, DB, Cache, Queue, External Providers (label every edge with protocol + auth).
- **C4 Level 3 (Components):** Only for complex modules, in separate `c4-components-<area>.md`.
- **Dynamic flows:** `sequenceDiagram` for auth, payments, migrations, or async webhooks (show error/timeout `alt` branch!).
- **Data invariants:** `erDiagram` for core tables & cardinalities.
- **Lifecycle/State:** `stateDiagram-v2` for stateful entities (orders, approvals, jobs).

Example C4 L2 template (human-readable + ~90 tokens for agents):

```mermaid
flowchart TB
  user["User / Browser"] -->|"HTTPS (TLS)"| web["Web App (Next.js)"]
  subgraph trust["Trust Boundary: Server"]
    web -->|"Session cookie"| api["API Service"]
    api -->|"Parameterized SQL"| db[("PostgreSQL")]
    api -->|"Rate-limit counters"| redis[("Redis")]
  end
  api -->|"HTTPS + API Key + Spend Cap"| ext["External Provider"]
```

### 4.6 Runbook (`docs/runbooks/<service>.md`)
1. **Service Overview:** Owner, URL/host, dashboards, logs, secrets location (names only — **never values**).
2. **Deploy:** Exact commands + pre-flight checks.
3. **"It's Working If" Checks:** 3–5 concrete post-deploy observations (derived from `stip-explore` success signal).
4. **Rollback:** Exact reversible command + data safety check + max time to restore (RTO).
5. **Top 3 Failure Playbooks:** Symptom → Diagnosis command → Mitigation → Escalation.

### 4.7 Postmortem (`docs/postmortems/PM-YYYY-MM-DD-<slug>.md`)
1. **Summary & Impact:** Duration, users affected, severity, detection delay.
2. **Timeline (UTC):** Compact table (`Time | Event | Action`).
3. **Root Cause & Contributing Factors:** Blameless systemic analysis (5 Whys, not blame).
4. **Permanent Guardrails:** Table (`Action | Type (test/CI/alert/limit) | Owner | Stip Change ID`).

---

## 5. Anti-Patterns Refused by This Standard

1. **Duplicate prose:** Never copy `.workflow/specs/`, OpenAPI specs, or CLI `--help` into narrative docs — link them.
2. **Orphan docs:** Any doc missing from `docs/INDEX.md` or lacking YAML frontmatter is invisible to agents and decays immediately.
3. **Unlabeled status:** Mixing planned architecture with shipped behaviour misleads both onboarding engineers and coding agents.
4. **Mega-diagrams (> 25 nodes):** Split into C4 L1/L2/L3 so each diagram fits on one screen and costs < 200 tokens.
5. **Writing a TDR/PRD for a `bug` or `fast` lane:** Documentation weight must scale with blast radius and reversibility.
6. **Secrets or PII in docs:** Secret names and rotation paths belong in runbooks; values never do.

---

## 6. How Stip Enforces This Standard Automatically

- **`stip-bootstrap`**: scans docs + detects drift via `scan_project.py`, initializes `docs/INDEX.md` and `system-design.md` recommendation (`foundations` / `docs-alignment`).
- **`stip-explore`**: uses `docs/INDEX.md` to load only relevant `scope` docs; decides lane (`bug` / `fast` / `full`) and whether a PRD/TDR/ADR is warranted.
- **`stip-validate`**: links TDR/contracts/rollback path to `spec.md` `AC-n` criteria.
- **`stip-docs`**: updates the exact affected docs from verified observations, enforces ADR creation for one-way doors, runbooks + "it's working if" for production changes, and keeps `docs/INDEX.md` current.
- **`stip-archive`**: runs `org retro` across archived changes so recurring failures become permanent guardrails and postmortem follow-ups.

---

## 7. Adapting an Existing Project (With or Without Stip)

Existing repositories already have docs — sometimes valuable, sometimes stale or scattered. **Never wipe or rewrite everything in one blind pass.** Migrate progressively through one approved **`docs-alignment`** change.

### Entry Point

| Project State | How to Start |
|---|---|
| **Existing repo WITHOUT Stip** | Run `stip-bootstrap` (`scan_project.py` → `setup_stip.py` → record `.workflow/project.md`). Bootstrap proposes `docs-alignment` as the first change and rewrites nothing outside `AGENTS.md`/`.workflow/` until approved. |
| **Existing repo ALREADY on Stip** | Skip bootstrap. Run `scan_project.py --format markdown` to inventory current docs and drift, then open `stip-explore docs-alignment --extension content-design` (add `--extension software-architecture` if no `system-design.md`/C4 exists). |

### The 5-Step Non-Destructive Migration Playbook (`docs-alignment`)

1. **Audit & Triage every existing doc** (from `scan_project.py` output):
   - **Keep & index:** accurate doc in the team's preferred folder → add YAML frontmatter + link it in `docs/INDEX.md` (no need to move files if links would break).
   - **Fix in place:** accurate intent with stale commands/paths → verify commands against code and repair only what is false.
   - **Merge / Supersede:** overlapping or outdated docs → mark old file `status: deprecated` + `superseded_by: <path>` rather than deleting history.
   - **Archive:** obsolete brainstorms/specs → move to `docs/archive/` (excluded from `docs/INDEX.md` active table).
2. **Install the Agent Router first (`docs/INDEX.md`):** create [docs/INDEX.md](templates/INDEX.md) mapping every code area (`scope`) to its canonical doc. Even before upgrading a single doc body, agents immediately stop scanning the whole repo (**~70–80 % fewer doc tokens on day 1**).
3. **Backfill only the 2 highest-ROI living docs (if missing):**
   - `docs/architecture/system-design.md` (from [templates/SYSTEM-DESIGN.md](templates/SYSTEM-DESIGN.md)): 1 verified C4 L1/L2 Mermaid diagram + trust boundaries derived from **actual code & manifests**, not memory.
   - `docs/runbooks/<primary-service>.md` (from [templates/RUNBOOK.md](templates/RUNBOOK.md)): real deploy, rollback, and "it's working if" checks.
4. **Retroactive ADRs for active one-way doors only:** never fabricate PRDs or TDRs for already-shipped history. Write short retroactive ADRs (`retroactive: true`) **only** for irreversible choices still constraining the team today (primary DB, IdP, hosting, public API contract).
5. **Close with objective `AC-n` checks:**
   - `scan_project.py` reports **0 broken doc links / doc drift**.
   - Every active doc under `docs/` has valid YAML frontmatter and appears in `docs/INDEX.md`.
   - Every command cited in `README.md`, `CONTRIBUTING.md`, and runbooks was verified against the current repo.
   - `AGENTS.md` / `CLAUDE.md` contain zero conflicting rules.

### Ready-to-Use Templates

Copy directly from [`docs/templates/`](templates/):
- [INDEX.md](templates/INDEX.md) · [PRD.md](templates/PRD.md) · [TDR.md](templates/TDR.md) · [ADR.md](templates/ADR.md) · [SYSTEM-DESIGN.md](templates/SYSTEM-DESIGN.md) · [RUNBOOK.md](templates/RUNBOOK.md) · [POSTMORTEM.md](templates/POSTMORTEM.md)

