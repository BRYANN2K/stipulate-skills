# Security

## What Stip does on your machine

Stip has no server, no account and no telemetry. It is a local program that starts coding agents, runs your tests, and calls `git` and `gh` with your own credentials: it pushes `bot/<id>` branches, opens draft pull requests and reruns their failed checks. It never merges a pull request by itself. The agents it starts send your code and your contracts to the provider of their model.

**A builder runs code it has just written, as you.** By default the agents run on your machine with `--permission-mode auto`. The deny rules stop them from deciding for you. They are not an operating-system sandbox, and they do not stop a bad install script. For a project you do not fully trust, or for unattended nights, set `builder_sandbox`: the builders and their tests then run in a disposable VM, through [sbx-burner](https://github.com/BRYANN2K/sbx-burner). [Builders in a sandbox](docs/stip3.md#builders-in-a-sandbox) says what stays on the host, such as your own git hooks.

## What the engine protects

- **Your decisions.** The agents it starts are refused the commands that approve, answer, reject and merge.
- **The contract.** A change an agent makes to the contract, its tests or your reference files is undone.
- **The evidence.** The engine runs the tests itself, and ties the result to one commit.

It does not protect you from yourself: whoever has your terminal can approve, and can edit any file. A hash shows that a text did not change. It says nothing about whether a test is a good one.

## What not to write down

Do not put credentials, customer data or private logs in contracts, comments, tests or reference files. They are sent to the agents, and contracts and tests are committed. The text of a pull request is as public as its repository. Prompts and agent outputs stay in `.stip/state/`, which Git ignores.

## Report a vulnerability

Open an issue that says only that you found a security problem, without the details, and ask for a private way to send them.
