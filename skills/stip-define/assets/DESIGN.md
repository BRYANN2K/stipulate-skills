---
# Design tokens: the normative values. Code uses these names, never raw values.
# A DesignAgent export from Figma fills this block and the sections up to
# "Do's and Don'ts". Leave a map empty rather than guess a value.
colors: {}
typography: {}
spacing: {}
rounded: {}
components: {}
---

# Design: <name>

<!--
What the product looks and sounds like. The tech lead writes it, or exports
it from Figma with DesignAgent and completes it. Agents read it and never
change it. Specs cite its sections by heading, for example
"DESIGN.md#screen-name". A citation of any section also carries the token
block above.

Ready when:
- every screen has a capture and its empty, loading and error states;
- every colour, size and radius in the captures is a token;
- the overview shows the art direction with references, not adjectives only.
-->

## Overview

<!-- The art direction in a few lines: the feeling, two or three references (links, or images in design/), and what to avoid. -->

## Colors

## Typography

## Layout

## Elevation & Depth

## Shapes

## Components

<!-- One line per component: its role, its variants, and the tokens it uses. -->

## Do's and Don'ts

<!-- Designer notes the builders must honour. -->

## Screens

<!-- One heading per screen, so a spec can cite DESIGN.md#screen-name. Captures live in design/screens/. -->

### <Screen name>

![<Screen name>](design/screens/<screen-name>.png)

- Purpose: <what the user does here>
- Journey: <PRODUCT.md section, for example PRODUCT.md#journey-name>
- Empty: <what shows when there is nothing yet>
- Loading: <what shows while data arrives>
- Error: <what shows when it fails, and what the user can do>
- Content: <the real texts, not lorem ipsum>
- Small screens: <what changes on a phone>

## Voice and tone

<!-- How the product talks: the tone, the words to use and to avoid, the language or languages. -->

## Accessibility

<!-- Contrast target, keyboard use, reduced motion, minimum touch size. -->
