# content-design — apply

## Method

1. **Start from need:** capture need, task, trigger; pull vocabulary from tickets, search logs, existing UI.
2. **Pick form first:** inline hint, error, empty state, confirmation, doc page, or a default needing no words.
3. **Draft all states in real UI with real data:** empty, loading, error, success, no-permission with flow owner (main path first, errors/empty next, docs last).
4. **Edit for clarity & localisation:** cut, front-load, plain active voice, one idea/sentence, glossary terms, label-matched errors; whole sentences with named placeholders (no concatenated fragments), plural-aware formats, translator context (location key + placeholder descriptions), wrapping layouts, zero text in images or visible IDs.
5. **Fit surface & Diátaxis:** front-load web/apps, trim small screens, match gestures (tap/click); terminals put key line last near prompt, group repeated errors, hide logs behind verbose flags. One Diátaxis type per page—tutorial (guided lesson, every step succeeds), how-to (goal steps assuming competence), reference (spec), explanation (trade-offs)—linked together.
6. **Review & test:** agent review (aloud, error-to-label audit, glossary diff, longest/expanded render, accessible names, catalog-key test banning literals); add `user-research` reader tests (highlighter, cloze/paraphrase, task observation) when risk warrants.
7. **Ship owned:** single source of truth with owner, review trigger, translation status.

Beginners ("An error occurred"): give 3-trait voice note + button/error/empty patterns; experienced teams: externalised strings, glossary diffs, house style/punctuation, one-time choices where guides disagree (contractions, apologies, dashes).

## Pitfalls

- Don't polish copy over broken flows; return interaction flaws to `ux-design`.
- Don't ship vague errors; state problem + fix beside field, keeping input.
- Don't use humour/"oops" at errors; lower register.
- Don't ship unverified claims/numbers/steps; trace to code or source.
- Don't ship help without owner and review trigger.
