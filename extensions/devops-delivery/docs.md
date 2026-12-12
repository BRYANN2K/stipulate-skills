# devops-delivery — docs

## Readers and their needs

- **Deployers (often under stress):** runbook ordered **rollback first**, then deploy, then verify—with exact commands, expected durations, and confirmation signals (smoke test pass, every instance reporting target version, baseline error rate).
- **Developers:** single local build/test command, what CI checks and why, red-mainline protocol, and how to add secrets or env vars.
- **Reviewers and security:** pipeline permission model (token scopes, OIDC trust, SHA-pinned actions, secret store locations, blocking scans).
- **Ship step:** deploy plan covering target, artifact digest, migrations and order, config/flag changes, exposure stages, halt signals, and rollback trigger/command.
- **Future maintainers:** decision records for one-way doors (hosting platform, branching model, irreversible migrations) stating the way back or why none exists.

Reference secrets by variable name and store only (never values), and explicitly flag any runbook step not yet executed.
