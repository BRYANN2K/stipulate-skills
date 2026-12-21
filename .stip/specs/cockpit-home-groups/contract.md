# cockpit-home-groups: group the home's list as the design shows

## Why
DESIGN.md shows the home with one list, in groups: what needs you, what builds, what waits, what is merged. The cockpit draws a VIEW column instead, with six filters, and a SPEC column that lists one filter at a time. To see what builds while a PR waits for you, the tech lead switches views. With 20 specs, the default view hides most of the project. The home should show the whole state at a glance, as designed.

## Scope
- The home's VIEW and SPEC columns become one list in groups:
  - `NEEDS YOU`: each item of `needs_you`, with its reason and its PR number;
  - `BUILDING`: specs that build, and PRs whose CI still runs, shown as `CI k/n`;
  - `WAITING`: approved specs that have not started, with what they wait for, in the engine's words (`detail`);
  - `DRAFTS`: drafts not in `NEEDS YOU`, hidden when there is none;
  - `MERGED`: merged specs, the latest first.
- An empty `NEEDS YOU` says `nothing waits for you`, and another empty group says `none`.
- `↑↓` move through every group and skip the group titles. `←→` do nothing on the home. The detail column and every other key stay as they are.
- `packages/cockpit/README.md` describes the groups.

## Out of scope
- The header and the detail column.
- The other screens.

## Acceptance criteria (EARS)
- AC-1: When the home shows a project, the list shall show the group titles `NEEDS YOU`, `BUILDING`, `WAITING` and `MERGED`, in this order, each spec under its group, and no `VIEW` column.
- AC-2: The list shall place: every item of `needs_you` under `NEEDS YOU`; a spec that builds or resumes, or a PR not in `needs_you`, under `BUILDING`; an approved spec not started under `WAITING`, with the engine's `detail` that says what it waits for; a draft not in `needs_you` under `DRAFTS`; a merged spec under `MERGED`.
- AC-3: If a group is empty, then the list shall show `nothing waits for you` under `NEEDS YOU`, `none` under the other groups, and no `DRAFTS` title.
- AC-4: When the human presses `↓`, the cursor shall go to the next spec, from one group to the next, without stopping on a title; the detail shall show the selected spec; `→` then `↓` shall select the second item, as before.
- AC-5: `packages/cockpit/README.md` shall name the groups `NEEDS YOU`, `BUILDING`, `WAITING`, `DRAFTS` and `MERGED`.

## How it is tested
- AC-1: The groups in order
  1. A fake engine with one spec in each state: a PR that needs you, a spec that builds, one that waits, one merged.
  2. Open the home.
  → NEEDS YOU, BUILDING, WAITING and MERGED come in this order, each with its spec; there is no VIEW.
- AC-2: Each spec in its group
  1. The same project, plus a PR whose CI runs (not in needs_you) and a draft.
  → The PR with a running CI is under BUILDING; the waiting spec shows what it waits for; the draft is under DRAFTS.
- AC-3: Empty groups
  1. A project with only a merged spec.
  → NEEDS YOU says "nothing waits for you", BUILDING and WAITING say "none", and there is no DRAFTS.
- AC-4: Moving through the groups
  1. Press down once, then twice, from the first item.
  → The detail shows the spec under BUILDING, then the one under WAITING; right then down selects the second item.
- AC-5: The README
  1. Read packages/cockpit/README.md.
  → It names the five groups.

## Builders' latitude
- Decide alone: the list's width, how a long list scrolls, the order inside a group (except MERGED), internal structure inside the owned files.
- Park: a change to the header or the detail, a new key, a change to the engine.

## Risks and rollback
- A project with many merged specs makes a long list; it scrolls with the cursor.
- Rollback: revert the merge.
