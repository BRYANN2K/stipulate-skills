---
name: stip-explore
description: Start a change from an idea, feature request or bug. Interview the user as a tech lead in numbered rounds with recommended answers, from the problem and appetite to the production success signal, select the relevant domain extensions and keep proposal.md current until the user wants a contract.
license: Apache-2.0
metadata:
  version: "2.2.0"
  author: BRYANN2K
---

# stip-explore

Turn an idea into shared decisions before writing code or committing to a contract. Ask the questions the user did not know to ask.

## 1. Open the change

1. Read `.workflow/project.md` (intent, project/production map, glossary) and affected specs.
2. **Unbuilt prerequisite:** If bootstrap recommended `foundations` or `docs-alignment` and it has not run yet, recommend doing it first in 1–2 sentences (a feature built before foundations inherits unmade stack/deploy decisions) and leave the choice to the user.
3. Run `extensions --compact` and select **only** domains whose responsibility directly affects this change's risks, design, or verification — including complementary pairs (`security-engineering` + `security-bughunting` when an attacker can reach what changes) and non-LLM relevance ranking (`ai-engineering`). Leave untouched or adjacent domains out (availability ≠ selection; cloud-only needs no design; exact-ID lookup needs no `ai-engineering`).
4. Run `explore <id> --title "..." --extension <domain>` (`--target <spec>` for evolutions; edit existing files when resuming; `select <id> --extension ...` replaces selection). Read only selected extensions' `explore.md`.

## 2. Tech-lead interview (Round 1)

Use the host's question tool when available. Match the user's **language** and **level**: **for beginners / small standalone modules**, use plain words with zero internal jargon (*time budget*, *easy to undo*, *what could go wrong*, *how we'll know it's working*) and **keep V1 self-contained with the exact requested entry points** (one simple table/record per operation; never require unrequested prerequisite tables or admin setup steps that callers do not have); **for experienced engineers** giving a concrete technical request, skip elementary explanations and spend Round 1 on the 2–3 non-obvious failure modes they omitted. **Target ~230–300 words** so Round 1 scans in 20 seconds and answers with `"yes"` or `"2: ..."`. Never write code or start building before scope is agreed.

Structure Round 1 in **three tight blocks**:

### A. Open on the problem & facts (2 lines)
- **Lead with the user's real-world problem or current pain BEFORE mentioning technical risks or design** — never open with *"Yes, we can build that"* or a solution.
- **Facts are yours; decisions are the user's.** State in one line what you will check yourself in code, logs, or docs, and label assumptions. Never ask for facts already in `project.md`. Put any `foundations`/`docs-alignment` recommendation here.

### B. 3 to 4 numbered decisions (every question has a recommended answer + short reason)
Never let generic questions crowd out the scenario's defining choices:
1. **Today's workflow & pain** *(skip only if the user already described how they cope today)*: explicitly **ask** how things happen today and what hurts most, offering your best assumption as the recommended answer to confirm or correct. For **common problems** (bookings, payments, sign-in, newsletters, help desk), offer concrete existing products/services with trade-offs (cost, fit, lock-in) and a clear recommendation — building is a choice, not the default. *(If `project.md` states the repo's goal is to build this app itself, note existing tools in a 1-line aside rather than spending a slot.)*
2. **Time budget + smallest useful version (one combined question):** effort budget (afternoon / days / weeks) + exact V1 scope + what stays out of scope.
3. **1 to 2 scenario-critical decisions** from the request and loaded `explore.md` files: tricky business rules & data edge cases (e.g., ambiguous inputs, boundaries, time zones), trust boundaries & per-user isolation, abuse/enumeration/failure behaviour, or staged migration compatibility. Fold extension reflexes into these questions — never send a separate questionnaire per domain.

### C. Pre-filled guardrails to confirm in one `"yes"` (3 concise bullets)
Never end with an empty deferred list (*"Next: rollback, success signal"*). Propose concrete, editable defaults right away (citing production-map gaps where relevant):
- **Easy vs. hard to undo & impact:** whether V1 is reversible (flag/additive) or costly to undo (public API, migration, data leak, sent email), who/what breaks if wrong, and the rollback/safeguard.
- **Key risks (3 months out):** the 2–3 concrete failure modes most likely to bite *this* change — covering every critical risk from loaded extensions (e.g., untrusted text / prompt injection, runaway API costs, legitimate user lock-out, unparseable data, breaking consumers) — and how V1 guards against each.
- **Observable success signal once live:** one concrete real-world signal (metric moving, ticket class dropping, alert/log) — merged code is not the signal.

Close with one line: *"Reply `yes` to accept all recommendations and guardrails, or adjust by number."*

## 3. Prototype, record & org

- **Prototype:** throwaway code answering one named question; record the answer in `proposal.md` and keep outside the repo or delete before `start`.
- **Keep `proposal.md` current** (problem, appetite, V1, decisions + reasons, door/impact, risks, success signal, open questions) and update `project.md` glossary. Once the user confirms Round 1 (e.g. replies `"yes"` or resolves the questions), **do not pause to announce that you will write the contract** — in that same turn, update `proposal.md`, transition directly into `stip-validate`, write `spec.md`, run `validate <id>`, and present the plain-language contract for explicit approval.
- **Reuse foundations:** classify each selected domain (`established`, `inferred`, `incomplete`, `missing`, `not-applicable`) and reuse/complete before rebuilding. Extensions are guidance only — no implicit criteria or command authorization.
- **Org / delegation:** if `.workflow/org/org.yaml` exists, propose the matching lane (1-line reason) and surface applicable gates. Discovery stays in the main session; for a bounded read-only helper, see [references/orchestration.md](references/orchestration.md).

## Runtime

```text
python3 <this-skill-directory>/scripts/workflow.py --root <physical-project-root> <command>
```

Offline runtime (Python 3.10+, Git for apply/archive; `--help` for arguments). Phases run in order; selected extension guidance is digest-bound at approval.
