# software-architecture — apply

## Method

Scale depth: step 1 for local changes; 1–4 for cross-layer features; all for new systems, runtime pieces, or public contracts. Beginners: state decisions plainly with recommendation/reason, ask only on one-way doors, default to boring managed choices; experienced engineers: lead with trade-offs, follow conventions, record decisions.

1. **Map before changing**: read neighboring modules, conventions, imports, ADRs; in inherited code, pin behavior with characterization tests first.
2. **Prefactor, then change** (Kent Beck): commit structural tidying (moves, renames, extractions) separately from behavior changes.
3. **Shape key interface first**: define hidden decision, inputs, errors; for multi-caller or one-way interfaces, design it twice (radically different shapes—parallel sub-agents with distinct constraints help), comparing depth, locality, seam placement.
4. **Build thin vertical slices, test-first at the seam**: test only through public interfaces so internals stay malleable; for new systems, deploy a walking skeleton through the real pipeline first.
5. **Record one-way doors while deciding**: write context, decision, reason, rejected options likely to resurface; supersede replaced ADRs explicitly.
6. **Encode the shape**: enforce key boundaries via CI fitness function (e.g., domain imports no web layer).
7. **Migrate in shippable steps**: evolve contracts via expand–contract and replace systems via strangler fig so every intermediate state runs in prod; pre-launch, give each runtime component an owner, health signal, rollback path, and recorded reason to exist.

## Pitfalls

- **Parallel implementations**: extend existing logic—copies drift and double fixes.
- **Shallow wrappers ("classitis")**: fold pass-throughs into callers; interfaces must hide complexity.
- **Single-implementation abstractions**: keep direct calls until a second implementation (test double beside prod adapter) exists.
- **Leaking special cases**: handle edge cases inside the owning module; define errors out of existence where possible.
- **Premature microservices ("monolith first")**: build a bounded module inside the deployable first; extract once boundaries stabilize.
- **Breaking undocumented behavior (Hyrum's Law)**: treat observable behavior as contract; migrate via expand–contract.
- **Unnecessary novelty**: spend innovation tokens only on product differentiation.
- **Speculative boundaries**: when unclear, ship the simplest structure and let change pressure reveal boundaries.
