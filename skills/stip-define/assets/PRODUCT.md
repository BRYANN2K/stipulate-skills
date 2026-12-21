# Product: <name>

<!--
What the team builds, and why. The tech lead writes it before any build.
Agents read it and never change it. Specs cite its sections by heading,
for example "PRODUCT.md#export-my-links".

Ready when:
- every MVP journey has a goal, its steps and a success signal;
- every journey names its screens in DESIGN.md;
- everything the first version leaves out is listed under "Out of scope".
-->

## Problem

<!-- Who struggles, when, and what they do today instead. Three lines at most. -->

## Users

<!-- One line per kind of user: who they are, what they want, what they already know. -->

<!--
Then one persona per kind of user worth testing as. The promotion QA (`stip.py promote <target> --qa`)
gives this file to an agent that walks the MVP journeys as each persona, so write what changes how
that person uses the product.
-->

### Persona: <name>

- Goal: <what this person comes to get done, in their words>
- Digital ease: <low, medium or high, and what they are used to>
- Device: <phone, laptop, shared computer, screen size, connection>
- Accessibility needs: <screen reader, keyboard only, large text, low contrast vision, or none known>
- Patience: <how long they try before they give up, and what makes them leave>
- Language: <the language they read, and the words they would not understand>

## MVP

<!-- The journeys of the first version, in build order. One heading per journey, so a spec can cite it. -->

### <Journey name>

- Goal: <what the user wants to get done>
- Steps: <the main path, in a few steps>
- Success signal: <what you observe when it works for a real user>
- Screens: <DESIGN.md sections, for example DESIGN.md#screen-name>

## Out of scope

<!-- What the first version deliberately does not do. A builder who needs one of these parks with a question instead of adding it. -->

## Success signal

<!-- How you will know in production that the product works: one or two measures, with a target. -->

## Glossary

<!-- Domain words, spelled the way the code and the interface must use them. -->

| Term | Meaning |
|---|---|
