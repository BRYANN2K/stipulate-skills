---
doc_type: reference
id: DOC-EXTENSIONS
status: accepted
owner: stip-core
updated: 2026-12-12
---

# Domain extensions — interface v1 and local catalog

The repository ships 32 domain packages, bundled as resources inside `stip-bootstrap`. The seven core skills remain the only Codex/Orca skill discovery entries; extensions are neither 32 additional skills nor executable plugins. The complete installation includes the catalog; normal `$stip-bootstrap` setup makes every package available in the project without selecting it for a change.

Bootstrap maps existing foundations. **Selection for a change happens during stip-explore**, based on affected behavior and material unknowns. An available extension is not automatically selected; a cloud-only change does not activate UX/design. Every domain contributes to the same approved contract.

## Complete installation

```sh
npx skills add BRYANN2K/stipulate-skills --skill '*' --agent codex
```

Then invoke `$stip-bootstrap` in the target project. Its packaged `scripts/setup_stip.py --root /physical/path/to/project` prepares metadata and installs missing catalog packages. Existing configured packages, disabled entries, and customizations are preserved. All packages are available by default; only relevant references are read during exploration and subsequent phases.

## Advanced: selective installation

From this repository, with Python 3.10+ and Git for the workflow:

```sh
python3 scripts/validate_extensions.py
python3 scripts/workflow.py --root /physical/path/to/project bootstrap
python3 scripts/install_extensions.py --project /physical/path/to/project \
  --extension cloud-engineering --extension devops-delivery --dry-run
python3 scripts/install_extensions.py --project /physical/path/to/project \
  --extension cloud-engineering --extension devops-delivery
python3 scripts/workflow.py --root /physical/path/to/project extensions
```

Replace example paths with the target project's physical path. The installer requires an explicit package list, copies packages into `.workflow/extensions/<id>`, and adds configuration entries while preserving other keys. It does not modify AGENTS.md, the project map, or active changes. It rejects symlinks, conflicting configuration, and differing local copies; an identical copy is reused. Writes respect the engine lock, all collisions are checked before copying, and a copy failure removes only newly created directories. Dry-run performs no writes.

Installed packages are self-contained: their four phase references, sources, and editorial cases are local. The engine does not require the source repository path. After installation, use a runtime from any of the seven installed skills or from this repository. The installer and catalog also ship inside `stip-bootstrap`; its `scripts/install_extensions.py` works without the source checkout. The low-level `workflow.py bootstrap` command intentionally creates metadata only, for selective setup and fixtures.

## Select extensions for a change

```sh
python3 scripts/workflow.py --root /physical/path/to/project \
  explore storage-migration --extension cloud-engineering
```

This example does not select devops-delivery even though it is available. `explore correct-copy` without extension options selects no domain. To change a selection during exploration:

```sh
python3 scripts/workflow.py --root /physical/path/to/project \
  select storage-migration --extension cloud-engineering --extension devops-delivery
```

`select` replaces the selection and invalidates previous approval. `extensions` lists available references; `start` reports only selected references. The engine returns paths and digests rather than automatically loading instructions: the agent reads the reference for the relevant phase. Do not load the whole catalog into every prompt.

## Manual configuration and updates

For manual installation, copy a package into the project and **merge** this entry into `.workflow/config.json` without overwriting existing settings:

```json
{
  "schema_version": 1,
  "extensions": {
    "cloud-engineering": {
      "enabled": true,
      "path": ".workflow/extensions/cloud-engineering"
    }
  },
  "settings": {"require_user_approval": true}
}
```

The path may refer to another directory **inside the project**. It must exist before configuration. Absolute paths, `..` traversal, and symlinks are not allowed. `enabled: false` makes a domain unavailable for new selections. Disabling an extension selected by an active change prevents that change from continuing; review its selection and contract first.

The installer rejects destructive updates and differing customized copies. To update, compare source and local files, preserve user changes, and replace only the approved files. Any change to a selected manifest or its four phase references invalidates the change's approval: revise and obtain renewed approval before apply. Sources and evaluation cases are informational and are not part of the v1 digest; requirements derived from them must be recorded in the shared specification. This also applies to English translations of previously installed references.

## Manifest v1

Each package contains:

```json
{
  "schema_version": 1,
  "id": "cloud-engineering",
  "description": "Design reproducible cloud resources with access controls, recovery, health, and cost considerations.",
  "explore": "explore.md",
  "apply": "apply.md",
  "check": "check.md",
  "docs": "docs.md"
}
```

The engine requires only `explore`; all 32 shipped packages provide all four phases. References are relative to the package and cannot use traversal, absolute paths, or symlinks. The engine reads manifests and digests; it executes no extension hook or code. The v1 interface and engine behavior remain unchanged.

## What a package contains: craft, not rules

An extension passes on how a practitioner of its domain thinks, works and judges the result. Each phase file carries one part of that craft:

| File | Craft |
|---|---|
| `explore.md` | Posture ("think like a …"), when the domain matters, reflex questions with a recommended answer, foundations to reuse, the trade's words. |
| `apply.md` | The practitioner's method, fitted to a walking skeleton and vertical slices, and pitfalls written as better practice. |
| `check.md` | The review lens, observations that count as evidence, the failure path to exercise, candidate criteria, and what an agent alone cannot verify before archive (kept as follow-up signals rather than criteria). |
| `docs.md` | The readers and what they need: runbook steps, decision records, release notes, help. |

Workflow mechanics (scope, evidence statuses, approval, authorization) live once in the core skills, which load these files phase by phase. A package therefore never restates them. The writing method is in [Writing for agents](writing-for-agents.md).

External obligations, such as a law, a chosen WCAG level or a security standard, become binding only when the project declares them in its `spec.md`. Otherwise an extension presents them as the practitioner's recommendation.

## Contract, responsibilities, and evidence

Explore classifies existing foundations as **established, inferred, incomplete, missing, or not-applicable**, with evidence or justification. Missing documentation does not prove that a practice is absent. Reuse or complete existing work before replacing it; a domain step may already be satisfied.

Check points are candidates to discuss during explore/validate. The agent adapts them into actual **AC-1, AC-2, etc., unique in the shared specification**; the engine does not remap domain IDs. Apply implements approved decisions. Check compares observations with required outcomes, distinguishes simulations from real environments, and retains failed/unverified results when evidence is missing. Docs contributes domain-specific readers and information to the core stip-docs skill. No domain grants itself approval, changes a threshold to make a result pass, or implicitly publishes work.

Previously authorized actions remain authorized within their scope. Publication, deployment, and external contact require only the authorization actually needed; archive does not trigger them. Objectives that require an operational observation period remain distinct from local tests.

## Catalog verification

```sh
python3 scripts/validate_skills.py
python3 scripts/validate_extensions.py
python3 -m unittest discover -s tests -v
```

Validation inspects 32 manifests, 128 bounded and portable phase references, local links, and 128 editorial cases. Tests cover selective installation, no default selection, cloud without design, collisions, preservation, locking, copy rollback, reference changes, and a full synthetic lifecycle per package with a failing check followed by scoped archive.

These tests verify structural integration with the engine. They do not establish the correctness of Astra's domain choices or a real project's outcomes. Each `evaluation.json` supplies four cases for human or agent evaluation: relevant activation, non-activation, adopting existing work, and an insufficient result. For behavioral evaluation, run each prompt against a suitable fixture, retain decisions and evidence, compare them with expected outcomes, and report discrepancies. Sources were reviewed on September 7, 2026; verify versions and applicability before relying on an evolving rule.

## Catalog

See also the [machine-readable catalog](../extensions/catalog.json). Descriptions support selection without automating it.

| Package | Responsibility |
|---|---|
| [accessibility](../extensions/accessibility/explore.md) | Make anything people perceive or operate work by keyboard, screen reader, zoom, reduced motion and forced colours. |
| [ai-engineering](../extensions/ai-engineering/explore.md) | Features built on language models or relevance ranking, from prompts and agents to RAG and search: graded evals, grounding, injection tests, budgets and fallbacks. |
| [analytics-experimentation](../extensions/analytics-experimentation/explore.md) | Define and instrument how a change will show it worked: success metrics, guardrails, events, dashboards and A/B tests when traffic allows. |
| [api-integrations](../extensions/api-integrations/explore.md) | Consume or expose APIs and webhooks across a party boundary: safe retries, verified webhooks, rate limits, scoped keys and compatible versioning. |
| [backend-engineering](../extensions/backend-engineering/explore.md) | Keep server behaviour correct when requests repeat, race, time out or fail halfway, and enforce access on every object. |
| [build-in-public](../extensions/build-in-public/explore.md) | Share real progress in public when the owner asks: posts, threads, devlogs and Show HN, redacted, backed by the shipped version and on a steady cadence. |
| [cli-tooling](../extensions/cli-tooling/explore.md) | Build command-line tools and terminal UIs that teach people, keep a stable contract for scripts, and always hand the terminal back clean. |
| [cloud-engineering](../extensions/cloud-engineering/explore.md) | Build cloud environments from code on managed services, with workload identities, least privilege, backup policy, matching environments, cost limits and clean teardown. |
| [content-design](../extensions/content-design/explore.md) | Write the text people read to act: labels, errors, empty states, notifications, terminal messages and documentation. |
| [customer-support](../extensions/customer-support/explore.md) | Get users unstuck when the product fails them: actionable errors with reference IDs, help articles, saved replies, escalation and ticket feedback. |
| [data-engineering](../extensions/data-engineering/explore.md) | Build pipelines that rerun to the same answer: declared grain, data contracts, late and duplicate data handled, lineage, and analytics kept off transactional storage. |
| [database-engineering](../extensions/database-engineering/explore.md) | Change schemas, queries and stored data without losing data or stopping the service: constraints, expand–contract migrations, measured indexes and timed restores. |
| [debugging-diagnosis](../extensions/debugging-diagnosis/explore.md) | Fix a defect at its cause: reproduce it with a fast failing signal, find the cause by experiment, and keep a regression test that would have caught it. |
| [design-system](../extensions/design-system/explore.md) | Reuse, add or change shared tokens and components without breaking the products that consume them. |
| [desktop-engineering](../extensions/desktop-engineering/explore.md) | Ship desktop apps that never lose work or freeze, follow each OS's conventions, and install, sandbox, sign and update safely. |
| [devops-delivery](../extensions/devops-delivery/explore.md) | Take each commit to production as one tested artifact: CI, promotion across environments, progressive rollout behind flags, smoke tests and a rehearsed rollback. |
| [frontend-engineering](../extensions/frontend-engineering/explore.md) | Build web interfaces that hold up in every state, network and device, from state and async data to Core Web Vitals and compositor-friendly motion. |
| [identity-access](../extensions/identity-access/explore.md) | Design the identity lifecycle and the access model: who users are, how they prove and recover it, and what each identity may do to which data. |
| [mobile-engineering](../extensions/mobile-engineering/explore.md) | Ship iOS and Android apps, native or cross-platform, that survive process death, poor networks and refused permissions, feel native, and pass store review. |
| [privacy-engineering](../extensions/privacy-engineering/explore.md) | Collect less personal data, and make its purpose, retention, consent and deletion work in code. |
| [product-strategy](../extensions/product-strategy/explore.md) | Frame a change that commits product direction as a bet: the job, who it serves first, the evidence, what to cut and how to tell it paid off. |
| [quality-engineering](../extensions/quality-engineering/explore.md) | Design tests where behaviour is risky: oracles, seams and test sizes, boundary-only doubles, flaky tests, characterization of inherited code, and pre-production load tests. |
| [release-management](../extensions/release-management/explore.md) | Keep the promise to consumers of distributed artifacts: truthful versions, curated release notes, deprecation windows, and licence hygiene. |
| [security-bughunting](../extensions/security-bughunting/explore.md) | Attack what a change exposes (endpoints, inputs, roles, limits, client artifacts) like a pentester, and turn each proven finding into a regression test. |
| [security-engineering](../extensions/security-engineering/explore.md) | Threat-model a change that adds or moves a trust boundary: untrusted input, roles, secrets, dependencies, exposed services, LLM tools or the pipeline. |
| [seo-discoverability](../extensions/seo-discoverability/explore.md) | Make public pages crawlable, indexable and well presented by search and AI engines, and keep private pages out. |
| [software-architecture](../extensions/software-architecture/explore.md) | Shape modules, boundaries, dependency direction, and hard-to-reverse decisions so the system stays cheap to change as it grows. |
| [sre-operations](../extensions/sre-operations/explore.md) | Connect user-perceived reliability to instrumentation, error tracking, objectives, alerts, and incident response. |
| [storytelling](../extensions/storytelling/explore.md) | Tell a true product story in launches, landing pages, demos, READMEs and release notes, with every claim backed by the shipped version. |
| [user-research](../extensions/user-research/explore.md) | Test a costly belief about people with the least research that changes the decision, and run the participant studies other domains hand over. |
| [ux-design](../extensions/ux-design/explore.md) | Design how people complete a task: flows, every state, feedback, recovery and the purpose of motion. |
| [visual-design](../extensions/visual-design/explore.md) | Shape how an interface looks: hierarchy, type, colour, spacing, theming and the feel of motion, terminal screens included. |
