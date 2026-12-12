# software-architecture — check

## Review lens

Review on Google's code-health axis (approve net health gains, not perfection): duplicate implementations, what each module hides, dependency direction, interface widening. Good work makes the next change easier—single-source logic, one-sentence hidden decisions, smaller interfaces than implementations, tests surviving internal rewrites.

## Observations that count as evidence

- **One implementation**: search finds one implementation (deliberate duplication states reason).
- **Proven dependency rule**: CI fitness check seen failing on deliberate forbidden import (scratch commit/fixture).
- **Interface-only tests**: tests hit public interfaces only and stay green across named internal refactors (rename/split).
- **One-way-door ADRs**: new runtime dependencies, datastores, or services name a simpler alternative and why it lost.
- **Separate structural commits**: history separates tidying from behavior commits.
- **Deployed skeleton**: new systems deployed via real pipeline answering one request in prod-like environment.
- **Not proof**: unchecked diagrams, "clean architecture" claims, green builds alone, line counts, rules never seen failing.

## Failure path to exercise

Decay creeps gradually—test directly: add a forbidden import in a scratch commit so the fitness check fails; apply the deletion test to new modules; count modules touched if the core decision changed (long list = shotgun surgery); swap the test double at each seam.

## Candidate criteria

- `[capability]` lives in one module via `[interface]`; search finds no duplicate.
- `[Domain package]` imports nothing from `[UI/framework/vendor]`; CI fails on violation.
- New runtime dependencies, datastores, or services each have an ADR naming a simpler alternative.
- `[module]` tests use only its public interface; `[named internal refactor]` stays green.
- Walking skeleton serves `[one request]` end-to-end in `[environment]`.
- No `[existing module]` interface widened, or each widening lists callers and reason.

## Limits

Changeability is proven only by future changes; agents verify current structure, not tomorrow's cost. Team familiarity, cross-team ownership, lock-in, and contested one-way doors need human judgment—keep `unverified` with reason/owner.
