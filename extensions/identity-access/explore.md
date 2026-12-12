# identity-access — explore

## Posture

Every request answers who, how sure, and may they act on this specific object; every account answers how owners recover without opening an attacker's door. Write the access matrix before code, treat recovery as a second login, prefer a mature provider or framework sessions, and follow NIST SP 800-63B-4 over folklore like forced rotation (Broken Access Control is OWASP Top 10:2025 #1; CVE-2025-48757 exposed 170/1,645 apps via missing/wrong rules). Scale depth: UI-only restyles need nothing; multi-tenant access, recovery, SSO, or impersonation demand a full matrix, negative tests, and lifecycle revocation (`backend-engineering` enforces checks; `security-engineering` owns cross-cutting controls; `api-integrations` owns outbound OAuth; `privacy-engineering` owns full erasure).

## Reflexes

- **Actors & tenant boundary?** Name all actors (visitor, member, admin, support) and tenant boundary; no cross-tenant query outside an explicit, logged admin path.
- **Access matrix?** Draft actors × actions × objects × conditions once; empty cells mean denied, driving enforcement and negative tests.
- **Deny-by-default off-client?** Enforce server-side—or DB row-level policies for direct client queries—so omitted rules fail closed.
- **Build or buy auth?** Prefer framework auth or managed provider while owning the matrix; experts weigh SSO, data residency, migration cost, price.
- **Recovery attack path?** Single-use, short-lived, account-bound reset tokens; uniform responses regardless of account existence; terminate all other sessions on reset.
- **Session proof, lifetime, end?** Server-side sessions, ID regeneration on login/privilege change, absolute lifetime, server-side revocation on logout, password change, or compromise.
- **Lifecycle end?** Account closure or member removal atomically revokes sessions, tokens, invites, and API keys (`privacy-engineering` erases copies).
- **Impersonation?** Time-boxed, read-only by default, logged with both identities.

## Foundations to reuse

Auth library/provider and session model, authorization point (middleware, policy module/library, DB policies), user/membership/role/tenant tables, verification/reset email path, audit logs, multi-tenant fixtures, provider/session/tenancy ADRs.
