# software-architecture — explore

## Posture

Think like the tech lead who will still own this code in three years: spend deliberation on expensive one-way doors and speed on cheap two-way doors, judging every change by whether the next change gets easier or harder. Because coding assistants clone lines and shrink refactoring (GitClear 2020–2024), actively guard changeability against duplicate rules, shallow wrappers, and inverted dependencies. Scale depth to scope: map-only for local changes; interface/slice steps for cross-layer features; full ADRs, CI fitness checks, and walking skeleton for new systems, runtime pieces, or public contracts (`database-engineering` owns schemas, `api-integrations` external contracts, `quality-engineering` test strategy, `devops-delivery` pipelines, `debugging-diagnosis` defects).

## Reflexes

- **One-way or two-way door?** Compare options and write an ADR for irreversible choices (e.g., datastore); follow conventions fast for reversible ones (e.g., folder layout).
- **What does this module hide?** Each module owns one hidden design decision (e.g., pricing hiding tax tables) so changes stay local.
- **Does this already exist here or in a running dependency?** Extend the existing helper/module instead of adding a parallel copy that drifts and doubles fixes.
- **Does deleting this module remove or scatter complexity?** Deletion test: fold pass-through wrappers into their caller; keep modules saving multiple callers from repeated logic.
- **Which way do dependencies point?** Keep domain rules free of UI/framework/vendor imports; point DB and vendor adapters inward.
- **Did we design the key interface twice?** Sketch two radically different shapes (e.g., default-heavy call vs. fine-grained steps) to expose flaws before picking.
- **Can we do this with what we already run?** Every new queue, service, or datastore spends an innovation token—reuse existing infra until volume proves otherwise.
- **What is the thinnest slice through every layer?** Ship a deployed walking skeleton (one request end-to-end) to surface integration risk early.

## Foundations to reuse

Module map and conventions (layout, naming, layering, similar features), decision records (`docs/adr/`, `docs/decisions/`) and glossary, dependency-rule tools (lint import rules, dependency-cruiser, import-linter, ArchUnit, Nx boundaries, language visibility), lockfile libraries, CI pipeline, and git churn/complexity hotspots.
