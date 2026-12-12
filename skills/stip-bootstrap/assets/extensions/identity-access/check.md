# identity-access — check

## Review lens

Start from the access matrix, not code: verify every denied cell has a real-path refusal test, then walk lifecycle edges (recovery, logout, removal, role change, deletion). Good work enforces one model across all surfaces (API, client data API, storage, jobs, admin) and keeps recovery leak-free.

## Observations that count as evidence

- **Swapped ID:** User B requesting user A's object fails via API and client data API.
- **Anonymous & files:** Unauthenticated/cross-tenant requests for private objects (stored files included) fail.
- **Uniform responses:** Login, sign-up, reset return identical status, body, timing for existing vs. unknown accounts.
- **Reset tokens:** Reuse/expiry fail; pre-reset cookies fail post-reset.
- **Logout & removal:** Prior sessions, tokens, keys fail server-side after logout, removal, downgrade.
- **Invitations:** Reuse, expiry, wrong-email acceptance fail.
- **Identity events:** Logins, failures, recoveries, role changes, impersonations log without secrets, tokens, reset links.
- **Does NOT count:** Unobserved policies, middleware never refusing, hidden buttons, allow-only tests, vendor claims.

## Failure path to exercise

Test BOLA/IDOR with two users in two tenants across every endpoint and data API: swap object/tenant IDs, drop session, downgrade role mid-session. Request a reset for the other user—check disclosures, confirm old sessions die on password change.

## Candidate criteria

- Every denied matrix cell has a real-API refusal test (cross-tenant, anonymous).
- Private objects (stored files included) refuse anonymous access by explicit policy.
- Login, sign-up, reset respond identically for existing vs. unknown accounts.
- Reset tokens: single-use, expire after `[lifetime]`, end other sessions.
- Logout, removal, `[role change]` invalidates sessions/tokens/keys server-side `[immediately / within lifetime]`.
- Invitations: single-use, email-bound, expire after `[lifetime]`.
- Passwords match `[standard]`: min length, breached blocklist, no composition rules, pasting allowed.

## Limits

Email deliverability, phishing resilience, support social engineering, provider security, scaled credential stuffing, and human pentests stay `unverified` alone (state reason and settling observation).
