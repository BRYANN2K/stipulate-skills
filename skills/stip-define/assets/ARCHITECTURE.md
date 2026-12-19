# Architecture: <name>

<!--
How the product is built. The tech lead writes it before any build.
Agents read it and never change it: a builder who needs a change parks
with a question. Specs cite its sections by heading, for example
"ARCHITECTURE.md#data-model". How the team works day to day (conventions,
tests, what "done" means) belongs in AGENTS.md, not here.

Ready when:
- every MVP journey has a place in the layout;
- every outside service says what happens when it is down;
- every decision says what it rules out.
-->

## Stack

<!-- Languages, frameworks, runtime versions, and the package manager. -->

## Layout

<!-- Where each kind of thing goes, one line per folder. Builders follow it. -->

## Data model

<!-- The main entities, their key fields and relations, and where they are stored. -->

## Integrations

<!-- One line per outside service: what for, how to authenticate (the variable's name, never the secret), and what happens when it is down. -->

## Constraints

<!-- Performance, security, personal data, cost limits, supported platforms and browsers. -->

## Decisions

<!-- Decisions already taken, one heading each, so builders do not reopen them. -->

### <Decision>

- Context: <what forced a choice>
- Choice: <what was chosen>
- Why: <the main reason>
- Rules out: <what builders must not do because of it>

## Production

<!-- The environments, how a change reaches production, and how to roll back. -->
