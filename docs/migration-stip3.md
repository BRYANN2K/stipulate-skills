# Coming from Stip 2

This guide is for a developer who already uses the seven 2.x skills and the `.workflow/` folder. It says what replaces each skill, how to set Stip 3 up in an existing repository, what to do with a change in progress, and how to back out. [How Stip 3 works](stip3.md) is the reference for everything named here.

**Stip 2 is archived since December 2026.** Its seven skills, its domain extensions, the OpenCode plugin and the Claude Code mod live on the [`stip-2` branch](https://github.com/BRYANN2K/stip/tree/stip-2). What you installed keeps working and gets no more updates.

Nothing is converted for you: there is no migration script. Stip 3 installs next to 2.x, so you can close the changes you have open and start the next feature with Stip 3.

## Who should migrate

Move a feature to Stip 3 when:

- you want it built while you are away, and reviewed as a draft pull request in the morning;
- you can state its acceptance criteria as tests that run from a command line;
- the repository has Git, Python 3.10+ and an agent CLI (Claude Code by default).

Finish on 2.x a change that is already half built: see [Converting an active change](#converting-an-active-change).

Know what you leave behind. Stip 3 has no counterpart yet for the domain extensions, the organisation files under `.workflow/org/` and the OpenCode plugin. And it only builds what an automated test can prove.

You do not have to choose for the whole project. See [Running both](#running-both).

## What maps to what

Stip 2 is seven skills that you chain by hand. Stip 3 is two skills, [stip-define](../skills/stip-define/SKILL.md) and [stip-build](../skills/stip-build/SKILL.md), and one engine that does the chaining.

| Stip 2.x skill | Stip 3 counterpart | What changes |
|---|---|---|
| `stip-bootstrap` | `stip.py init`, plus the project inputs (`PRODUCT.md`, `DESIGN.md`, `ARCHITECTURE.md`, `AGENTS.md`) | Setup writes `.stip/config.json` instead of `.workflow/`. The project's intent lives in files you write, and no agent may change them during a build. |
| `stip-explore` | `/stip-define` and its pushback rounds | The agent challenges the idea for at least three rounds before any spec. You declare agreement, not the agent. |
| `stip-validate` | The contract (`contract.md`, `spec.json`, acceptance tests) and `stip.py approve` | The contract is executable: EARS criteria plus tests that fail today, locked together under one hash. Only you approve. |
| `stip-apply` | `stip.py run` (or `/stip-build`) | The engine builds each spec in its own branch and worktree, one fresh agent per attempt, with nobody watching. Independent specs build in parallel. |
| `stip-check` | The engine's own evidence and review | After each attempt the engine runs the acceptance tests and the repository checks itself. A fresh reviewer on another model then reads the diff. `stip.py check` runs a spec's tests on demand. |
| `stip-docs` | The docs check | A spec lists the docs it must update in `spec.json`. The engine notes the ones that did not change, and tells the reviewer and the PR. It never turns a build red. Nothing checks the content of the docs: that is your review. |
| `stip-archive` | `stip.py accept` and `.stip/specs/<id>/` | Accepting merges the pull request. The approved contract stays in `.stip/specs/<id>/` and its tests in `tests/acceptance/<id>/`, both merged with the code. |

Three things have no 2.x equivalent: `stip.py status` (what waits for you), `stip.py try` (the try kit of a pull request) and `stip.py answer` (the reply to a spec that parked on a question).

## Step by step

1. **Install the two skills.** The 2.x skills you have stay as they are. Pick one command:

   ```sh
   npx github:BRYANN2K/stip                                    # for Claude Code; --agent codex or opencode for another client
   python3 scripts/install.py --destination <skills folder>    # from a clone, no Node.js
   ```

2. **Set the engine up.** `/stip-define` does it on first use. You can also run it yourself, from the repository's root:

   ```sh
   python3 <skills folder>/stip-define/scripts/stip.py init
   ```

   It copies the engine to `.stip/stip.py` and the monitor to `.stip/stip_tui.py`, writes `.stip/config.json`, adds five lines to `.gitignore`, and adds deny rules to `.claude/settings.json` (`init --no-claude` skips the rules). It keeps an existing `.stip/config.json`, and it keeps what your `.gitignore` and `.claude/settings.json` already hold. From here on, the engine is `python3 .stip/stip.py`.

3. **Check the base branch.** `base` in `.stip/config.json` is the branch the specs start from and the pull requests target. Setup picks `dev` when that branch exists, otherwise the branch you are on. Change it if your team merges elsewhere. The branch must exist before the first run.

4. **Check the acceptance runner.** `acceptance` is the command that runs a spec's tests. Setup detects it from the repository: `node --test {tests}` with a `package.json`, `python3 -m pytest -q {tests}` with a `pyproject.toml` or a `setup.py`, `go test ./{dir}/...` with a `go.mod`, and `node --test {tests}` when it finds none of them. Correct it when the guess is wrong: `{tests}` expands to the test files and `{dir}` to their folder. The engine recognises test files by their name: `.test.js`, `.test.mjs`, `.test.ts`, `.spec.js`, `.spec.ts`, `_test.py` or `_test.go`.

5. **Check the repository checks.** `check` is the command the engine runs with every evaluation, next to the acceptance tests. Setup uses `bash scripts/check.sh` when that file exists, otherwise nothing. Put there what your 2.x reviews ran by hand: the linter, the unit tests, the build.

6. **Write the project inputs, if you want them.** Stip 3 has no `.workflow/project.md`. The intent of the project lives in `PRODUCT.md`, `DESIGN.md`, `ARCHITECTURE.md` and `AGENTS.md` at the root. `/stip-define` offers a template for a missing one and fills it with you. You can carry over what `.workflow/project.md` says.

7. **Commit the setup** on the base branch:

   ```sh
   git add .stip/stip.py .stip/stip_tui.py .stip/config.json .gitignore .claude/settings.json
   git commit -m "chore: set up Stip 3"
   ```

8. **Write the first spec.** Start small, with a feature whose result a test can observe:

   ```text
   /stip-define I want to export my links as CSV. Challenge me.
   ```

   After the rounds, say "go spec". The agent writes the drafts under `.stip/drafts/<id>/`. Then you approve, build and review:

   ```sh
   python3 .stip/stip.py approve <id>     # you, never an agent
   python3 .stip/stip.py run --dry-run    # what would start, and why the rest waits
   python3 .stip/stip.py run              # the build, unattended
   python3 .stip/stip.py status           # the morning after
   python3 .stip/stip.py try <id> --run
   python3 .stip/stip.py accept <id>
   ```

## Converting an active change

A change in `.workflow/changes/<id>/` is not picked up by Stip 3. You have two honest options: finish it with the 2.x skills, which still work, or rewrite it as a Stip 3 draft. Rewrite it when the implementation has barely started. A change that is half built is cheaper to finish in 2.x.

To rewrite it:

1. **Create the draft.** This writes `.stip/drafts/<id>/` with a contract template, `spec.json` and an empty `tests/` folder:

   ```sh
   python3 .stip/stip.py new <id> --title "<title>"
   ```

2. **Move the text into `contract.md`.** The why, the scope and what is out of scope come from the change's `proposal.md` and `spec.md`. Rewrite each acceptance criterion as one EARS line:

   ```text
   - AC-1: When <trigger>, the system shall <observable response>.
   ```

   Keep the criteria numbered `AC-1`, `AC-2`, and so on. Add what Stip 2 never asked for: the builders' latitude (what they decide alone, what they must park), the risks and the rollback. Nobody answers a builder at night, so settle every open question now. Approval is refused while the template's placeholders are still there, or while `questions` in `spec.json` is not empty.

3. **Fill `spec.json`.** List the `files` the spec owns and the `docs` it must update. Add its `depends_on`, its budgets and a `try` kit. The 2.x `tasks.md` has no counterpart: the builders plan their own work inside the contract. If the change is large, split it into several specs, each small enough to review in minutes.

4. **Write acceptance tests that fail.** Put them in `.stip/drafts/<id>/tests/`. Test the system from the outside, as a user would. Name each test after its criterion, and use paths from the project's root. The tests must fail today, for the right reason: the behaviour is missing, not the test broken. If part of the change is already built on a 2.x branch, write the draft for what is left, on top of a base branch that holds the rest. Tests that already pass leave nothing to build.

5. **Run them:**

   ```sh
   python3 .stip/stip.py draft-test <id>
   ```

   The command exits with the runner's code, so a non-zero exit is what you want here.

6. **Approve it yourself.** Read the contract and its tests, then run:

   ```sh
   python3 .stip/stip.py approve <id>
   ```

   The engine runs the tests once more and refuses the approval when they pass. An agent cannot approve: the command refuses to run for an agent the engine started, and setup wrote a Claude Code deny rule for it. The next `stip.py run` builds the spec.

7. **Close the 2.x change** your usual way, so that nobody resumes it by mistake. Stip 3 does not touch it.

**Accepted specs in `.workflow/specs/`** stay where they are. Stip 3 does not read them by itself, so a builder does not know them. When one of them still holds and a new spec relies on it, cite it in the `inputs` of that spec's `spec.json`, as a whole file or as one section:

```json
"inputs": ["ARCHITECTURE.md", ".workflow/specs/<name>.md#<heading-anchor>"]
```

The file must be committed on the base branch. Approval records a hash of the cited text, the builders and the reviewer receive it in their prompts, and a change to that text on the base branch stops the spec until you approve it again. A citation alone does not lock the file during a build. To lock it too, add `.workflow/specs/` to `project_inputs` in `.stip/config.json`; that key replaces the default list, so repeat the defaults there. Do this only once you no longer archive 2.x changes, because a locked file is restored when a builder changes it. When an accepted spec no longer holds, do not cite it: say what replaces it in `ARCHITECTURE.md` or in the new contract.

## Running both

While your last 2.x changes are open, both can run. Stip 3 neither reads nor writes `.workflow/`: its engine keeps everything under `.stip/`, plus the approved tests in `tests/acceptance/<id>/`. The only exception is one you set up yourself, a citation of a file under `.workflow/specs/`, which the engine then reads from the base branch.

Meanwhile:

- **Per feature, not per step.** A feature goes through the seven skills or through Stip 3, never half of each. The engines do not know each other: a Stip 3 merge does not archive a 2.x change, and a 2.x archive does not update a contract.
- **Two sources of truth, so name the current one.** `.workflow/specs/` holds what 2.x accepted, and `.stip/specs/` holds what Stip 3 approved. When both describe the same behaviour, the builders only see what the contract cites.
- **Your `AGENTS.md` is read by the builders.** It is a project input, and it is locked during a build. If it tells agents to follow the 2.x skills, add a line saying that a builder started by Stip 3 follows its contract instead.
- **Do not edit a file that a Stip 3 spec owns** in a 2.x change while that spec is being built. The engine plans around the files its own specs list, not around yours.
- **Shared settings.** The deny rules also apply to your 2.x sessions in Claude Code. They block edits under `tests/acceptance/` and `.stip/specs/`, the four human commands and `gh pr merge`. Merge pull requests yourself.

## Rollback

Backing out removes Stip 3's own files. `.workflow/` is untouched: Stip 3 never wrote to it, and the 2.x skills keep working as before.

1. **Settle what is in flight.** Read `python3 .stip/stip.py status`. Merge or close the open pull requests. Then remove the worktrees and the `bot/<id>` branches that remain:

   ```sh
   git worktree list                      # the ones under .stip/worktrees/
   git worktree remove --force .stip/worktrees/<id>
   git branch -D bot/<id>
   ```

2. **Delete `.stip/`.** It holds the engine, the configuration, the drafts, the state and the approved contracts. The contracts that were merged stay in the Git history.

   ```sh
   git rm -r -q .stip && rm -rf .stip
   git worktree prune
   ```

3. **Remove the `.gitignore` lines** that setup added:

   ```text
   .stip/state/
   .stip/drafts/
   .stip/worktrees/
   .stip/run.lock
   .stip/__pycache__/
   ```

4. **Remove the deny rules** from `permissions.deny` in `.claude/settings.json`. Delete the file if nothing else is in it.

   ```text
   Edit(**/tests/acceptance/**)      Write(**/tests/acceptance/**)
   Edit(**/.stip/specs/**)           Write(**/.stip/specs/**)
   Bash(*stip.py approve*)           Bash(*stip.py answer*)
   Bash(*stip.py reject*)            Bash(*stip.py accept*)
   Bash(gh pr merge*)
   ```

5. **Decide what to keep.** The code that Stip 3 merged is ordinary code, and it stays. The tests in `tests/acceptance/<id>/` are ordinary tests: keep them if they are useful. The project inputs are plain Markdown, and Stip 2 ignores them. Remove the two skills with `npx skills remove stip-define stip-build`.

6. **Commit.** To come back later, start again at [Step by step](#step-by-step). To install the 2.x skills again: `npx "github:BRYANN2K/stip#stip-2" --agent claude-code`.
