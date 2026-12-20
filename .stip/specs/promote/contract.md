# promote: Promotion PRs, stip.py promote staging and main

## Why
Stip 3 ends at "merged on the base branch". The path to production (base → staging → main) is still done by hand: Bryan has to work out which specs landed since the last promotion, whether each one was tried, and write the PR himself. The vision is that he approves promotions, not that he assembles them. A promotion PR that lists exactly the specs it carries, with their criteria and whether a human tried them, turns the promotion into one informed decision. It is also the hook where the costly QA (personas, design, a11y) will plug in later.

## Scope
- `stip.py promote <target>` where `<target>` is one of the config's `promotion` branches (default `["staging", "main"]`). The source is the branch below it in the chain base → staging → main: the base for the first promotion branch, the previous promotion branch otherwise.
- With an `origin` remote, promote fetches it and compares `origin/<source>` with `origin/<target>`. Without one, it compares the local branches.
- The specs carried are the ids under `.stip/specs/` in the source tree that are not in the target tree, in the order they were merged on the source.
- The PR body lists, one line per spec (a table row): id, title (from its spec.json), number of criteria, and its try record read from `.stip/state` when it exists: `tried by the human`, `merged without a try: <reason>`, or `no try record` (no state, or neither event). It also gives the number of commits (`git rev-list --count target..source`, the count only, not the commit list) and a short "Before you merge" checklist that names the `stip-verify` check.
- `--dry-run` prints the title and body and calls no gh.
- Without `--dry-run`, it needs an `origin` remote. It looks for an open PR from source to target (`gh pr list --head <source> --base <target> --state open --json url`). If there is one, it updates its body (`gh pr edit <url> --body-file -`); otherwise it creates one (`gh pr create --base <target> --head <source> --title "promote: <source> → <target>" --body-file -`). It prints the PR URL and appends a line of type `promotion` to the events stream, with `url`, `source`, `target` and a null `run_id`.
- Nothing to promote (no commit in target..source): it says so, exits 0 and calls no gh.
- `--json` prints `{"schema_version": 1, "source", "target", "commits", "specs": [{"id", "title", "criteria", "try"}], "pr": url or null}`; it can be combined with `--dry-run`.
- promote never merges, never pushes and never creates a branch. Merging a promotion PR stays the human's act on GitHub.
- docs/stip3.md gains a section `## Promotion` explaining the chain, the command, the body and the fact that merging is the human's.
- In docs/stip3.md, the "Not yet built" line no longer lists `dev` → `staging` → `main` promotion.
- The copies of the engine are regenerated (`python3 scripts/build_skills.py`).

## Out of scope
- Creating the staging or main branch, pushing, merging, tagging, releasing or deploying.
- QA at promotion (personas, design conformance, a11y): a later spec adds it to this body.
- The cockpit screen for promotions.
- Promoting a subset of specs (cherry-picking).

## Acceptance criteria (EARS)
- AC-1: When a user runs `stip.py promote staging --dry-run` after specs were merged on the base, the system shall print a PR title `promote: <base> → staging` and a body listing each carried spec with its title and criteria count, plus the commit count, and call no gh.
- AC-2: When the base has nothing that staging lacks, the system shall say there is nothing to promote, exit 0 and call no gh.
- AC-3: When a user runs `stip.py promote main`, the system shall use staging as the source and list only the specs that main lacks.
- AC-4: When the body lists a spec, the system shall show `tried by the human` for a spec tried with `try --run`, `merged without a try: <reason>` for one accepted with `--untried`, and `no try record` otherwise.
- AC-5: When a user runs `stip.py promote staging` with an origin remote and no open promotion PR, the system shall run `gh pr create --base staging --head <base>` with the body on stdin, print the PR URL, and append a `promotion` line with its URL to the events stream.
- AC-6: When an open promotion PR already exists, the system shall update its body with `gh pr edit <url> --body-file -` and create no new PR.
- AC-7: If the target is not a promotion branch, or the target or source branch does not exist, then the system shall exit 1 with a message naming the valid targets or the missing branch, and call no gh. If there is no origin remote without `--dry-run`, the system shall exit 1 and suggest `--dry-run`.
- AC-8: When a tool runs `stip.py promote staging --dry-run --json`, the system shall print the versioned result with `schema_version` 1 and `pr` null.
- AC-9: When a user reads docs/stip3.md, the section `## Promotion` shall explain `stip.py promote`, the base → staging → main chain, `--dry-run`, and that merging the promotion PR is the human's act.

## Builders' latitude
- Decide alone: the exact body layout beyond the listed facts, the wording of messages, internal names, unit tests under `tests/`.
- Park: pushing or merging anything, creating branches, any change to `accept`, `verify` or `status --json`, any new dependency, any change to an acceptance test.

## Risks and rollback
- A spec removed from the source would not appear: removal is not a Stip 3 flow, noted in the docs.
- Comparing local branches without a remote can be stale: with a remote, origin refs are used after a fetch.
- Rollback: revert the merge; promotion PRs already opened stay on GitHub and can be closed by hand.
