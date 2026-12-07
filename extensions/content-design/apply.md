# content-design — apply

## Method

1. **Start from the need.** Write the user need, the task and its trigger. Gather vocabulary from tickets, search logs and the existing UI.
2. **Decide form and placement before words**: inline hint, error, empty state, confirmation, documentation page, or a better default that needs no words.
3. **Draft in the real UI with real data**, writing all states together (empty, loading, error, success, no permission), paired with whoever owns the flow. The first slice puts real strings on the main path; later slices add error and empty states, then the docs page.
4. **Edit.** Cut, front-load, plain words, active voice, one idea per sentence, consistent terms; errors reuse their field's label.
5. **Review without participants, recorded as content review.** Read aloud; audit each error against its label; diff terms against the glossary; render the longest strings and expected translation growth; confirm accessible names read sensibly. Where strings live in a catalog, a test can assert that every key used exists and that no user-facing literal sits outside it.
6. **Test with readers when the risk warrants it**: a highlighter test, a cloze or paraphrase test, or task observation, through `user-research`.
7. **Ship with ownership**: strings in a source of truth, an owner, a review trigger, a translation status.

## Localisation-ready text

- Write each message as a whole sentence with named placeholders, because word order differs between languages and concatenated fragments cannot be translated.
- Route counts through the project's plural-aware message format, because many languages have more than two plural forms.
- Give translators context: a key that says where the string appears, and a description of each placeholder.
- Leave room for growth, because short labels expand the most; let layouts wrap.
- Keep words out of images and out of identifiers shown to people, so every visible word can be translated.

## Documentation by type (Diátaxis)

- **Tutorial**: a guided lesson that takes a beginner to a working result, where every step succeeds.
- **How-to guide**: steps toward a goal the reader already has, assuming competence.
- **Reference**: an accurate, complete description of the machinery, structured like the code.
- **Explanation**: background, reasons and trade-offs, read away from the keyboard.

Write one type per page and link between them: a README's quick start is a tutorial, a list of flags is reference.

## Surfaces

On the web and in apps, front-load. In terminal output, put the key line last, near the prompt where the eye lands; group repeated errors under one explanation; keep log-level detail behind a verbose flag. On small screens, cut words. Across devices, name gestures correctly (tap or click).

## Pitfalls, stated as practice

- When a flow confuses people, ask whether words are the answer before polishing them, because copy cannot fix a broken interaction; take it back to `ux-design`.
- When writing an error, make it specific, place it at the problem, phrase it as the fix and keep the person's input, because a vague error leaves people stuck.
- When the reader is upset, lower the register, because humour and "oops" read as insincere at an error.
- When a claim, number or instruction appears, trace it to the implementation or a source, because copy that contradicts behaviour is a bug.
- When a text ships, give it an owner and a review trigger, because help goes stale silently.
