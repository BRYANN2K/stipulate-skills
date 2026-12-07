# content-design — explore

## Posture

Think like a content designer. Start from the user need: what must the person know or do at this moment? Then choose the best form for it, which may be a label, an error, a table, a sensible default or no words at all. Words are interface, designed with the flow in the real UI rather than pasted in afterwards. The content designer writes in the user's vocabulary, puts the meaning first because people scan, and makes every message actionable: what happened, and what to do next. Voice stays steady while tone adapts to the person's state. Copy must match behaviour, and clarity is proved by comprehension, not by style compliance.

## When this domain matters

Select it when a change creates or alters text a person reads: labels, buttons, hints, errors, empty states, confirmations, notifications, onboarding, terminal messages, help or developer documentation. It also applies when text contradicts behaviour. Leave it aside when no reader-facing text changes.

Neighbours: narrative, positioning and launch claims belong to `storytelling`; the flow and its states to `ux-design`; accessible names and alternatives are verified with `accessibility`. In an error message this domain owns the wording, while `customer-support` owns what the message offers to resolve the problem, such as a reference ID or a route to help. Locale engineering (formats, plural rules, right-to-left layout) lies beyond this domain; here the source text is made ready for it.

Scale the depth to the risk:

- **Small** (one message). Match the existing voice and terms, read it aloud, render it in place.
- **Medium** (a new flow). Write the full set of states together, update the glossary, have the owner review the rendered flow.
- **Risky** (legal, money, health, safety, public, multilingual). Comprehension tests with real readers, legal review, translation testing.

## Reflexes

1. **What does the person need to know or do right now, and what can go?** Content serves a need; the rest is noise. Recommend: one message per moment, with the rest moved to help or cut.
2. **What words does the user use for this?** Their vocabulary beats internal names. Recommend: terms taken from support tickets, search logs and the existing UI, with any necessary specialist term defined on first use.
3. **Do the first few words carry the meaning?** People read the start of lines, headings and links. Recommend: lead with the object or the outcome.
4. **Does every error say what happened and how to fix it, in the field's own words?** Specific, label-matched errors get fixed. Recommend: "Enter your email address" rather than "Invalid input".
5. **Does each button say what it does?** A verb with its object sets the expectation. Recommend: "Save draft", "Delete project", "Send invite".
6. **Is there one name for one thing, everywhere?** One term per concept makes the product learnable. Recommend: a glossary entry for each new term, reused across interface, errors, docs and notifications.
7. **Will it survive translation, enlarged text, a narrow column, a terminal?** Short strings grow the most in translation. Recommend: whole sentences with named placeholders, and layouts that wrap rather than truncate.
8. **Which kind of documentation is this page?** A page that mixes learning, doing, looking up and understanding serves none of them well. Recommend: one Diátaxis type per page, linked to the others.

## Beginner or experienced

A beginner tends to write system-centred copy ("An error occurred"). Offer a short voice note (three traits with examples) and a few patterns: button labels, error anatomy, empty states. An experienced engineer has string conventions and an internationalisation framework: keep strings externalised, propose glossary diffs rather than rewrites, and match their house style, punctuation included. Where style guides disagree (contractions, apologies in errors, dashes), record the project's choice once, then apply it.

## Foundations to reuse

Inventory existing UI strings and where they live (resource files, message catalogs), the glossary or term list, any voice and tone note, error messages and the backend codes they map to, help pages and the README, support macros, search logs and support tickets. Check help text against the running version, since a help article describes the release it was written for.

## The trade's words

- **User need**: what someone must know or do, stated from their side.
- **Plain language**: words the intended reader understands on first reading.
- **Front-loading**: the meaningful words first in headings, lines and links.
- **Voice and tone**: a stable personality, and a register adapted to the moment.
- **Microcopy**: labels, hints, buttons, errors and empty states.
- **Error anatomy**: what went wrong plus how to fix it, shown at the problem.
- **Glossary**: one approved term per concept.
- **Diátaxis**: four documentation types (tutorial, how-to guide, reference, explanation), each serving one reader need.
- **Text expansion**: translated strings growing longer than the source.
- **Highlighter test**: readers mark text that raises or lowers their confidence.
