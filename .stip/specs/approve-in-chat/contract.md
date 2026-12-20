# approve-in-chat: Approve or reject a spec by saying so in the chat

## Why
The human reads a spec wherever they like and says in the chat that they accept it ("je valide events-log"). Today that word is not enough. `init` writes Claude Code deny rules that stop the conversation's agent from running `approve` and `reject`, and the stip-define skill tells the agent to ask the human to type the command. The human then has to open the cockpit or a terminal to repeat a decision they already gave. The cockpit is meant to stay optional: the engine's CLI is the source of truth, and the chat is a valid way to decide. Builders must still never approve, reject, answer or merge their own work.

## Scope
- `init` no longer writes the deny rules `Bash(*stip.py approve*)` and `Bash(*stip.py reject*)`. It still writes the others: acceptance tests, approved specs, `answer`, `accept` and `gh pr merge`.
- `init` run again on a project removes exactly those two old rules from `.claude/settings.json`, and keeps every other rule and key, including the user's own.
- Every agent the engine starts with the `claude` command gets deny rules for `approve`, `answer`, `reject`, `accept` and `gh pr merge` in the `--settings` JSON the engine already passes (beside `claudeMdExcludes`). `STIP_AGENT` still makes those commands refuse to run.
- `approve <id>` and `reject <id> <reason>` take an optional `--said "<words>"`: the human's own words that carried the decision. The engine keeps them under `said` in the history entry of that decision (`approved` or `rejected`), so `status --json` shows them. Without `--said`, the entry has no `said` key.
- `skills/stip-define/SKILL.md`: the decision stays the user's. When the user says in the chat that they approve named specs, the agent runs `python3 .stip/stip.py approve <id> --said "<their words>"` for exactly those specs, and never on inference, silence or its own judgment. The cockpit and the terminal remain possible.
- `skills/stip-build/SKILL.md`: the same rule for sending a spec back with `python3 .stip/stip.py reject <id> "<reason>" --said "<their words>"`. `answer`, `accept` and `gh pr merge` stay the user's own commands, and the agent never runs them.
- `docs/stip3.md`: the approval and morning-review steps say that the user can approve or reject in the chat, which the agent records with `--said`. The guard paragraph says builders are blocked by `STIP_AGENT` and by the deny rules the engine passes them.
- The generated copies (`skills/stip-build/scripts/`, `skills/stip-define/scripts/`) are regenerated with `scripts/build_skills.py`.

## Out of scope
- Answering a parked question or merging a PR in the chat: `answer` and `accept` stay the human's own commands.
- The cockpit: its keys stay as they are, without `--said`.
- Proving that the words came from the human: the agent's honesty and the history are the guard.
- Changing `.claude/settings.json` of existing projects other than through `init`.

## Acceptance criteria (EARS)
- AC-1: When `init` sets up a project, the system shall write deny rules for `answer`, `accept` and `gh pr merge`, and none for `approve` or `reject`.
- AC-2: When `init` runs on a project whose `.claude/settings.json` holds the old `approve` and `reject` deny rules, the system shall remove those two rules and keep every other rule and key.
- AC-3: When the engine starts an agent with the `claude` command, the system shall pass deny rules for `approve`, `answer`, `reject`, `accept` and `gh pr merge` in its `--settings`, beside `claudeMdExcludes`.
- AC-4: While `STIP_AGENT` is set, `approve` and `reject` shall refuse to run, with or without `--said`.
- AC-5: When the human's words are given with `approve <id> --said "<words>"` or `reject <id> "<reason>" --said "<words>"`, the system shall keep them under `said` in that decision's history entry, shown by `status --json`; without `--said`, the entry shall have no `said`.
- AC-6: When the agent reads stip-define and stip-build, the skills shall tell it to run `approve` or `reject` with `--said` only on the user's explicit word naming the spec, and never to run `answer`, `accept` or `gh pr merge`.
- AC-7: When a reader opens `docs/stip3.md`, the system shall explain approving in the chat, recorded with `--said`.

## Builders' latitude
- Decide alone: how the deny rules are built and shared between `init` and the agent settings, the wording of the skills and the docs, the help text of `--said`.
- Park: any change to the cockpit, to `answer` or `accept`, any other change to the human commands, any change to an acceptance test.

## Risks and rollback
- An agent approves without the human's word: the skills forbid it, the words are kept in the history for audit, and builders stay blocked twice (`STIP_AGENT` and their deny rules).
- A user relies on the old project rules to block their own agent: `init` removes only the two exact old rules, and the docs say how to add them back.
- Rollback: revert the merge, then add the two rules back to `.claude/settings.json`.
