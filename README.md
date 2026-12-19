<div align="center">

<img src="assets/banner.png" alt="stip. Your coding agent, working like a tech lead. Explore, validate, you approve, apply, check, docs, archive." width="100%">

<br>

[![Core skills](https://img.shields.io/badge/core_skills-7-F59E0B?style=flat-square)](#how-it-works)
[![Domain extensions](https://img.shields.io/badge/domain_extensions-32-1D2027?style=flat-square)](#domain-craft)
[![Stip 3](https://img.shields.io/badge/Stip_3-preview-F59E0B?style=flat-square)](#stip-3-preview-build-while-you-sleep)
[![Python](https://img.shields.io/badge/Python-3.10%2B-1D2027?style=flat-square)](#quick-start)
[![License](https://img.shields.io/badge/license-Apache--2.0-1D2027?style=flat-square)](LICENSE)
[![X — @bryann2k_dev](https://img.shields.io/badge/%40bryann2k__dev-000000?style=flat-square&logo=x&logoColor=white)](https://x.com/bryann2k_dev)

Seven Agent Skills for Codex, Claude Code, Grok Build and OpenCode v2: explore, validate, apply, check, document and archive each change.
Skills only, with no third-party dependency: the engine needs just Python and Git, and runs offline.

```sh
npx github:BRYANN2K/stipulate-skills --agent codex
```

[Quick start](#quick-start) · [What you get](#what-you-get) · [How it works](#how-it-works) · [Stip 3 preview](#stip-3-preview-build-while-you-sleep) · [Domain craft](#domain-craft) · [Integrations](#optional-integrations) · [Guide](docs/getting-started.md)

</div>

---

## What you get

Each skill carries a tech lead's craft for its phase. In practice, your agent:

- **Learns your project first.** Bootstrap scans the repository for facts and agrees on its intent with you. It then proposes a first change: `foundations` for a new project, `docs-alignment` for an existing one.
- **Interviews before it builds.** Explore asks numbered questions, each with a recommended answer: the problem, the appetite, the smallest useful version, one-way or two-way door, a premortem, the success signal in production.
- **Writes a contract you approve.** Validate sets observable `AC-n` criteria and an out-of-scope list. It plans a walking skeleton, then vertical slices with agreed test seams.
- **Builds test-first.** Apply works red, green, refactor, one slice at a time. It never weakens a test to make it pass.
- **Reviews on two axes.** Check reconciles every criterion with fresh evidence, then reviews code health. What it cannot verify stays unverified.
- **Leaves a trail for whoever runs it.** Docs adds a runbook when the change reaches production, and a decision record for each one-way door. Archive writes a scoped commit and a short retro.

On the **behavioural & E2E bench** (SWE-2.1), Stip scores **19.7 out of 20** (up from 14.8) on explore interviews, keeps **100 %** on 64 extension-selection cases and **100 %** discrimination on 64 check-verdict cases (32 insufficient + 32 sufficient), cuts core instruction & extension tokens by **45 %** (`AGENTS.md` -53 %, `explore.md` -59 %), passes **3/3 executable E2E Git tasks (10/10 hidden tests)** against **1/3 (5/10)** for the bare agent (152s vs 179s), and wins blind full-pipeline review on the 6-year SWE persona (**8/8/8 vs 8/7/7**, 29 % faster) while scoring **9/10 Security** on the non-technical beginner persona (where a bare agent remains faster on tiny one-file scripts). [Baseline →](docs/evaluations/2026-12-11-bench-baseline.md) · [Findings →](docs/evaluations/2026-12-11-bench-findings.md) · [Full optimization & E2E report →](docs/evaluations/2026-12-12-token-and-score-optimization.md) · [How the bench works →](evals/README.md)

## How it works

<img src="assets/workflow.png" alt="The Stip workflow: bootstrap once, then explore, validate with your approval, apply, check, document, and archive with one local commit." width="100%">

**You own the agreement.** You read the Markdown spec, edit it or ask for revisions, then approve its current version. The agent builds only what you approved. A failed check returns to apply; a new requirement returns to validate. Bootstrap runs once per project, and each new change starts at explore.

| Skill | What it does | The craft it brings |
| --- | --- | --- |
| [stip-bootstrap](skills/stip-bootstrap/SKILL.md) | Adopts a new or existing project. | A dependency-free **scan** (stack, CI, deploy, docs, doc drift), agreed intent, a **production map**, a glossary and a first change. |
| [stip-explore](skills/stip-explore/SKILL.md) | Turns an idea into shared understanding. | A **tech-lead interview** in rounds, with a recommended answer to each question. |
| [stip-validate](skills/stip-validate/SKILL.md) | Turns the discussion into a contract you approve. | `AC-n` criteria, an out-of-scope list, a **walking skeleton** and **vertical slices**, test seams, expand–contract and rollback paths. |
| [stip-apply](skills/stip-apply/SKILL.md) | Builds within the approved scope. | Prefactoring, then **red, green, refactor** at the agreed seams. |
| [stip-check](skills/stip-check/SKILL.md) | Reconciles every criterion with current evidence. | A **two-axis review**: the spec, then code health. The failure path is exercised. |
| [stip-docs](skills/stip-docs/SKILL.md) | Documents the verified behaviour. | A **runbook** (deploy, verify, roll back), "it's working if" signs, release notes and decision records. |
| [stip-archive](skills/stip-archive/SKILL.md) | Promotes the accepted spec and closes the change. | A scoped local commit that explains why, a **retro**, and what remains before production. |

A local engine, offline and without telemetry, enforces the order and a few hard locks, listed [below](#what-the-engine-locks). The skills carry the judgement.

## Stip 3 preview: build while you sleep

Stip 3 makes you the tech lead of a small team of agents. You argue an idea into shape and approve an executable contract. The engine then builds it unattended, independent specs in parallel, overnight if you like. In the morning you review draft pull requests that carry their own evidence, try them, and merge.

### Why Stip 3

The seven skills make an agent careful, but you still drive every step. You chain the skills by hand, nothing moves while you are away, and shipping stays slow. Stip 3 splits the work differently:

- **You work upstream; agents do the rest.** Your part is the idea, the product, the design system and art direction, the screens and the MVP, shaped with AI partners rather than alone. Then you approve the specs and their tests, try the result and merge the PRs. Everything in between is the agents' job.
- **Agreement has to be earned.** Before any spec, the agent pushes back for three or four rounds, with the strongest counter-argument, a pre-mortem and an alternative. Agreeing too early is the failure this step exists to prevent.
- **One idea, several specs, built in parallel.** The engine loops on the acceptance criteria until they pass, then checks that the docs were written. You never chain a skill by hand.
- **Proof, not claims.** The engine runs the tests itself. A spec is green only when the engine has seen it pass.
- **Your files are the source.** `PRODUCT.md`, `DESIGN.md`, `ARCHITECTURE.md` and `AGENTS.md` tell the agents what to build. Specs cite them, and no agent may change them.
- **A team of bots can run it.** Every action is a CLI command, and every state is versioned JSON. So a team of agents (a lead, a PM, QA, design, ops, and a fresh dev per task) can run Stip from an orchestrator, through the same commands as you.
- **It works anywhere.** Python and Git are enough, on any machine or host. Every integration is optional.
- **You see everything and decide fast.** In every project, the cockpit shows what waits for you, and turns each decision into a single key.

### How it runs

| Step | Who | What happens |
| --- | --- | --- |
| [stip-define](skills/stip-define/SKILL.md) | You and the agent | At least three rounds of pushback (the strongest counter-argument, a pre-mortem, an alternative), then specs with EARS criteria and acceptance tests that fail today. |
| Approve | You | `python3 .stip/stip.py approve <id>` locks the contract and its tests under one hash. |
| [stip-build](skills/stip-build/SKILL.md) | The engine | One fresh agent per attempt, in the spec's own worktree. The engine runs the tests itself, counts attempts and cost, has a fresh reviewer read the diff, then opens a draft PR. A question outside the contract parks the spec, and the run moves on. |
| Decide (optional) | You | `stip-cockpit` (below) puts what needs you first: a parked question, a PR to review, a draft to approve. `python3 .stip/stip.py tui` is the dependency-free monitor. |
| Morning review | You | `status`, `try <id>`, then `accept <id>` to merge, `answer <id>` for a parked question, or `reject <id>`. |

- **Green means the engine saw it.** The acceptance tests, the repository checks and the docs check all ran on the PR's commit, not just in an agent's report.
- **The contract holds.** An agent's change to the contract or its tests is reverted and costs an attempt. Only you approve, answer and merge.
- **Parallel without collisions.** Specs that own disjoint files build together. Overlapping ones wait for the merge, and dependent ones stack.
- **Same night on every machine.** Night agents ignore your personal settings, hooks, MCP servers and the instruction files above the repository.

The prototype ran twice on a lab project: 3 stacked specs in 16 minutes ($4.43), then 2 parallel specs with draft PRs on GitHub in 8 minutes ($3.75). With the engine driving, the last run built 2 parallel specs in 2 minutes ($1.68). Each PR stayed under 400 lines, and CI passed on both.

### The cockpit

A night of agents produces more than you can read. `stip-cockpit` is the tech lead's view of a project, in the terminal:

- **Home** shows the project's progress and what needs you, most urgent first, beside every spec.
- **Contract** shows the contract beside its tests, for approval.
- **PR** shows the evidence for each criterion, the review, the decisions and the try kit, for merging or sending back.
- **Live** follows an agent's steps and its log.

It is built like the TUI of [sbx-burner](https://github.com/BRYANN2K/sbx-burner), the same author's sandbox lab: the same stack (Go, Bubble Tea, Lip Gloss, an embedded terminal), the same look, and Stip's octopus in braille. The two tools feel like one family.

It adds no logic of its own. The engine stays the only source of truth: the cockpit reads `stip.py status --json`, and every key runs a `stip.py` command that you could type yourself. Two guards slow down reflex approval:

- you approve only after scrolling the contract and its tests to the end;
- you merge only after trying the PR, or after writing why you skip the try.

```sh
go install github.com/BRYANN2K/stipulate-skills/packages/cockpit/cmd/stip-cockpit@stip3
```

Install only the preview skills, then bring an idea:

```sh
npx skills add BRYANN2K/stipulate-skills --skill stip-define stip-build --agent claude-code
```

```text
/stip-define I want to export my links as CSV. Challenge me.
```

The engine needs Python 3.10+ and Git. By default its agents are Claude Code (`claude -p`), and any CLI that reads a prompt on stdin can replace them. The seven skills above are unchanged.

Still to build:
- trying a PR in a fresh sandbox from the cockpit, with sbx-burner;
- QA recipes in sbx-burner (scenarios, personas, design conformance, accessibility), run lightly on each PR and in full at promotion;
- CI and branch rules generated at setup;
- promotion from `dev` to `staging` and `main`, which you review at `staging`;
- builders running in sandboxes, before bots work unattended on your machine;
- signed cockpit binaries, and scheduled runs.

[How Stip 3 works →](docs/stip3.md) · [Migrating from Stip 2 →](docs/migration-stip3.md)

## Quick start

You need **Node.js 22.20+** for the installer, **Python 3.10+** and **Git**, plus a supported coding client.

1. **Install the skills** from your project directory:

   ```sh
   npx github:BRYANN2K/stipulate-skills --agent codex
   ```

   Replace `codex` with `claude-code` or `opencode`, or list several. For those two clients, the same command adds an [optional integration](#optional-integrations).

2. **Bootstrap the project.** Open it in your coding client and send this in the chat:

   ```text
   $stip-bootstrap Adopt this repository. Preserve its conventions and map the project.
   ```

   Use `/stip-bootstrap` in Claude Code, Grok Build and OpenCode. These are chat prompts, not shell commands. For a new project, run `git init` first and describe what you want to build.

3. **Explore a first change:**

   ```text
   $stip-explore Let's add a sign-in flow. Help me define the scope and acceptance criteria.
   ```

Add `--preview` to the first command to also install the [Stip 3 preview](#stip-3-preview-build-while-you-sleep) skills. Global installs, Orca, skill-only and dry-run options, updates and removal are in the [installation guide](docs/installation.md). The [getting started guide](docs/getting-started.md#walk-through-your-first-feature) walks one feature from idea to archive.

## Domain craft

**32 optional extensions**, and still seven entry points. Each one passes on how a practitioner of its domain thinks and judges the work: a posture, reflex questions with recommended answers, a method, pitfalls and a review lens. They are craft, not rules: local reference files, not extra skills or executable plugins.

| Family | Extensions |
| --- | --- |
| Product and experience | `product-strategy`, `user-research`, `storytelling`, `ux-design`, `visual-design`, `design-system`, `content-design`, `accessibility` |
| Architecture and engineering | `software-architecture`, `debugging-diagnosis`, `frontend-engineering`, `backend-engineering`, `api-integrations`, `database-engineering`, `mobile-engineering`, `desktop-engineering`, `cli-tooling` |
| Infrastructure and operations | `cloud-engineering`, `devops-delivery`, `sre-operations`, `release-management` |
| Data, AI, and assurance | `data-engineering`, `ai-engineering`, `analytics-experimentation`, `quality-engineering`, `security-engineering`, `security-bughunting`, `identity-access`, `privacy-engineering` |
| Reach and support | `build-in-public`, `seo-discoverability`, `customer-support` |

Bootstrap makes all 32 available; **explore selects** the few a change needs, and the agent reads only their references for the current phase. [Setup, selection and updates →](docs/extensions.md)

## What the engine locks

- **Approval belongs to a version.** Changes to the bound contract or selected extension guidance invalidate it.
- **Completion needs evidence.** Missing or failed criteria block progression; check is tied to the source snapshot.
- **Commits stay scoped.** Archive rejects stale evidence and conflicting Git state rather than absorbing unrelated work.
- **Publishing is separate.** Archive creates a local commit. It does not push or deploy.

Limits: evidence is an attestation, and the engine checks its shape and snapshot, not its truth. Passing the workflow does not make a product production-ready, and a ship step that deploys is planned but not built. [Guarantees and limits →](docs/getting-started.md#guarantees-and-limits)

## Your project's files

```text
AGENTS.md          # Project instructions and workflow guidance
.workflow/
  project.md       # Intent, project map, commands, known gaps
  config.json      # Available extensions and settings
  org/             # Optional: roles, model tiers, lanes and gates, as code
  specs/           # Currently accepted behaviour
  extensions/      # Installed domain packages
  changes/<id>/    # proposal, spec, tasks, evidence, state
  archive/         # Closed changes
```

Bootstrap preserves your existing files and adds one bounded block to `AGENTS.md`. A change folder appears only when you explore that change. [Full layout →](docs/getting-started.md#what-lives-in-your-project)

## Optional integrations

Stip works with the skills alone. Codex, and Claude Code without the mod, can delegate to their own [native subagents](docs/native-agents.md). Two optional integrations add orchestration and a live view inside one client.

### OpenCode v2 plugin

`--agent opencode`, the launcher's default, also installs seven `/stip-*` commands and a native plugin. The plugin adds a **workflow sidebar**, native subagent workers, and `/stip-settings` to choose a model per role. It downloads locked JavaScript dependencies and targets OpenCode 2 beta-19296; `--no-opencode-plugin` skips it.

<img src="assets/screenshots/opencode-sidebar.png" alt="Stipulate sidebar showing Bootstrap and Explore complete, Validate awaiting approval, two selected extensions, and no tracked workers yet." width="280">

[Orchestration guide](docs/orchestration.md) · [Panel and settings](docs/opencode-plugin-ui.md) · [Installation](docs/installation.md)

### Claude Code mod

`--agent claude-code` also installs the `stipulate` mod. It adds a band above the prompt, a `/stip` pane, and workers per role that can run in isolated Git worktrees. **Approval comes only from you**, and workers are denied edits outside their owned paths. These guards coordinate inside Claude Code; they are not an operating-system sandbox. The mod API is early access, qualified on Claude Code 2.1.293, 2.1.294 and 2.1.296.

<img src="assets/screenshots/claude-code-3-apply.jpg" alt="Stip pane in Apply: two Haiku workers running in isolated worktrees with their live steps, a third task ready to delegate, the plan graph and the criteria ruler at 0 of 11." width="600">

[Claude Code mod guide](docs/claude-code-plugin.md) · [Orchestration guide](docs/orchestration.md) · [Installation](docs/installation.md)

## Documentation

| Start here | For |
| --- | --- |
| [Installation](docs/installation.md) | Every install variant, client, scope, update and removal. |
| [Getting started](docs/getting-started.md) | A first feature from idea to archive, troubleshooting, guarantees and limits. |
| [Client setup](docs/clients.md) | Per-client installation, commands and verification. |
| [Workflow reference](docs/workflow.md) | Lifecycle commands, contracts, state and evidence. |
| [Domain extensions](docs/extensions.md) | Package installation, selection and contribution rules. |
| [Writing for agents](docs/writing-for-agents.md) | How skills and extensions are written: craft, not rules. |
| [Native orchestration](docs/orchestration.md) | Plans, tools, worker records, runtime commands and rebase. |
| [Organization as code](docs/org.md) | Roles (`access: read-only`), tiers, lanes, gates (`on_fail`), scorers, `org retro`, OFS v0.1 export and `export-bench`. |
| [Engineering docs standard](docs/engineering-docs-standard.md) | Dual Human + Agent doc standard (PRD, TDR, ADR, System Design, C4/Mermaid, Runbook, Postmortem), [templates](docs/templates/), and 5-step legacy migration. |
| [JSON Schemas](schemas/) | Strict 2020-12 schemas (`^x-` open extensions) for org, roles, scorers, plans, config, and extensions + [CI guard](docs/ci-guard.yml). |
| [Claude Code mod](docs/claude-code-plugin.md) | Mod installation, use, settings, enforcement limits and re-qualification. |
| [Bench baseline](docs/evaluations/2026-12-11-bench-baseline.md) | The behavioural bench before and after the craft rewrite: method, results, limits. |
| [Bench findings](docs/evaluations/2026-12-11-bench-findings.md) | The fixes the baseline led to, measured under the same judges. |
| [Token & score optimization](docs/evaluations/2026-12-12-token-and-score-optimization.md) | Context compression (-45 % tokens), 3-block Round 1 (18.87/20), and 64-case check discrimination (100 %). |
| [Stip 3 (preview)](docs/stip3.md) | Discuss, approve an executable contract, let the engine build it unattended and in parallel, review draft PRs in the morning. |
| [Contributing](CONTRIBUTING.md) | Engine changes and validation commands. |
| [Security](SECURITY.md) | Boundaries and security reporting. |

## License

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md).
