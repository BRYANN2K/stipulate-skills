# content-design — check

## Review lens

Read the rendered flow as the person would, meeting each text at its moment, then read it aloud. Acceptable copy is correct and consistent. Good copy is the shortest text that lets the person act, uses their words, survives translation and long strings, and tells them what to do when something fails.

## Observations that count as evidence

- Content review records, labelled as agent content review with version and date: the read-aloud pass, the error-to-label audit, the glossary diff.
- Renders of every state's text in place, with the longest real strings and expected translation growth, at the narrowest width, and in the terminal where relevant.
- A pseudo-locale or expanded-string render showing no truncation and no hard-coded text.
- A check that every user-facing string comes from the catalog and that no message is assembled from fragments.
- Traceability from each claim or instruction to the code or a source.
- A tutorial or how-to guide followed step by step on a fresh setup.
- Reader tests (highlighter, cloze, paraphrase, task observation) when the contract calls for them, with participants and date.

Compliance with a style guide on its own, strings in a file nobody rendered, and the writer's confidence that it reads clearly show effort, not comprehension.

## The failure path to exercise

Content breaks where the person is stuck. Trigger each error and read whether it names the problem and the fix in the field's words; render each empty state; swap in the longest strings or a pseudo-locale; follow the how-to guide on a clean machine. The classic finding: the text follows the style guide, but readers still cannot tell how to correct their error.

## Candidate criteria

Shapes the contract can adopt as `AC-n`:

- At each step of the main task, visible text names the action and its object, and buttons describe their outcome with a verb.
- Every error names the problem and the fix in the words of its field label, appears next to the field, keeps the person's input, and matches word for word in any error summary.
- Each concept has one term across interface, errors, docs and notifications, and the glossary records it.
- Rendered with the longest real strings and expected translation growth, text keeps its meaning without truncation or overflow at the narrowest supported width.
- Messages are whole sentences with named placeholders, counts use plural-aware formatting, and no user-facing text is concatenated from fragments.
- Empty states say why they are empty and offer the next action.
- Every claim, number and instruction is traceable to the implementation or a cited source.
- Each documentation page serves one Diátaxis type, and each tutorial or how-to guide runs to completion on a fresh setup.
- Every delivered string has a source of truth, an owner and a review trigger.

## Limits

An agent can write, read aloud, audit terms, render long strings and follow its own instructions. It cannot know whether real readers understand: comprehension in the target audience needs participants, and translation quality needs native speakers. Such criteria stay `unverified` with that reason until the test runs. A recorded misunderstanding is a failure observation, not a pass.
