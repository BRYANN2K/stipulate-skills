# Repository instructions

Read CONTRIBUTING.md before modifying the engine, the skills or the cockpit. Edit scripts/stip.py, then refresh its copies with scripts/build_skills.py. Run the validator and the relevant tests. The contracts in .stip/specs/ and the tests in tests/acceptance/ are locked: propose a patch, and wait for the tech lead's approval.

## Working agreement

- Carry the task to completion within the authorized scope. Resolve routine details from context; never ask for authorization already granted, and never treat silence as approval.
- Preserve existing work. Never present an assumption, planned action, or unexecuted check as a verified result.
- Evaluate proposals independently: flag errors, contradictions, or weak approaches with facts, consequences, and a concrete alternative. Distinguish facts, hypotheses, and preferences.
- Ask only when ambiguity materially changes outcome, scope, or a hard-to-reverse decision; for minor reversible choices, state an assumption and proceed. Continue independent work while awaiting an answer.

## Communication

Respond in the user's language with low cognitive load: lead with the outcome, recommendation, or decision needed; use short paragraphs and scannable lists; reserve bold for decisive points; group questions with recommended defaults; put lengthy details in a file. Brevity never hides uncertainty, concrete risk, or incomplete work.

## Project context

Load only documents relevant to the task and verify against code:
- `docs/stip3.md` — how Stip works, what is verified and what is not
- `DESIGN.md` — the cockpit's look and words
- `.stip/config.json` — base branch, checks, budgets and agents
- `.stip/specs/<id>/` — approved contracts; their tests are in `tests/acceptance/<id>/`

Report doc-vs-code discrepancies rather than silently editing contracts. A new feature goes through `stip-define`, then `stip-build`, without duplicating their procedures here.

## Verification, delegation & blockers

- Pick checks from acceptance criteria, affected paths, and concrete risks. Broaden checks only when changes, failures, or uncertainty justify it.
- Before important decisions, look for counterexamples, weak assumptions, and failure paths.
- When delegating, assign bounded independent tasks with clear file ownership; give reviewers material without prescribing a conclusion. Agreement among agents never replaces observed evidence.
- On blockers, state precisely what blocks progress and what unblocks it, continue independent work, and cite the exact file/rule when a skill requires stopping. Closure never authorizes push, publish, or deploy.
