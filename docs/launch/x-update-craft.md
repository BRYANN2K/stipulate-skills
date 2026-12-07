# X thread: the tech lead's craft update

Six posts. Post 1 carries the image and no link: links in the first post reduce reach on X. Pin post 2 as the first reply. Each post stays under 280 characters (X counts a link as 23).

Before posting:

- The scores come from one blind run per scenario; the eval page states the limits. Keep the word "small" in post 1.
- Approval is bound to the contract by the engine, but outside the Claude Code mod the agent records it. Keep the wording "before you approve", not "the model can't approve".
- Mentioning Matt Pocock's handle is your call. The image names his skills; the credit in post 6 is the minimum.

## 1/ (image: docs/mockups/stip-vs-matt.en.png, no link)

New in Stip: your coding agent now works like a tech lead.

It interviews you before it codes, slices the work end to end, writes the test first, and reviews the spec and the code separately.

Small blind test, before vs after: 26/40 → 34/40.

## 2/ (reply, pin it)

Install in your project:
npx github:BRYANN2K/stipulate-skills

Works in Claude Code, Codex and OpenCode.

Source, the eval and its limits: github.com/BRYANN2K/stipulate-skills

What changed ↓

## 3/

The interview asks numbered questions, each with a recommended answer:

the problem before the feature, how much time it's worth, the smallest useful version, one-way or two-way door, a premortem, and the signal you'll watch in prod.

"yes" accepts them all.

## 4/

Then: a walking skeleton first, thin vertical slices, red-green-refactor at agreed test seams, a two-axis review, and a runbook to deploy, verify and roll back.

A test is never weakened to make it pass.

## 5/

32 extensions now teach craft, not rules.

security-bughunting attacks your change like a pentester. New: software-architecture, identity-access, debugging-diagnosis.

The agent loads only the domains your change touches.

## 6/

The locks didn't move: nothing gets built before you approve the contract, every criterion needs evidence, and the archive commits exactly what was checked.

The interview, slices and 2-axis review are adapted from Matt Pocock's skills (MIT). Thanks Matt.

## After posting

Answer every reply during the first hour: replies are the strongest ranking signal on X. When someone asks for proof, link `docs/evaluations/2026-12-07-explore-before-after.md`.
