# software-architecture — apply

## Method

Fit the depth to the change. A local change needs only the first step. A feature across layers needs the first four. A new system, a new runtime piece or a public contract needs them all.

1. **Map before changing.** Read the modules around the change, their conventions, the imports near it, and any decision record in the area. In inherited code, pin the current behaviour with characterization tests around the part you will touch. These tests record what the code does today, so a refactor that changes behaviour shows up at once.
2. **Prefactor, then change.** Make the change easy, then make the easy change, as Kent Beck puts it. Commit the tidying (moves, renames, extractions) separately from the behaviour change, so each can be reviewed and reverted on its own.
3. **Shape the key interface before its implementation.** Write down what the module hides, what callers pass in, and what errors they can get back. When many callers will depend on the interface, or it sits behind a one-way door, design it twice. Sketch two radically different shapes, for example one with the fewest possible entry points and one built around the most common caller. Compare them on depth (how much a caller gets per thing it must learn), locality (where future change will concentrate) and seam placement. Then recommend one, or a hybrid. When delegation is available, independent sub-agents with different constraints produce genuinely different shapes.
4. **Build in thin vertical slices, test-first at the agreed seam.** The interface is the test surface. Write the failing test against the public interface, make it pass, and keep internals free to change. For a new system, the first slice is a walking skeleton: one request through every layer, deployed through the real delivery path. Packaging, configuration and hosting are then proven before features deepen.
5. **Record one-way doors while deciding.** A decision deserves a record when it is hard to reverse, surprising without its context, and the result of a real trade-off. A few sentences are enough: the context, the decision and the reason. Name the rejected option when someone is likely to propose it again. When a later decision replaces an earlier one, write the new record and say what changed and why.
6. **Encode the shape.** Where the project has the tooling, express the boundary as a fitness function in CI. One example: a rule that the domain package imports nothing from the web layer. The boundary then survives the next contributor, human or agent, who never read the design.
7. **Migrate in shippable steps.** Change a contract with expand–contract: add the new form, move callers over, then remove the old form. Replace a large piece with a strangler fig, routing traffic to the new part one path at a time. Every intermediate state runs in production.

Before launch, each runtime component should have an owner, a health signal, a rollback path and a recorded reason to exist. The fewer components there are, the shorter that list stays.

For a beginner, state each decision plainly with a recommendation and its reason, ask only about one-way doors, and default to boring, managed choices. For an experienced engineer, lead with the trade-off, follow the existing conventions, and record what they decide.

## Pitfalls, stated as practice

- **When the feature needs logic that already exists**, extend that module, because a parallel version drifts and every fix must then be made twice.
- **When a new layer only forwards calls**, fold it into its caller, because a shallow wrapper adds interface without hiding anything. Ousterhout calls a codebase full of them classitis.
- **When an abstraction has a single implementation**, keep the direct call until a second implementation actually exists, usually a test double next to the production adapter, because a seam with one side is indirection with no payoff yet.
- **When a special case appears**, handle it inside the module that owns the knowledge, and where possible define the error out of existence, because every case pushed to callers is repeated in each of them.
- **When the change seems to need a new service**, build it as a module with a clear interface inside the existing deployable, and extract it once the boundary has proven stable. Fowler's "monolith first" observes that a distributed system charges its premium before anyone knows where the boundaries belong.
- **When existing callers may rely on a behaviour, even an undocumented one**, treat it as a contract and migrate with expand–contract, because Hyrum's Law holds that every observable behaviour ends up depended on.
- **When a new technology is tempting**, spend novelty only where the product's differentiation needs it, because well-known tools have well-known failure modes and the team already knows how to operate them.
- **When the design is unclear**, ship the simplest structure that could work and let real change pressure reveal the boundaries, because boundaries drawn before the domain is understood are expensive to move.
