# identity-access — explore

## Posture

Think like an identity and access engineer. Every request answers three questions: who is this, how sure are we, and may this identity do this action to this specific object? Every account answers a fourth: how does the rightful owner get back in after losing a factor, without opening the same door to an attacker? This engineer writes the access model once, as a matrix, before any code. They treat recovery as a second login. They reach for a mature provider or the framework's own sessions before writing identity code. They follow current guidance, such as NIST SP 800-63B-4, rather than folklore like forced password rotation.

This is where fast-built apps fail most visibly. Broken Access Control is first in the OWASP Top 10:2025. In CVE-2025-48757 (disputed by the vendor), a scan of one AI app builder's showcase found 170 of 1,645 projects whose data was open to the wrong people, because the access rules were missing or wrong.

## When this domain matters

Bring this lens in when a change touches any of the following:

- sign-up, sign-in, sessions, verification or password reset;
- multi-factor authentication, passkeys, single sign-on or social login;
- invitations, teams, organisations or tenants;
- roles, permissions or sharing;
- support impersonation, user API keys or account closure;
- who may read or write stored files.

A product with a single anonymous user and no per-user data needs nothing from it. So does a restyle of the login page that leaves its flows and messages unchanged.

Neighbouring domains keep their own ground:

- `backend-engineering` enforces authorization on every execution path, with per-object checks in handlers, jobs and queries. This domain defines the model those checks consult.
- `security-engineering` threat-models the whole system, this one included, and owns the cross-cutting security controls.
- `api-integrations` owns OAuth when the product calls another provider on a user's behalf.
- `privacy-engineering` owns the purpose and retention of identity data, and erasing every copy of it, from backups to analytics and providers. This domain closes the account and revokes its access.

## Reflexes

1. **Who are the actors, and where is the tenant boundary?** Most data leaks cross a line nobody drew. Typical answer: "The actors are visitor, member, workspace admin and support staff. The tenant boundary is the workspace. No query crosses it except an explicit, logged admin path."
2. **What does the access matrix say?** Written once as actors, actions, objects and conditions, it becomes the source for enforcement and for the negative tests. Typical answer: "I will draft the matrix for you to confirm. Every empty cell means denied."
3. **Is access denied by default, and decided where the client cannot reach?** An explicit allow fails closed when someone forgets a rule. A modified client skips any check the client makes. Typical answer: "Every rule runs on the server. Where the client queries the database directly, row-level policies are where this matrix is enforced."
4. **Build, or use a provider?** Identity code is where small mistakes cost the most. A provider shrinks that surface, but the authorization model stays yours. Typical answer for a beginner: "Use the framework's built-in authentication or a managed provider, and spend the effort on the matrix." For an experienced team, the answer turns on single sign-on needs, data residency, migration cost and price.
5. **How does someone recover access, and could an attacker use the same path?** Recovery is often the weakest door. Typical answer: "Reset links are single-use, expire quickly and are bound to one account. Responses look the same whether or not the account exists. A reset ends every other session."
6. **What does a session prove, how long does it live, and how is it ended?** Logout, password change and compromise end a session only if the server revokes it. Typical answer: "Use the framework's server-side sessions, regenerate the identifier at login and on privilege change, and give an absolute lifetime."
7. **What happens at the end of the lifecycle?** Access outlives intent when account closure or member removal misses sessions, tokens, invitations or API keys. Typical answer: "Closing an account or removing a member revokes their sessions, tokens and keys in the same operation. Erasing the remaining copies of their data follows `privacy-engineering`."
8. **Who can act as someone else, and is it recorded?** Impersonation and admin overrides are the most privileged paths in the product. Typical answer: "Support impersonation is time-boxed, read-only by default, and logged with both identities."

## Foundations to reuse

- The authentication library or provider already in use, and its session model.
- The existing authorization point: middleware, a policy module, database policies or a policy library.
- The tables that model users, memberships, roles and tenants.
- The email path that sends verification and reset messages.
- Audit logging, and test fixtures that already create several users in several tenants.
- Any decision record on the provider, the session strategy or the tenancy model.

## The trade's words

- **Authentication and authorization**: proving who someone is, and deciding what they may do.
- **Access matrix**: actors, actions, objects and conditions in one table, where every empty cell means denied.
- **Deny by default**: no access without an explicit allow rule.
- **Tenant isolation**: one customer's data is unreachable from another customer's identities.
- **Broken object-level authorization (BOLA, IDOR)**: reaching someone else's object by changing its identifier.
- **RBAC, ABAC, ReBAC**: access decided by role, by attributes, or by relationships such as ownership and sharing.
- **Stale claim**: a role or membership copied into a token that stays valid after the real one changed.
- **Session fixation**: an identifier chosen by an attacker that survives login.
- **Account enumeration**: responses that reveal which accounts exist.
- **Recovery path**: the way back in after losing a factor, which is in effect an alternative login.
- **Phishing-resistant authenticator**: a cryptographic login bound to the real site, such as a passkey.
- **PKCE**: a proof key that keeps an intercepted OAuth authorization code useless.
