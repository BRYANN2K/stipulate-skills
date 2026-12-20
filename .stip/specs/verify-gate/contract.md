# verify-gate: stip.py verify, a CI workflow from init, and the branch rules

## Why
Today the engine proves a spec once, on its bot branch, on Bryan's machine. Nothing proves that a merged behaviour still holds after the next merge, and nothing on GitHub stops a red PR or a direct push to the base branch. With bots opening PRs at night, the base branch needs a gate that does not depend on the engine running locally: every merged spec's acceptance tests, run again in CI on every PR, and branch rules that require that check. Without it, one bad merge silently breaks behaviours that were proven last week.

## Scope
- `stip.py verify [id ...]` runs, in the checkout it is called from, the acceptance tests of every spec under `.stip/specs/` (or only the given ids), then the configured `check` once if it is set. Each acceptance command is the spec's `acceptance` from its `spec.json`, else the config's, with `{tests}` and `{dir}` expanded as in a build and run from the checkout root.
- It prints one line per spec, `PASS <id>` or `FAIL <id>`, then `PASS check` or `FAIL check` when a check is set, then a summary line. On a failure it prints the tail of that command's output. It exits 0 when everything passed, 1 otherwise. It runs every spec even after a failure.
- No spec under `.stip/specs/`: it prints that there is nothing to verify and exits 0.
- It needs neither `.stip/state` nor an agent, so it runs in a fresh clone in CI.
- `stip.py verify --json` prints `{"schema_version": 1, "ok": bool, "results": [{"id", "ok", "command", "seconds"}], "check": {"ok", "command", "seconds"} or null}` instead of the text lines; the exit code is the same.
- A new config key `promotion`, default `["staging", "main"]`: the branches above the base, in promotion order.
- `stip.py init --ci github` also writes `.github/workflows/stip.yml`: a job with the id `stip-verify` that runs on pull requests to the base and to each promotion branch, and on pushes to the base, checks out the code, sets up Python 3, and runs `python3 .stip/stip.py verify`. If that file already exists, init leaves it unchanged and says so. Without `--ci`, init writes no workflow.
- `stip.py protect` prints, for the base and each promotion branch, one command `gh api --method PUT repos/{owner}/{repo}/branches/<branch>/protection --input -` with its JSON body: the `stip-verify` status check required (not strict), a pull request required with 0 approving reviews, admins included, no force pushes, no deletions. It changes nothing.
- `stip.py protect --apply` runs those commands (and no other gh write), feeding each body on stdin, and prints the result per branch; it exits 1 if one failed. `protect` is a human command: it joins HUMAN_ONLY and the Claude Code deny rules written by init.
- docs/stip3.md gains a section `## CI and branch rules` explaining verify, `init --ci github`, protect and the `promotion` key.
- In docs/stip3.md, the "Not yet built" line no longer lists generating CI and branch protection at setup.
- The copies of the engine are regenerated (`python3 scripts/build_skills.py`).

## Out of scope
- Other CI providers than GitHub Actions (the `--ci` value leaves room for them).
- Rulesets (the newer GitHub API) and required reviews from other people.
- Running the builders in CI.
- Applying the rules to this repository: Bryan runs `protect --apply` himself.

## Acceptance criteria (EARS)
- AC-1: When `stip.py verify` runs in a checkout holding merged specs, the system shall run each spec's acceptance tests, print `PASS <id>` for each, and exit 0.
- AC-2: If a merged spec's acceptance tests fail, then `stip.py verify` shall print `FAIL <id>` with the tail of its output, still run the other specs, and exit 1.
- AC-3: If the configured check fails, then `stip.py verify` shall print `FAIL check` and exit 1; when no check is set it shall print no check line.
- AC-4: When `stip.py verify` runs in a fresh clone that has no `.stip/state`, the system shall verify the specs and exit 0.
- AC-5: When a tool runs `stip.py verify --json`, the system shall print the versioned result with `schema_version` 1, one result per spec and the check, and exit as the text form does.
- AC-6: When a user runs `stip.py init --ci github`, the system shall write `.github/workflows/stip.yml` with the job `stip-verify` running `python3 .stip/stip.py verify` on pull requests to the base and the promotion branches; if the file exists, the system shall leave it byte for byte unchanged.
- AC-7: When a user runs `stip.py protect`, the system shall print, for the base and each promotion branch, the `gh api` command and a body requiring the `stip-verify` check and a pull request, and forbidding force pushes and deletions, without running gh.
- AC-8: When the human runs `stip.py protect --apply`, the system shall run one `gh api --method PUT .../branches/<branch>/protection --input -` per branch with that body on stdin; if an agent started by Stip runs it, the system shall refuse and never call gh.
- AC-9: When a user reads docs/stip3.md, the section `## CI and branch rules` shall explain `stip.py verify`, `init --ci github`, `stip.py protect` and the `promotion` key.

## Builders' latitude
- Decide alone: output wording beyond the PASS and FAIL lines, the YAML layout and action versions of the workflow, the order of the JSON keys, internal names, unit tests under `tests/`.
- Park: any change to `status --json`, to the existing commands' behaviour, to HUMAN_ONLY other than adding `protect`, any new dependency, any change to an acceptance test, and running gh for real against a repository.

## Risks and rollback
- Admins included means Bryan's own merges need a green check: intended, since the bots act with his credentials. He can lift the rule on GitHub in an emergency.
- A slow or flaky acceptance test now blocks every PR: verify prints which spec failed, so the flaky test gets fixed instead of bypassed.
- Rollback: revert the merge, delete `.github/workflows/stip.yml`, and remove the protection on GitHub (`gh api --method DELETE repos/{owner}/{repo}/branches/<branch>/protection`).
