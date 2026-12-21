# sandbox-artifacts: read the sandboxed builder's work where burner writes it

## Why
With `builder_sandbox`, a builder works in a burner sandbox and hands back a patch. On the first real run, the builder wrote 5 files and 350 lines, and Stip recorded `"patch": null, "error": null`: it looked for `<run folder>/artifacts/changes.patch`, while burner writes `<run folder>/workspace/evidence/artifacts/changes.patch`. The whole build was lost without a word, and so was the builder's question in `reply.json`. Every sandboxed attempt ends this way, so the setting does not work outside its tests. The tests did not see it because their fake burner used the path the engine expected. This spec's tests use the folder of a recorded real run.

That folder is also writable by the agent in the sandbox. A symbolic link there, such as `reply.json -> ~/.ssh/config`, would make the engine read a file of the tech lead's machine and copy it into the spec's record and pull request.

## Scope
- The engine reads the patch and the reply from `<run folder>/workspace/evidence/artifacts/`: `changes.patch`, `reply.json`, else `summary.md`. It no longer looks in `<run folder>/artifacts/`.
- When report.json says there is a change (`artifacts` lists `artifacts/changes.patch`, or `metrics.files_changed` is above 0) and the patch is not there, the step fails with `the sandbox patch is missing: <the path it looked for>`. It is handled like a patch that does not apply: a red attempt, and the next prompt gives the reason. A run that reports no change and leaves no patch still changes nothing, as today.
- The engine reads these files only when they are regular files that really are inside the run folder. A symbolic link, or a file under a linked folder, is not read: the step fails with `the sandbox left a link instead of a file: <path>`, and nothing is applied.
- docs/stip3.md gives the real paths and both new reasons.

## Out of scope
- What burner writes, and its `sha256` values.
- The QA, promote and try runs: they read report.json only, which is where they expect it.
- What a patch may contain: `git apply` and the locked files' restore are unchanged.

## Acceptance criteria (EARS)
- AC-1: When a sandboxed builder step ends, the engine shall apply `workspace/evidence/artifacts/changes.patch` of the run folder and read the reply from `reply.json` beside it, else `summary.md`.
- AC-2: If report.json reports a change and the patch is not there, then the attempt shall be red with `the sandbox patch is missing:` and the path, in the step's meta.json and in the next builder prompt.
- AC-3: When the reply parks and no change is reported, the engine shall park the spec with the builder's question.
- AC-4: If the patch or the reply is a symbolic link, or sits under a linked folder, then the engine shall not read it, shall apply nothing, and the attempt shall be red with `the sandbox left a link instead of a file:`; no content of the linked file shall be in the spec's state, steps or branch.
- AC-5: When a reader opens docs/stip3.md, the builder_sandbox section shall give `workspace/evidence/artifacts/` and both new reasons.
- AC-6: The acceptance tests of builder-sandbox shall pass with their fake burner writing the real layout.

## How it is tested
A fake burner copies `recorded-run/` (the folder of a real `burner run dev/agent-dev`, scrubbed and shortened) as its run folder, then writes the patch and the reply that fit the test repository.
- AC-1: a sandboxed build reaches its pull request
  1. Set `builder_sandbox`, approve a spec, run.
  → The spec is `pr` and proven after 1 attempt; the branch has the patch's file; the decision of reply.json is in the state; meta.json names the patch under `workspace/evidence/artifacts/`.
- AC-1: no reply.json
  → The step's text comes from summary.md.
- AC-2: a missing patch
  1. The first run leaves no changes.patch, with the recorded report that lists it.
  → Attempt 1 is red, the 2nd builder prompt has `the sandbox patch is missing:` and `workspace/evidence/artifacts/changes.patch`, and the 2nd attempt goes green.
- AC-3: a builder that parks
  → The spec is parked with the question.
- AC-4: links
  1. reply.json is a link to a file outside that holds a marker. Then the same with changes.patch, and with the whole `artifacts` folder.
  → The attempt is red with the reason; the marker is nowhere under .stip/state/<id> (the run folder aside) nor on the branch.
- AC-5: the docs. AC-6: the acceptance command runs the builder-sandbox tests too.

## Builders' latitude
- Decide alone: how the path is checked, the helper's shape, the unit tests' fake.
- Park: any other place to read from, a new config key, a change to the events.

## Risks and rollback
- A burner older than this layout would now give a missing patch: it already gave nothing.
- Rollback: revert the merge commit.
