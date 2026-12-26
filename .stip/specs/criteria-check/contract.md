# criteria-check: open no pull request before every criterion holds

## Why
Green tests do not prove that a spec does what it promises. On `stip3-lab`, a pull request opened with 9 green tests out of 9; an agent that used the product then found 8 criteria held out of 9. The reviewer reads the diff and never uses the product. The tech lead wants no pull request while a criterion is not held, and an explanation when nobody could check one.

The rule is a setting: Stip is public, and a project without a second agent keeps today's behaviour.

## Scope
**The setting.** `agents.checker` in `.stip/config.json` is an agent command, like `agents.reviewer`. Absent or empty: nothing below happens, and everything works as today. `run` refuses `agents.checker` together with `builder_sandbox` (exit 1, naming both, before anything starts): the checker would run the builder's code outside the sandbox.

**The check.** Once a build is proven (green, reviewed, its QA played), and before its pull request opens, the engine starts a fresh checker in the spec's worktree, with `STIP_AGENT=checker`. Its prompt holds the commit, each criterion word for word, the contract, the cited inputs, the try kit and every answer the tech lead gave on this spec. It asks the checker to use the product for each criterion, the normal case then the failure path, and never to count a green test as a proof. A check is always a full one: every criterion, on one commit. What the checker leaves in the worktree is swept.

**The verdict.** The checker's reply is plain text or a `result`, as for any agent. The engine takes the last JSON object that has `criteria`:

```json
{"criteria": [{"id": "AC-1", "verdict": "held", "quote": "", "readings": [], "evidence": "the command and what it printed"}], "notes": ["what no criterion says"]}
```

| `verdict` | Meaning | It must carry |
|---|---|---|
| `held` | The checker saw it work | `evidence` |
| `not held` | It saw it fail, twice | `evidence`, and `quote`: the words of the criterion that do not hold |
| `unclear` | The words read in two ways, and the product satisfies one | `quote`, and both `readings` |
| `not proven` | It could not check it | `evidence`: what it tried, what stopped it, what it would take |

The engine reads the verdict, it does not trust it. A criterion that is missing, has an unknown verdict or lacks what the table asks is `not proven`, with the reason. `quote` must be found in the criterion's text (case and spaces apart). Two verdicts on one criterion: the worst counts, in the order of the table. A note never blocks.

**What follows.**
- Every criterion held: the draft pull request opens.
- Only `held` and `not held`, with an attempt left: the builder gets the refused criteria with their quote and evidence, as one more attempt of the spec. Once the checks are green again (and the QA, when the spec has one, is played again), a second full check runs. The reviewer does not run again. A build gets two checks at most.
- Anything else holds the spec back: an `unclear` or `not proven` criterion at once, a second check that is not all held, or no attempt left.
- Red tests with the attempts spent hold the spec back too, and no checker starts.

**Held back.** No push and no pull request. The spec is `parked`; its question names each criterion that is not held with its verdict, quote, readings and evidence, or the end of the red tests. Later runs leave it alone until the tech lead decides:
- `answer <id> "<answer>"`: one correction by a builder, who gets the verdicts and the answer, even when the attempts are spent; then one full check. Not all held: held back again.
- `answer <id> "<answer>" --as-is`: one full check of the code as it is, no builder. Refused (exit 1) on a spec that is not held back, or whose tests are red.
- `open <id> "<why>" [--said "<words>"]`: opens the draft pull request anyway, at once. Its description starts with `> **NOT PROVEN**:`, then gives the tech lead's reason and the table. The specs that depend on it can go on, as if it were proven. Refused (exit 1) on a spec that is not held back, without a reason, or when its branch moved since the check (the message points to `--as-is`). It is the tech lead's command: like `reject`, refused under `STIP_AGENT` and denied to the agents the engine starts, and an agent in the tech lead's own chat may run it with their words in `--said`.
- `reject`, as today.

**No verdict.** A checker that reaches its plan's limit, crashes, runs out of time or prints no readable verdict pauses the spec, as a reviewer that could not start does: no attempt spent, no pull request, `could_not_start` says `the checker could not start:` and the reason. The reason is the line that names the plan's limit when there is one, else the last line it printed. The next run starts the check again, and only the check. A plan's limit is waited for like the others (`limit_wait_hours`).

**After a CI fix.** The verdict counts for one commit. When the engine pushed a CI fix, and once the CI is green, one more full check runs on the last commit, once per pull request. The description of the pull request is updated with the new table. A criterion not held: the pull request stays a draft and becomes not proven, `accept` refuses without `--reason` and names the criterion, and no builder starts. A spec that depends on it waits for this check. A checker that gives no verdict there: the next run checks.

**The description.** With a check, it has `## Acceptance criteria`: the commit (first 10 characters), a table `| Criterion | Verdict | Evidence |` with one line per criterion (`| AC-1 | held | ... |`; quote and readings go in the last column), then the notes. It shows no absolute path of the worktree, the repository or the home folder.

**For tools.** Every spec of `status --json` has `criteria_check`: `null`, or `{"head", "at", "runs", "reason", "criteria", "notes", "held_back", "opened_anyway"}`. `head` is the full commit, `runs` the number of checks that gave a verdict, `criteria` the verdicts as the engine counts them, `held_back` `"criteria"`, `"tests"` or `""`, `opened_anyway` the reason or `""`. For a held spec, `needs_you` keeps the kind `question` and lists the commands above that apply.

**The docs.** docs/stip3.md gets `## Checking the criteria`: the setting with an example for Codex that says which sandbox mode it uses and what that allows, the four verdicts, the ways out, and `builder_sandbox`. skills/stip-build/SKILL.md says how to report a spec that is held back, and that `open` needs the user's words naming the spec, while `answer` stays theirs to type.

## Out of scope
- The cockpit and the simple monitor: `criteria-view`. Until then a held spec shows there as a parked question.
- Turning the setting on in this repository or in any other: the tech lead does it after the merge.
- A checker inside a sandbox.
- A setting for the number of checks, or a check of the pull requests Stip did not build.
- Another check when a CI turns red again after the one that followed a fix.

## Acceptance criteria (EARS)
- AC-1: When every criterion of a proven build is held, the system shall open its draft pull request with the table of the verdicts, the checked commit and the notes, and no absolute path of the machine.
- AC-2: When a criterion is not held and an attempt is left, the system shall give the builder its id, quote and evidence, then check every criterion again on the new commit.
- AC-3: If the second check is not all held, or a criterion is not held with no attempt left, then the system shall push nothing, open no pull request and park the spec with the criterion, its verdict, quote and evidence; a later run shall not start it again.
- AC-4: If a criterion is unclear or not proven, then the system shall hold the spec back at once, without a builder, and say both readings or what would be needed.
- AC-5: If a verdict is missing, unknown, contradicted or without its evidence or quote, then the system shall count the criterion as not proven.
- AC-6: If the checker gives no readable verdict, then the system shall pause the spec with the reason, spend no attempt and open no pull request; the next run shall only make the check.
- AC-7: If the tests are red with the attempts spent, then the system shall open no pull request with `agents.checker` set, and today's `NOT PROVEN` one without it.
- AC-8: When the tech lead answers a held spec, the system shall make one correction and one full check, or with `--as-is` the check alone; it shall refuse `--as-is` while the tests are red.
- AC-9: When the tech lead runs `open` on a held spec, the system shall open a draft pull request that says it is not proven, why it opens and what is not held, and let its dependents go on; it shall refuse an agent it started, an empty reason, a spec not held back and a branch that moved.
- AC-10: When a CI fix was pushed and the CI is green, the system shall check every criterion once more and update the description; if one is not held, then the pull request shall stay a draft, `accept` shall refuse without `--reason`, and its dependents shall wait.
- AC-11: If `agents.checker` and `builder_sandbox` are both set, then `run` shall exit 1 before it starts anything.
- AC-12: When a tool reads `status --json`, each spec shall carry `criteria_check`, and `needs_you` shall list the commands that settle a held spec.
- AC-13: When a reader opens docs/stip3.md and skills/stip-build/SKILL.md, they shall find the setting, the verdicts and the ways out.

## How it is tested
A scripted checker plays each verdict, in plain text as `codex exec` does. GitHub is the fake one of `ci-fix`.
- AC-1: all held, the pull request opens
  1. Build a spec with two criteria; the checker holds both, with a path of the machine in its evidence and one note.
  → One check, in the worktree, whose prompt has both criteria and the commit.
  → The description has the table, the commit and the note, and no path of the machine. The file the checker left is gone.
- AC-2: a miss is corrected, then everything is checked
  1. The first check refuses AC-2; the second holds both.
  → The second builder gets AC-2, its quote and its evidence. The second check is on another commit and has AC-1 too. The pull request opens.
- AC-3: still not held
  1. Both checks refuse AC-1. Run twice.
  → Two checks and two builders in all, nothing pushed, no pull request, a question with the verdict, the quote and the evidence.
  2. The same with one attempt.
  → One check, one builder, held back.
- AC-4: a question for the tech lead
  1. One criterion is unclear and another one not held; then, in another project, one is not proven.
  → One check and one builder each time. The question has both readings, or what would be needed.
- AC-5: a verdict without its proof
  1. Leave AC-2 out; give it an unknown verdict; hold it without evidence; refuse it with words it does not have; give it two verdicts.
  → AC-2 is `not proven` and AC-1 `held` each time, and no pull request opens.
- AC-6: no verdict
  1. The checker reaches its limit, crashes, or ends without JSON. Then it holds the criterion, and the run starts again.
  → First a paused spec with 1 attempt, no pull request and the reason. Then the pull request, without another builder.
- AC-7: red tests
  1. The builder never turns the tests green.
  → With the setting: no pull request, no checker, a question. Without it: the `NOT PROVEN` pull request, no table, `criteria_check` null.
- AC-8: the answer
  1. Answer a held spec whose attempts are spent.
  → One builder with the answer and the evidence, one check with the answer, then the pull request. If the check refuses again: held back again.
  2. Answer with `--as-is`, then try it with red tests.
  → One check and no builder; then exit 1.
- AC-9: open it anyway
  1. `open` a held spec that another one depends on.
  → One draft with `NOT PROVEN`, the reason and the refused criterion; the words of `--said` in the history; the other spec is built.
  2. `open` before it is held back, as an agent, with an empty reason, then after a commit by hand.
  → Exit 1 each time, and the spec stays parked.
- AC-10: after a CI fix
  1. The CI is red, a builder fixes it, the checker holds the criterion again. Run once more.
  → Two checks in all, and the new evidence and commit in the description.
  2. The same, but the second check refuses AC-1; another spec depends on this one.
  → A draft that is not proven, `accept` exits 1 and names AC-1 and `--reason`, the other spec is not started.
  3. The checker reaches its limit after the fix; then a run for the dependent spec alone, then one for this spec.
  → The reason in `could_not_start`; the dependent spec does not start; then the check.
- AC-11: not with a sandbox
  1. Set both and run.
  → Exit 1 with both names; the spec is still approved.
- AC-12: for tools
  1. Read `status --json` for a held spec, after `open`, and for red tests.
  → The fields above; `--as-is` is offered only when the tests are green.
- AC-13: the docs
  1. Read the guide's section and the skill.
  → The setting, the four verdicts, `--as-is`, `open`, `builder_sandbox`, `criteria_check`.

## Builders' latitude
- Decide alone: names in the code and in the state, the words of the prompt and of the messages around the quoted parts, where the notes.md shows the check, unit tests under `tests/`, how long evidence is cut, what a pause during the correction resumes from.
- Park: another way to open a pull request, a new config key, a change to `NOT PROVEN` without the setting, a new value of `status`, any change to a locked acceptance test.

## Risks and rollback
- A checker can be wrong. A wrong refusal costs one answer or one `open`; a wrong `held` is the situation of today.
- A held spec stops the specs that depend on it until the tech lead decides. That is the rule asked for; `open` is the way out.
- Without a sandbox, the checker runs what the builder wrote on this machine, as the builder's own tests already do.
- Each check uses the checker's plan: 1 to 3 % of a week of Codex, measured on small checks. Two per build at most, one more per answer and one after a CI fix.
- Rollback: remove `agents.checker` from the config, or revert the merge. A spec held back at that moment is still parked: answer it or reject it.
