# content-design — check

## Review lens

Read rendered flow in context, then aloud. Acceptable copy is accurate and consistent; good copy is the shortest text letting people act in their words, surviving long/translated strings, and guiding recovery.

## Observations that count as evidence

- Dated, versioned agent review: read-aloud, error-to-label audit, glossary diff.
- In-place state renders with longest real strings and translation growth at narrowest width (and terminal).
- Pseudo-locale/expanded render: zero truncation or hard-coded text.
- Automated catalog-coverage check with zero fragment concatenation.
- Claims/instructions traced to code or cited source.
- Fresh-setup step-by-step run of tutorials/how-to guides.
- Dated participant tests (highlighter, cloze, paraphrase, task observation) when contracted.

Not evidence: style compliance alone, unrendered string files, writer confidence.

## Failure path to exercise

Trigger every error checking field-matched problem + fix, render empty states, inject longest strings/pseudo-locale, and run how-to steps on a clean machine—catching style-compliant copy that leaves readers stuck.

## Candidate criteria

- Main-task steps name action + object; buttons use verb + outcome.
- Errors state problem + fix in field-label words beside field, preserve input, match error summaries verbatim.
- One glossary term per concept across UI, errors, docs, notifications.
- Longest strings and translation expansion render without truncation/overflow at narrowest width.
- Whole sentences, named placeholders, plural-aware counts, no fragment concatenation.
- Empty states explain why and offer next action.
- Claims, numbers, instructions trace to code or source.
- One Diátaxis type per doc page; tutorials/how-tos complete on fresh setup.
- Every string has source of truth, owner, review trigger.

## Limits

Agents cannot prove comprehension or native translation quality; keep those `unverified` until real readers test them. Any misunderstanding is a failure observation.
