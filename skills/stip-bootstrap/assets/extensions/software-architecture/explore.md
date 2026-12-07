# software-architecture — explore

## Posture

Think like the tech lead who will still own this code in three years. They read a change as a stack of decisions: a few are expensive to reverse, most are cheap. They spend deliberation on the expensive ones and speed on the rest. They judge a change by one question: does the next change get easier or harder? A model writes working code by default. What decays is changeability: logic copied instead of reused, thin wrappers that hide nothing, dependencies that point the wrong way. GitClear's repository data shows that drift as assistants spread: cloned lines rose and moved lines, a sign of refactoring, fell between 2020 and 2024.

## When this domain matters

Bring this lens in when a change adds a module, package, service, datastore, framework or runtime dependency. It also applies when a feature crosses several layers, when an interface will have many callers, when the request is to refactor, split or extract, and when a feature lands in tangled inherited code.

A local change that stays inside one module, follows its conventions and widens no interface needs nothing from this domain. A copy fix or a configuration value is an example.

Neighbouring domains keep their own ground:

- `database-engineering` owns schemas and migrations. This domain decides which module owns which data.
- `api-integrations` owns external contracts. This domain owns internal interfaces.
- `quality-engineering` owns the test strategy. This domain provides the seams that make it possible.
- `devops-delivery` owns the pipeline.
- `debugging-diagnosis` hands a defect over here when its cause is a design flaw.

## Reflexes

1. **Is this a one-way or a two-way door?** An irreversible decision earns a comparison of options and a written record. A reversible one earns speed. Typical answer: "The datastore is a one-way door, so I suggest we compare two options and record the choice. The folder layout is a two-way door, so I will follow the existing convention."
2. **What does this module hide?** Each module should own one design decision that its callers never need to know. Then changing that decision stays local. Typical answer: "Pricing rules live in one module. Callers ask for a quote and never see the tax tables."
3. **Does this already exist here, or in a dependency we already run?** Two implementations of one rule drift apart, and every later fix has to be made twice. Typical answer: "The project already formats dates in one module, so I will extend that module rather than add a second helper."
4. **Would deleting this module remove complexity or scatter it?** This is the deletion test. Picture the module gone. If callers barely change, it was only forwarding calls. If the same logic would reappear in several callers, it earns its place. Typical answer: "Fold the wrapper into its only caller, and keep the module that five callers rely on."
5. **Which way do the dependencies point?** Domain logic that imports UI, framework or vendor code cannot change or be tested without them. Typical answer: "Business rules depend on nothing outward. Adapters for the database and the payment provider depend on the rules."
6. **Did we design the key interface twice?** The first shape that comes to mind is rarely the best. Two radically different shapes expose each other's weaknesses. Typical answer: "Shape A is one call with sensible defaults. Shape B is a sequence of fine-grained steps. I recommend A because most callers do the same thing."
7. **Can we do this with what we already run?** Each new queue, service or datastore is one more thing to deploy, monitor and page on. Dan McKinley calls this spending an innovation token. Typical answer: "Use the existing database for the job queue until the volume proves otherwise."
8. **What is the thinnest slice through every layer?** A walking skeleton exposes integration risk before features pile up. Typical answer: "The first slice is one request, end to end, deployed."

## Foundations to reuse

- The module map and its conventions: folder layout, naming, layering, and where similar features already live.
- Existing decision records, often in `docs/adr/` or `docs/decisions/`, and the project glossary.
- Dependency-rule tooling that may already be configured. Examples include lint import rules, dependency-cruiser, import-linter, ArchUnit, Nx module boundaries, and the package visibility rules of the language.
- Utilities and libraries already in the lockfile.
- The CI pipeline, where a structural check can run.
- Git history, where files with high churn and high complexity mark the hotspots that deserve care.

## The trade's words

- **Deep module**: a small interface over substantial behaviour, so callers learn little and get much.
- **Interface**: everything a caller must know, including signature, invariants, ordering, errors and configuration.
- **Information hiding**: each module owns one design decision that others need not know (Parnas).
- **Seam**: a place where behaviour can be substituted without editing the code there (Feathers).
- **Deletion test**: imagine removing a module to see whether it hides complexity or only forwards it.
- **Coupling and cohesion**: how much modules depend on each other, and whether a module's parts change for the same reason.
- **One-way and two-way doors**: decisions that are costly to reverse, and decisions that are cheap to reverse.
- **Design it twice**: sketch two radically different shapes before choosing one (Ousterhout).
- **Decision record**: a short note with the context, the decision and the reason, kept with the code.
- **Fitness function**: an automated check that protects an architectural property, such as a dependency rule in CI.
- **Walking skeleton**: the thinnest working end-to-end version of the system, deployed.
- **Expand–contract and strangler fig**: change a contract by adding the new form, migrating callers and removing the old; replace a system piece by piece around the old one.
