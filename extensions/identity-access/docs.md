# identity-access — docs

## Readers and their needs

Keep end-user help and internal security docs separate:

- **Users:** Guides for sign-in, password/factor recovery, passkey/MFA setup, team management, account closure with next steps and timing (`privacy-engineering` owns erasure); never hint whether an email is registered.
- **Developers:** Access matrix (location, adding rows, mapping to negative tests), central authz point, lifecycle state machine (session/key effects), multi-tenant fixtures, short "adding a protected endpoint" guide.
- **Support:** Manual recovery checks, impersonation rules (scope, duration, logging, user visibility), escalation for unproven claims.
- **Operators:** Runbooks for revoking one/all sessions, rotating signing secrets/provider creds, forcing post-breach resets, triaging denial/failed-login spikes.
- **Future deciders:** ADRs for one-way doors (provider, session/token strategy, tenancy, RBAC/ABAC/ReBAC), alternatives, migration cost.

Verify every flow against the running system with real email; omit secrets, reset links, and real user data.
