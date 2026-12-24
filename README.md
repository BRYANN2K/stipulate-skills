<div align="center">

<img src="assets/banner.png" alt="stip. The spec-driven framework for coding agents. You approve the contract; agents build it, the engine proves it. Define, you approve, build, prove, you merge." width="100%">

<br>

[![Stip 3](https://img.shields.io/badge/Stip_3-preview-F59E0B?style=flat-square)](#build-while-you-sleep)
[![Python](https://img.shields.io/badge/Python-3.10%2B-1D2027?style=flat-square)](#quick-start)
[![License](https://img.shields.io/badge/license-Apache--2.0-1D2027?style=flat-square)](LICENSE)
[![X — @bryann2k_dev](https://img.shields.io/badge/%40bryann2k__dev-000000?style=flat-square&logo=x&logoColor=white)](https://x.com/bryann2k_dev)

**Stip is a spec-driven framework for coding agents.** You agree on a contract and its tests, agents build it,<br>
and the engine proves every criterion before you see the pull request.

```sh
npx github:BRYANN2K/stip
```

[What Stip is](#what-stip-is) · [Quick start](#quick-start) · [Build while you sleep](#build-while-you-sleep) · [The cockpit](#the-cockpit) · [Your project's files](#your-projects-files) · [Documentation](#documentation)

</div>

---

## What Stip is

Agents write code faster than you can check it. Stip moves your work to the two moments that matter: agreeing on what to build, and deciding what to merge. Four parts carry the rest.

<img src="assets/framework.png" alt="One framework, four parts, held by Stip's octopus. Skills, the craft: interview you, push back, write the contract. Engine, the proof: locks the contract, runs the tests itself, opens the PR. Cockpit, your decisions: what needs you first, one key for each. Sandbox, the walls: agents and their code run in a disposable VM." width="100%">

| Part | What it does |
| --- | --- |
| **Skills** | Two [Agent Skills](https://agentskills.io) for your coding client. `stip-define` argues with your idea, then turns it into criteria, a scope and tests. `stip-build` starts the night and presents the morning. |
| **Engine** | A local program in Python's standard library. It locks what you approved, runs the tests itself, counts attempts and cost, and opens the pull request. |
| **Cockpit** | A terminal app for the decisions only you take. Optional: every key is a command you can type. |
| **Sandbox** | [sbx-burner](https://github.com/BRYANN2K/sbx-burner) runs the agents, their code and your tries in a disposable VM. Optional. |

Stip itself has no account, no server and no telemetry.

## Quick start

You need **Git**, **Python 3.10+**, **Node.js 22.20+** for the installer, and a coding client. For pull requests on GitHub, sign in to the [GitHub CLI](https://cli.github.com) (`gh`).

1. **Install Stip** from your project's folder:

   ```sh
   npx github:BRYANN2K/stip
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

The skills go to Claude Code by default. For another client, add `--agent codex` or `--agent opencode`, or list several. Global installs, dry runs, updates and removal are in the [installation guide](docs/installation.md).

## Build while you sleep

<img src="assets/flow.png" alt="Evening, you: approve each contract with its acceptance tests. Night, the engine: a fresh agent per attempt, a worktree per spec, and the engine runs the tests itself, through build, test, review and draft PR. Morning, you: try each PR, then merge it or send it back. Four specs come back as proven PRs; the fifth is parked with one question for you." width="100%">

| Step | Who | What happens |
| --- | --- | --- |
| [Define](skills/stip-define/SKILL.md) | You and an agent | The strongest counter-argument, a pre-mortem, an alternative. Then one or more specs, each with criteria, a scope, and tests that fail today. |
| Approve | You | One hash locks the contract and its tests. The agents the engine starts are refused this command. |
| [Build](skills/stip-build/SKILL.md) | The engine | A fresh agent per attempt, in the spec's own worktree. Independent specs run in parallel; dependent ones stack. |
| Prove | The engine | It runs the acceptance tests and the repository checks itself. A fresh reviewer reads the diff. Then a draft PR opens, and the engine follows its CI. |
| Decide | You | Answer a parked question, try the PR, merge it or send it back with your notes. |

What you can count on:

- **Green means the engine saw it.** A PR is proven when the engine measured its last commit, not when an agent says so.
- **The contract holds.** An agent's change to the contract, its tests or your reference files (`PRODUCT.md`, `DESIGN.md`…) is undone and costs an attempt.
- **It works through the night on a subscription.** When your plan's limit is reached, the run waits and goes on by itself. If you pay by the token, `max_cost_usd` caps a spec and `daily_budget_usd` the day.
- **Changes stay scoped.** A build owns the files its spec lists. Two specs that share a file never build at the same time: the second one starts on top of the first, without waiting for your merge.
- **CI is part of the job.** A red required check is rerun once, then fixed on the same PR. `stip.py init --ci github` writes a workflow that tests every merged spec again.
- **The way to production is written.** `stip.py promote staging`, then `main`, opens a pull request that lists every spec it carries.
- **Merging is yours.** Stip opens draft pull requests and never merges one by itself. The agents it starts cannot approve, answer or merge.
- **Your tools can follow it.** Every action is a command and every state is versioned JSON, so a bot can watch a run and report.

One limit to know: the engine runs the tests itself, but a test can still miss the point. That is why you read it before you approve. [Guarantees →](docs/stip3.md#what-the-engine-guarantees)

With [sbx-burner](https://github.com/BRYANN2K/sbx-burner), the night happens behind walls: builders and their tests run in a sandbox (`builder_sandbox`), QA recipes can play your scenarios in a real browser before the PR opens, and `try <id> --run` starts a web app in a sandbox instead of on your machine.

**Stip 3 is built with Stip 3.** 35 specs and 236 acceptance criteria were proven and merged in three days, for $138 of agent usage as Claude Code counts it. 29 of the 35 needed a single attempt.

It is still a preview (`3.0.0-preview`). Not there yet: a failed QA sent back to the builder, the daily budget in the cockpit, scheduled runs (start `run` from cron), and signed cockpit binaries.

[The full guide →](docs/stip3.md) · [What is verified, and what is not →](docs/stip3.md#verified-and-not-yet)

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

These captures show a demo project, a link shortener. The look comes from sbx-burner: the two tools are one family. `python3 .stip/stip.py cockpit` opens it too. No Go on the machine? The same command then opens a simpler monitor with no dependency.

## Your project's files

```text
PRODUCT.md           # Users, journeys, MVP
DESIGN.md            # Tokens, screens, voice
ARCHITECTURE.md      # Technical decisions
AGENTS.md            # How the team works
.stip/
  stip.py            # The engine, copied into the project
  config.json        # Base branch, tests, checks, budgets, agents
  specs/<id>/        # Approved contracts
tests/acceptance/    # Their locked tests, one folder per spec
```

The four files at the top are yours, and all are optional. They tell the agents what to build: specs cite them, and no agent the engine starts may change them. `stip-define` offers a template for the first three. [Project inputs →](docs/stip3.md#project-inputs)

## Documentation

| Start here | For |
| --- | --- |
| [The Stip guide](docs/stip3.md) | The engine, the cockpit, CI, promotion, sandboxes, QA, budgets and configuration. |
| [Installation](docs/installation.md) | Clients, scopes, updates and removal. |
| [Cockpit](packages/cockpit/README.md) | Install, build and verify `stip-cockpit`. |
| [Coming from Stip 2](docs/migration-stip3.md) | What replaces each of the seven skills, and what to do with a change in progress. |
| [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) | How to change the engine · What it protects, and what it does not. |

**Stip 2 is archived.** The seven skills, the 32 domain extensions, the OpenCode plugin and the Claude Code mod live on the [`stip-2` branch](https://github.com/BRYANN2K/stip/tree/stip-2). They still install from there, and get no more updates.

## License

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md).
