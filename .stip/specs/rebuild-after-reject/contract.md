# rebuild-after-reject: rebuild a rejected spec once it is approved again

## Why
The loop promises: reject a build with a reason, correct the contract, approve again, and the next run rebuilds. It does not. The first build left its branch `bot/<id>`, so the next run stops the spec with `branch bot/<id> already exists. Delete it or reject the spec.`, although the spec was just rejected. The tech lead has to close the pull request and delete a worktree, a local branch and a remote branch by hand, and hope that nothing in them mattered. The evidence, the decisions and the review of the rejected build also stay in the spec's state, where they read as those of the new one.

## Scope
- When a run starts an approved spec that has an earlier rejected build, the engine first sets that build aside, then starts as usual on a new `bot/<id>` from the base branch:
  1. uncommitted work in the old worktree is committed on the old branch;
  2. the old branch is kept as the local branch `rejected/<id>-<n>`, where n is the first free number from 1; its worktree is removed;
  3. on GitHub, the old pull request is closed with a comment that gives the rejection's reason, and the remote `bot/<id>` is deleted.
- Nothing is lost: the kept branch holds every commit, the remote's included. When the remote branch has commits that the local one does not have, the engine fetches them first; when the two have diverged, or when the old pull request was merged, it changes nothing, and the spec does not start, with a message that says why.
- The spec's state gets `previous_builds`: a list of `{"branch", "pr", "rejection", "at"}`, one for each build set aside. `evidence`, `decisions` and `review` start empty for the new build. `status --json` shows `previous_builds` (`[]` without one).
- A `bot/<id>` branch that no rejected build explains is refused as today.
- docs/stip3.md: what happens to a rejected build, where its commits are, and how to delete them.

## Out of scope
- Deleting `rejected/*` branches.
- Stacked specs: when another open pull request is based on `bot/<id>`, the spec does not start, with a message that names it.
- Continuing the rejected build instead of starting over.

## Acceptance criteria (EARS)
- AC-1: When a run starts a spec that was built, rejected and approved again, the engine shall build it on a new `bot/<id>` from the base branch, up to its pull request.
- AC-2: When it does, the old branch's last commit, with the uncommitted work of its worktree committed, shall be the tip of `rejected/<id>-1`; for a second rejection, `rejected/<id>-2`.
- AC-3: When the spec has a pull request on GitHub, the engine shall close it with a comment that holds the rejection's reason, delete the remote branch, and open a new pull request.
- AC-4: If the old and the remote branch have diverged, or the old pull request was merged, or another open pull request is based on the branch, then the engine shall change no branch, close nothing, not start the spec, and say why.
- AC-5: The new build's `evidence`, `decisions` and `review` shall hold nothing of the rejected build, and `previous_builds` shall name its branch, pull request and rejection.
- AC-6: If `bot/<id>` exists and the spec has no rejected build, then the engine shall refuse to start it, as today.
- AC-7: When a reader opens docs/stip3.md, it shall explain `rejected/<id>-<n>` and `previous_builds`.

## How it is tested
The engine runs in a throwaway repository, with the fake agents of the unit tests, a bare origin and a fake gh that logs its calls.
- AC-1, AC-2, AC-5: without GitHub
  1. Build a spec, leave a file in its worktree, reject it with a reason, approve it again, run. Then reject and approve it once more, and run.
  → Each run ends `pr` and proven; `rejected/<id>-1` has the left file and descends from the old tip; `rejected/<id>-2` exists; `previous_builds` has two entries; the last build's evidence has one attempt.
- AC-3: with GitHub
  → gh got `pr close` for the first pull request with the reason, then a second `pr create`; the remote `bot/<id>` is the new build.
- AC-4: a commit pushed to the remote by hand on a diverged history
  → The remote and the local branches are unchanged, no `pr close`, the output says `diverged`. The same for a merged pull request (`merged`) and a stacked one (its URL).
- AC-6: a branch made by hand → refused with `already exists`. AC-7: the docs.

## Builders' latitude
- Decide alone: the comment's wording, the order of the steps as long as a failure in the middle loses nothing and the next run can finish the job.
- Park: deleting a branch without keeping its commits, any force push.

## Risks and rollback
- It closes a pull request and deletes a remote branch without a person watching. Only after the tech lead rejected the build and approved the spec again, and only when its commits are kept locally.
- Rollback: revert the merge commit; `git branch bot/<id> rejected/<id>-1` gives a build back.
