# promote-qa: run the promotion QA in burner and report it in the PR

## Why
Promoting dev to staging is the tech lead's decision, taken on the promotion pull request (`stip.py promote`). It is the moment the design reserves for the costly QA: personas on the journeys, conformance to DESIGN.md, accessibility (docs/design-cockpit-burner.fr.md, phase 5). sbx-burner now has those recipes (`ux/persona-walkthrough`, `ux/design-conformance`, `qa/a11y`), and qa-run taught the engine to run a recipe and read its report. What is missing is running them on the exact commit being promoted and putting the result where the decision is made. Without it, the tech lead promotes on the specs' own evidence only.

## Scope
- `.stip/config.json` may carry `qa_promote`: `{"recipes": ["qa/a11y", "ux/persona-walkthrough", ...], "command": "<start the app>", "port": <n>, "health": "/<path>"}` (`health` optional). Recipe ids follow the rule of spec.json `qa`.
- `stip.py promote <target> --qa` runs the promotion QA, with or without `--dry-run`:
  - It checks the source branch's commit (the one being promoted, as compared by promote) out in a detached worktree, `.stip/worktrees/promote-<target>`, and removes that worktree when the QA ends, also when it fails.
  - For each recipe, in order, it runs the same QA run as qa-run (same `burner run` call, `--events -`, report reading, a failure must reproduce on a second run, `unavailable` without burner, `error` without a report), with `--target-app` the frozen worktree, `--app-cmd`, `--app-port` and `--app-health` from `qa_promote`, `--runs-dir .stip/state/promotions/<target>/runs`, and one `--prompt-file` for each of `PRODUCT.md` and `DESIGN.md` that exists at that commit, instead of the try block.
  - The promotion body gains a `## QA at promotion` section, before `## Before you merge`: the short commit, the rule (a failure counts when it reproduces; `ux/` recipes only inform), then a table `| Recipe | Result | Counts | Effect |` with one row per recipe: the state, `<p> passed, <f> failed, <b> blocked`, and `informs` for a recipe of the `ux` category or `can block` otherwise. The checklist gains `- [ ] No QA recipe that can block has failed, or you know why it may.`
  - `--json` gives `qa`: the list of results (same items as a spec's `qa`, plus `effect`), and `qa_commit`.
- Without `--qa`, promote calls no burner, and its body and JSON are as today (`qa` is `[]` and `qa_commit` null in the JSON).
- `--qa` without `qa_promote`, or with a `qa_promote` that has no recipe, no `command` or no `port`, exits 1 with the reason and opens or changes nothing.
- When there is nothing to promote, `--qa` runs nothing.
- skills/stip-define/assets/PRODUCT.md gains, under `## Users`, a persona template: `### Persona: <name>` with goal, digital ease, device, accessibility needs, patience and language. skills/stip-define/SKILL.md says personas live there and feed the promotion QA.
- docs/stip3.md explains `qa_promote`, `promote --qa`, the frozen commit, what can block and what informs, and moves "QA at promotion" out of its "Not yet built" line.

## Out of scope
- Running the promotion QA on a schedule, or by itself on each promote.
- Blocking the merge: the promotion pull request stays the human's to merge.
- The cockpit view of promotion QA.
- QA from staging to main.

## Acceptance criteria (EARS)
- AC-1: When the human runs `promote staging --qa --dry-run` with `qa_promote` set, the system shall run `burner run <recipe>` for each recipe in order, with `--target-app` a worktree at the source commit, `--app-cmd`, `--app-port`, `--events -`, and a `--prompt-file` for PRODUCT.md and for DESIGN.md when they exist at that commit.
- AC-2: The promotion body shall carry `## QA at promotion` with the short commit and one row per recipe giving its state, its counts and `informs` for a `ux/` recipe or `can block` otherwise, and the checklist line about failed recipes.
- AC-3: When a recipe fails twice, the system shall show it `failed`; when burner is missing, it shall show each recipe `unavailable` and still print the body.
- AC-4: If `--qa` is given without a usable `qa_promote`, then the system shall exit 1 with the reason and call no burner.
- AC-5: When promote runs without `--qa`, the system shall call no burner and its body shall have no QA section.
- AC-6: When the QA ends, the system shall have removed the frozen worktree, also after a burner error.
- AC-7: When a tool runs `promote staging --qa --dry-run --json`, the result shall carry `qa` with `effect` per recipe and `qa_commit`.
- AC-8: When a reader opens docs/stip3.md, skills/stip-define/SKILL.md and the PRODUCT.md template, they shall find `qa_promote`, `promote --qa`, what informs and what can block, and the persona template.

## Builders' latitude
- Decide alone: how qa-run's runner is shared, internal names, wording, unit tests under `tests/`.
- Park: a change to qa-run's behaviour for specs, to the promotion title, or to the existing body lines; any change to an acceptance test.

## Risks and rollback
- The promotion QA takes long (several sandboxed agent runs): it runs only with `--qa`.
- A persona's frictions are a model's opinion: they are labelled `informs` and never fail the promotion.
- Rollback: revert the merge; promote without `--qa` behaves as before.
