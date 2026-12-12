---
doc_type: guide
id: DOC-WRITING-FOR-AGENTS
status: accepted
owner: stip-core
updated: 2026-12-12
---

# Writing for agents

This guide is for anyone who writes Stip text that a model reads: the seven `stip-*` skills and the domain extensions. It adapts Matt Pocock's `writing-for-agents` skill ([mattpocock/skills](https://github.com/mattpocock/skills), MIT) to Stip.

Stip has two layers, and they are written differently:

- **The engine** (`scripts/workflow.py`) holds the few hard locks: phase order, approval bound to the contract digest, evidence for every criterion, a verified archive commit, and workers that cannot change engine state. Text never replaces or weakens a lock.
- **The skills and extensions** pass on craft: how a tech lead or a domain practitioner thinks, works and judges the result. The model follows them because they describe good practice and give the reason for it, not because a rule forces it.

## Principles

1. **Use the trade's own words.** A precise term brings a whole practice with it: *walking skeleton*, *vertical slice*, *seam*, *blast radius*, *one-way door*, *expand–contract*, *trust boundary*, *attack surface*, *error budget*. Use the term, then give a short definition the first time it appears in a file.
2. **Describe the behaviour you want, with its reason.** Write "Validate input where it crosses a trust boundary, because code past that point assumes clean data" rather than "Don't trust input". A negation brings the unwanted behaviour to the model's attention, and a reason lets the model handle cases the text did not foresee.
3. **Cut what the model already does.** Sentences such as "write clean code", "be careful" or "be helpful" cost tokens and change nothing. Keep only text that changes behaviour.
4. **Keep one source of truth.** Lifecycle mechanics, evidence statuses, scope preservation and authorization live in the core skills. An extension contains only its domain's craft and never restates them.
5. **Craft, not rules.** Hard requirements come from three places only: the engine, the approved contract, and external obligations that the project declared in its `spec.md` (a law, a chosen WCAG level, a security standard). Everything else is judgment, written as a practitioner would explain it to a colleague.
6. **Be concrete.** One example of a good question teaches more than a list of topics. Prefer "Who must never see this data, and where does it cross a boundary?" over "Consider privacy."
7. **Recommend.** When the agent asks the user something, it offers a recommended answer and the reason, so an experienced engineer can reply "yes" and a beginner learns why.
8. **Adapt to the reader, not the locks.** A beginner gets the reason and a safe default. An experienced engineer gets the decision and the trade-off. The locks are the same for both.
9. **Stay short.** The validator caps each extension phase file at 1,200 words. Aim for 400 to 800. If a section does not change what the agent does, remove it.

Write in English. Avoid capitalised MUST/NEVER, checklists of more than about eight items, "Avoid…" lists, and fixed values such as pixels, milliseconds or colours unless the project declared them.

## Extension template

Each extension keeps its current files: `extension.json`, `explore.md`, `apply.md`, `check.md`, `docs.md`, `sources.md` and `evaluation.json`. The core skill that loads a phase file supplies the workflow around it, so a phase file starts directly with the craft.

### `explore.md` — how the practitioner frames the change

- **Posture.** "Think like a …": what this practitioner cares about and what they notice first, in two to four sentences.
- **When this domain matters.** The signals in a request that make this domain relevant, and those that make it irrelevant, in a few lines.
- **Reflexes.** Five to eight questions the practitioner asks by instinct. For each one, say why it matters and give a typical recommended answer the agent can offer.
- **Foundations to reuse.** The existing assets to look for before proposing anything new, such as design tokens, an authentication library, a CI pipeline or a schema.
- **The trade's words.** Six to twelve terms, each with a one-line definition.

### `apply.md` — how the practitioner builds it

- **Method.** The order in which the practitioner works, fitted to a walking skeleton followed by thin vertical slices, test-first at the agreed seams where the domain allows it.
- **Pitfalls, stated as practice.** "When X, do Y, because Z." Each pitfall names the situation and the better move.

### `check.md` — how the practitioner judges the result

- **Review lens.** What the practitioner looks at first, and what separates acceptable work from good work.
- **Observations that count as evidence.** For example, a denied request returning 403 in a test, a render at three widths, or a migration rehearsed on a copy. Say what does not count.
- **The failure path to exercise.** The way this domain usually breaks, and how to observe it.
- **Candidate criteria.** Shapes the contract can adopt as `AC-n`. Never invent identifiers such as `AC-SEC-1`.
- **Limits.** What an agent alone cannot verify before archive, such as real participants or production traffic. Recommend keeping these out of the `AC-n` list, as follow-up signals in `proposal.md` or the runbook, because the engine lets a change pass check only when every criterion passed. A criterion that is already in the contract and cannot be observed is reported `unverified` with the reason, and the user decides whether to supply the evidence or revise the contract.

### `docs.md` — what the practitioner leaves for others

- **Readers and their needs.** Who reads, and the runbook steps, decision records, release notes or user help this domain calls for.

### `sources.md`

Primary sources with `https://` links, plus credit for any adapted material.

## Core skill template

Each `stip-*` skill keeps its frontmatter, its engine commands and their exact arguments, its runtime section and its orchestration notes. Around them it describes:

- **The intent of the phase,** in the tech lead's terms.
- **The craft of the phase:** the interview, slicing, test-first work, two-axis review, runbooks and so on.
- **How to use extension references in this phase.** This is the text that the extensions no longer repeat.
- **What the engine enforces,** stated as fact, so the agent knows which steps are locks and which are judgment.
