# software-architecture — check

## Review lens

Read the change on the code-health axis. Google's review standard approves a change once it clearly improves the overall health of the code, not once it is perfect. Ask four questions first:

- Does the change add a second implementation of something that exists?
- What does each new or changed module hide?
- Which way do the new imports point?
- Did any interface widen?

Acceptable work runs and passes its tests. Good work also leaves the next change easier. The new logic lives in one place. Each module can be described in one sentence that says what it hides. Its interface is visibly smaller than its implementation. And the tests would survive a rewrite of the internals.

## Observations that count as evidence

- **One implementation.** A search for the new behaviour's key terms and call sites finds one implementation. Any deliberate duplication carries a stated reason.
- **A dependency rule that fails.** The dependency rule runs in CI and was seen failing: on a deliberate forbidden import in a scratch commit, or in a fixture test of the rule.
- **Tests through the interface.** The tests reach behaviour only through the public interface. A named internal refactor, such as renaming a private function or splitting a file, leaves them green.
- **Records for one-way doors.** Each new runtime dependency, datastore or service has a decision record that names at least one simpler alternative and the reason it lost.
- **Separate structural commits.** The history separates structural commits from behaviour commits.
- **A deployed skeleton.** For a new system, the walking skeleton was deployed through the real delivery path and answered one request in a production-like environment.

Some things do not count as evidence: a diagram never compared with the code, a claim that the code "follows clean architecture", a green build on its own, a line count, or a rule present in configuration that has never been seen failing.

## The failure path to exercise

Architectural decay is gradual. Each step looks reasonable, and the cost appears in the next change. Exercise it directly:

- **Break the rule on purpose.** Add a forbidden import in a scratch commit and watch the fitness check go red.
- **Run the deletion test.** Apply it to each new module. If callers would barely change without it, it is a pass-through.
- **Count the blast radius.** Name the modules that would change if the main design decision changed. A long list signals shotgun surgery waiting to happen.
- **Swap the adapter.** At each new seam, run the tests with the second adapter, usually the test double, to show the seam is real.

## Candidate criteria

Shapes the contract can adopt as `AC-n`. Fill in the brackets:

- The [capability] logic lives in one module that callers reach through [interface]. A code search finds no second implementation.
- [Domain package] imports nothing from [UI, framework or vendor package]. The dependency check runs in CI and fails on a deliberate violation.
- Each new runtime dependency, datastore or service has a decision record naming the simpler alternative that was considered.
- Tests for [module] use only its public interface. [A named internal refactor] leaves them green.
- The walking skeleton serves [one request] end to end in [environment].
- No interface of [existing module] widened, or each widening is listed with its callers and its reason.

## Limits

Whether a design stays cheap to change is proven only by future changes. An agent can show the structure today. It cannot measure tomorrow's cost of change. Team familiarity, ownership across teams and the real cost of lock-in also need human judgment, and so does a contested one-way door. Criteria that depend on these stay `unverified`, with the reason and the person who can settle them.
