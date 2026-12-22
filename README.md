> [!IMPORTANT]
> **This is Stip 2, archived on 22 December 2026.** This branch keeps the seven skills, the 32 domain extensions, the OpenCode plugin and the Claude Code mod as they were. It gets no more updates.
>
> Stip is now [Stip 3](https://github.com/BRYANN2K/stip), and the [migration guide](https://github.com/BRYANN2K/stip/blob/main/docs/migration-stip3.md) says what replaces each skill. To keep using Stip 2: `npx "github:BRYANN2K/stip#stip-2" --agent claude-code`.

<div align="center">

<img src="assets/banner.png" alt="stip. The spec-driven framework for coding agents. You approve the contract; agents build it, the engine proves it. Define, you approve, build, prove, you merge." width="100%">

<br>

[![Stip 3](https://img.shields.io/badge/Stip_3-preview-F59E0B?style=flat-square)](#build-while-you-sleep)
[![Skills](https://img.shields.io/badge/skills-9-1D2027?style=flat-square)](#the-seven-skills)
[![Domain extensions](https://img.shields.io/badge/domain_extensions-32-1D2027?style=flat-square)](#domain-craft)
[![Python](https://img.shields.io/badge/Python-3.10%2B-1D2027?style=flat-square)](#quick-start)
[![License](https://img.shields.io/badge/license-Apache--2.0-1D2027?style=flat-square)](LICENSE)
[![X — @bryann2k_dev](https://img.shields.io/badge/%40bryann2k__dev-000000?style=flat-square&logo=x&logoColor=white)](https://x.com/bryann2k_dev)

**Stip is a spec-driven framework for coding agents.** You agree on a contract and its tests, agents build it,<br>
and the engine proves every criterion before you see the pull request.

```sh
npx "github:BRYANN2K/stip#stip-2" --agent claude-code --preview
```

[What Stip is](#what-stip-is) · [Quick start](#quick-start) · [Build while you sleep](#build-while-you-sleep) · [The cockpit](#the-cockpit) · [The seven skills](#the-seven-skills) · [Domain craft](#domain-craft) · [Documentation](#documentation)

</div>

---

## What Stip is

Agents write code faster than you can check it. Stip moves your work to the two moments that matter: agreeing on what to build, and deciding what to merge. Four parts carry the rest.

<img src="assets/framework.png" alt="One framework, four parts, held by Stip's octopus. Skills, the craft: interview you, push back, write the contract. Engine, the proof: locks the contract, runs the tests itself, opens the PR. Cockpit, your decisions: what needs you first, one key for each. Sandbox, the walls: agents and their code run in a disposable VM." width="100%">

| Part | What it does |
| --- | --- |
| **Skills** | Nine Agent Skills carry a tech lead's craft. They interview you, argue back, and turn an idea into criteria, a scope and tests. |
| **Engine** | A local program in Python's standard library. It locks what you approved, runs the tests itself, counts attempts and cost, and opens the pull request. |
| **Cockpit** | A terminal app for the decisions only you take. Optional: every key is a command you can type. |
| **Sandbox** | [sbx-burner](https://github.com/BRYANN2K/sbx-burner) runs the agents, their code and your tries in a disposable VM. Optional. |

There are two ways to work, and one project can use both:

- **[Build while you sleep](#build-while-you-sleep)** (Stip 3, preview). You approve several contracts, the engine builds them unattended, and you review pull requests.
- **[The seven skills](#the-seven-skills)** (stable). You stay in the chat and take one change at a time from idea to commit.

Stip itself has no account, no server and no telemetry.

## Quick start

You need **Git**, **Python 3.10+**, **Node.js 22.20+** for the installer, and a coding client. For pull requests on GitHub, sign in to the [GitHub CLI](https://cli.github.com) (`gh`).

1. **Install Stip** from your project's folder:

   ```sh
   npx "github:BRYANN2K/stip#stip-2" --agent claude-code --preview
   ```

2. **Bring an idea** in the chat, and ask to be challenged:

   ```text
   /stip-define I want to export my links as CSV. Challenge me.
   ```

   The agent pushes back for at least three rounds, then writes each contract with acceptance tests that fail today.

3. **Approve** the ones you accept, in the chat or in the cockpit. The contract and its tests are now locked.

4. **Build**, with `/stip-build` in the chat or `python3 .stip/stip.py run` in a terminal. The run ends when each spec is proven, parked or out of budget. Keep the machine awake.

5. **Review** in the morning: try each pull request, then merge it or send it back.

The engine's agents are Claude Code by default (`claude -p`); any CLI that reads a prompt on stdin can [replace them](docs/stip3.md#configuration-stipconfigjson).

To drive every step yourself, start with `/stip-bootstrap` instead ([the seven skills](#the-seven-skills)). For Codex or OpenCode, replace `claude-code` with `codex` or `opencode`, or list several. Global installs, dry runs, updates and removal are in the [installation guide](docs/installation.md).

## Build while you sleep

<img src="assets/flow.png" alt="Evening, you: approve each contract with its acceptance tests. Night, the engine: a fresh agent per attempt, a worktree per spec, and the engine runs the tests itself, through build, test, review and draft PR. Morning, you: try each PR, then merge it or send it back. Four specs come back as proven PRs; the fifth is parked with one question for you." width="100%">

| Step | Who | What happens |
| --- | --- | --- |
| [Define](skills/stip-define/SKILL.md) | You and an agent | The strongest counter-argument, a pre-mortem, an alternative. Then one or more specs, each with criteria, a scope, and tests that fail today. |
| Approve | You | One hash locks the contract and its tests. The agents the engine starts are refused this command. |
| [Build](skills/stip-build/SKILL.md) | The engine | A fresh agent per attempt, in the spec's own worktree. Independent specs run in parallel; dependent ones stack. |
| Prove | The engine | It runs the acceptance tests, the repository checks and the docs check itself. A fresh reviewer reads the diff. Then a draft PR opens, and the engine follows its CI. |
| Decide | You | Answer a parked question, try the PR, merge it or send it back with your notes. |

What you can count on:

- **Green means the engine saw it.** A PR is proven when the engine measured its last commit, not when an agent says so.
- **The contract holds.** An agent's change to the contract, its tests or your reference files (`PRODUCT.md`, `DESIGN.md`…) is undone and costs an attempt.
- **You set the price.** Each spec has a ceiling in attempts and dollars, and `daily_budget_usd` caps the day.
- **CI is part of the job.** A red required check is rerun once, then fixed on the same PR. `stip.py init --ci github` writes a workflow that tests every merged spec again.
- **The way to production is written.** `stip.py promote staging`, then `main`, opens a pull request that lists every spec it carries.
- **Your tools can follow it.** Every action is a command and every state is versioned JSON, so a bot can watch a run and report. The agents the engine starts cannot approve, answer or merge.

With [sbx-burner](https://github.com/BRYANN2K/sbx-burner), the night happens behind walls: builders and their tests run in a sandbox (`builder_sandbox`), QA recipes can play your scenarios in a real browser before the PR opens, and `try <id> --run` starts a web app in a sandbox instead of on your machine.

**Stip 3 is built with Stip 3.** 35 specs and 236 acceptance criteria were proven and merged in three days, for $138 of agent usage as Claude Code counts it. 29 of the 35 needed a single attempt.

It is still a preview (`3.0.0-preview`). Not there yet: a failed QA sent back to the builder, the daily budget in the cockpit, scheduled runs (start `run` from cron), and signed cockpit binaries.

[The full guide →](docs/stip3.md) · [What is verified, and what is not →](docs/stip3.md#verified-and-not-yet) · [Migrating from Stip 2 →](docs/migration-stip3.md)

## The cockpit

<img src="assets/cockpit.png" alt="stip-cockpit's home screen on a demo project, with Stip's octopus sitting on the window. The run is active: 3 decisions wait, 76 % of the criteria are proven. The list shows a question, a PR to review and a draft to approve, then what builds, waits and is merged. The selected spec, csv-export, has 7 of 7 criteria proven, a review and a green CI." width="100%">

A night of agents produces more than you can read. `stip-cockpit` puts what needs you first, with the evidence beside it. It has no logic of its own: it reads the engine's state, and every key runs a `stip.py` command.

```sh
go install github.com/BRYANN2K/stip/packages/cockpit/cmd/stip-cockpit@latest
stip-cockpit   # in your project
```

**The pull request.** What the engine proved, what the reviewer found, what the builder decided, and a checklist to try it yourself. You merge after the try, or after writing why you skip it.

<img src="assets/screenshots/cockpit-pr.png" alt="The PR screen: seven criteria proven on the last commit, the evidence, QA and CI, a review with one medium and one low finding, the builder's decisions, and on the right a try checklist at 2 of 4 with the keys to merge or send back." width="100%">

<table>
<tr>
<th width="50%">The contract, beside its tests</th>
<th width="50%">An agent at work, live</th>
</tr>
<tr>
<td><img src="assets/screenshots/cockpit-contract.png" width="100%" alt="The contract screen: why, scope, out of scope and criteria on the left, and how each criterion is tested on the right."></td>
<td><img src="assets/screenshots/cockpit-live.png" width="100%" alt="The live screen: the steps of a build on the left, and the agent's words and tools on the right."></td>
</tr>
<tr>
<td>You approve only after scrolling both to the end. Comment on a line, and an agent revises the draft.</td>
<td>Follow each step, or read it again later.</td>
</tr>
</table>

These captures show a demo project, a link shortener. The look comes from sbx-burner: the two tools are one family. No Go on the machine? `python3 .stip/stip.py tui` is a simpler monitor with no dependency.

## The seven skills

<img src="assets/workflow.png" alt="The seven skills: bootstrap once per project, then for every change explore, validate, your approval, apply, check, docs and archive. If the contract must change, you approve again; if a criterion fails, the agent fixes it and checks again." width="100%">

Stay in the chat and take one change at a time. **You own the agreement**: you read the spec, edit it or ask for revisions, then approve its current version. A failed check returns to apply; a new requirement returns to validate.

| Skill | What it does | The craft it brings |
| --- | --- | --- |
| [stip-bootstrap](skills/stip-bootstrap/SKILL.md) | Adopts a new or existing project. | A **scan** (stack, CI, deploy, docs, doc drift), agreed intent, a **production map**, a glossary and a first change. |
| [stip-explore](skills/stip-explore/SKILL.md) | Turns an idea into shared understanding. | A **tech-lead interview** in rounds, with a recommended answer to each question. |
| [stip-validate](skills/stip-validate/SKILL.md) | Turns the discussion into a contract you approve. | `AC-n` criteria, an out-of-scope list, a **walking skeleton** and **vertical slices**, test seams, rollback paths. |
| [stip-apply](skills/stip-apply/SKILL.md) | Builds within the approved scope. | Prefactoring, then **red, green, refactor** at the agreed seams. |
| [stip-check](skills/stip-check/SKILL.md) | Reconciles every criterion with current evidence. | A **two-axis review**: the spec, then code health. The failure path is exercised. |
| [stip-docs](skills/stip-docs/SKILL.md) | Documents the verified behaviour. | A **runbook** (deploy, verify, roll back), "it's working if" signs, release notes and decision records. |
| [stip-archive](skills/stip-archive/SKILL.md) | Promotes the accepted spec and closes the change. | A scoped local commit that explains why, a **retro**, and what remains before production. |

They work in Codex, Claude Code, Grok Build and OpenCode v2. Start with a chat prompt, such as `$stip-bootstrap` in Codex or `/stip-bootstrap` elsewhere:

```text
/stip-bootstrap Adopt this repository. Preserve its conventions and map the project.
/stip-explore Let's add a sign-in flow. Help me define the scope and acceptance criteria.
```

On our bench, explore interviews score **19.7 out of 20** (14.8 before the craft rewrite), and Stip passes **3 of 3** executable Git tasks where the bare agent passes 1. A bare agent stays faster on tiny one-file scripts. [Report →](docs/evaluations/2026-12-12-token-and-score-optimization.md) · [Baseline →](docs/evaluations/2026-12-11-bench-baseline.md) · [Findings →](docs/evaluations/2026-12-11-bench-findings.md) · [How the bench works →](evals/README.md)

[Walk through a first feature →](docs/getting-started.md#walk-through-your-first-feature)

## Domain craft

**32 optional extensions** for the seven skills. Each one passes on how a practitioner of its domain thinks and judges the work: a posture, reflex questions with recommended answers, a method, pitfalls and a review lens. They are local reference files, not extra skills or executable plugins.

| Family | Extensions |
| --- | --- |
| Product and experience | `product-strategy`, `user-research`, `storytelling`, `ux-design`, `visual-design`, `design-system`, `content-design`, `accessibility` |
| Architecture and engineering | `software-architecture`, `debugging-diagnosis`, `frontend-engineering`, `backend-engineering`, `api-integrations`, `database-engineering`, `mobile-engineering`, `desktop-engineering`, `cli-tooling` |
| Infrastructure and operations | `cloud-engineering`, `devops-delivery`, `sre-operations`, `release-management` |
| Data, AI, and assurance | `data-engineering`, `ai-engineering`, `analytics-experimentation`, `quality-engineering`, `security-engineering`, `security-bughunting`, `identity-access`, `privacy-engineering` |
| Reach and support | `build-in-public`, `seo-discoverability`, `customer-support` |

Bootstrap makes all 32 available; **explore selects** the few a change needs, and the agent reads only their references for the current phase. [Setup, selection and updates →](docs/extensions.md)

## What the engine locks

- **Approval belongs to a version.** Change the contract, and it needs your approval again.
- **Completion needs evidence.** A missing or failed criterion blocks the next step, and evidence is tied to one commit or snapshot.
- **Changes stay scoped.** A build owns the files its spec lists. Archive commits exactly the verified paths, and rejects a conflicting Git state.
- **Publishing is yours.** The seven skills never push or deploy. Stip 3 opens draft pull requests and never merges one by itself.

The limits are real too. With the seven skills, evidence is an attestation: the engine checks its shape and its snapshot, not its truth. In Stip 3 the engine runs the tests itself, but a test can still miss the point, which is why you read it before you approve. [Guarantees and limits →](docs/getting-started.md#guarantees-and-limits)

## Your project's files

```text
AGENTS.md            # Project instructions and workflow guidance
.stip/               # Stip 3
  stip.py            # The engine, copied into the project
  config.json        # Base branch, tests, checks, budgets, agents
  specs/<id>/        # Approved contracts
.workflow/           # The seven skills
  project.md         # Intent, project map, commands, known gaps
  config.json        # Available extensions and settings
  specs/             # Currently accepted behaviour
  changes/<id>/      # proposal, spec, tasks, evidence, state
  archive/           # Closed changes
tests/acceptance/    # Stip 3's locked tests, one folder per spec
```

`PRODUCT.md`, `DESIGN.md`, `ARCHITECTURE.md` and `AGENTS.md` tell the agents what to build. Specs cite them, and no Stip 3 agent may change them. [Stip 3 layout →](docs/stip3.md#your-projects-files) · [Seven-skill layout →](docs/getting-started.md#what-lives-in-your-project)

## Optional integrations

Stip works without them. Codex, and Claude Code without the mod, can delegate to their own [native subagents](docs/native-agents.md).

### OpenCode v2 plugin

`--agent opencode`, the launcher's default, also installs seven `/stip-*` commands and a native plugin: a **workflow sidebar**, native subagent workers, and `/stip-settings` to choose a model per role. It downloads locked JavaScript dependencies and targets OpenCode 2 beta-19296; `--no-opencode-plugin` skips it.

<img src="assets/screenshots/opencode-sidebar.png" alt="Stipulate sidebar showing Bootstrap and Explore complete, Validate awaiting approval, two selected extensions, and no tracked workers yet." width="280">

[Orchestration guide](docs/orchestration.md) · [Panel and settings](docs/opencode-plugin-ui.md)

### Claude Code mod

`--agent claude-code` also installs the `stipulate` mod: a band above the prompt, a `/stip` pane, and workers per role that can run in isolated Git worktrees. **Approval comes only from you**, and workers are denied edits outside their owned paths. These guards coordinate inside Claude Code; they are not an operating-system sandbox. The mod API is early access, qualified on Claude Code 2.1.293, 2.1.294 and 2.1.296.

<img src="assets/screenshots/claude-code-3-apply.jpg" alt="Stip pane in Apply: two Haiku workers running in isolated worktrees with their live steps, a third task ready to delegate, the plan graph and the criteria ruler at 0 of 11." width="600">

[Claude Code mod guide](docs/claude-code-plugin.md) · [Orchestration guide](docs/orchestration.md)

## Documentation

| Start here | For |
| --- | --- |
| [Stip 3 guide](docs/stip3.md) | The engine, the cockpit, CI, promotion, sandboxes, QA, budgets and configuration. |
| [Getting started](docs/getting-started.md) | The seven skills: a first feature from idea to archive, troubleshooting, guarantees and limits. |
| [Installation](docs/installation.md) | Every install variant, client, scope, update and removal. |
| [Client setup](docs/clients.md) | Per-client installation, commands and verification. |
| [Cockpit](packages/cockpit/README.md) | Install, build and verify `stip-cockpit`. |
| [Migration to Stip 3](docs/migration-stip3.md) | What changes for a project on the seven skills. |
| [Workflow reference](docs/workflow.md) | Lifecycle commands, contracts, state and evidence. |
| [Domain extensions](docs/extensions.md) | Package installation, selection and contribution rules. |
| [Writing for agents](docs/writing-for-agents.md) | How skills and extensions are written: craft, not rules. |
| [Native orchestration](docs/orchestration.md) | Plans, tools, worker records, runtime commands and rebase. |
| [Organization as code](docs/org.md) | Roles, tiers, lanes, gates, scorers, `org retro`, and the OFS v0.1 and bench exports. |
| [Engineering docs standard](docs/engineering-docs-standard.md) | One standard for humans and agents (PRD, TDR, ADR, System Design, Runbook, Postmortem), with [templates](docs/templates/). |
| [JSON Schemas](schemas/) | Strict 2020-12 schemas for org, roles, scorers, plans, config and extensions, with a [CI guard](docs/ci-guard.yml). |
| [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) | Engine changes and validation commands · Boundaries and security reporting. |

## License

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md).
