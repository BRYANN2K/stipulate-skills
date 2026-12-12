# identity-access — apply

## Method

1. **Access matrix first:** Map actors, actions, objects, conditions (ownership, tenant, role, state); confirm with owner; pick RBAC (coarse) or ABAC/ReBAC (ownership/sharing).
2. **Walking skeleton:** Deploy one end-to-end slice with real test-inbox email—sign up, verify, sign in, read own object, get refused another's—proving session, authz point, deny path early.
3. **Slice by slice, denials first:** Before each allow path, write failing tests for another user's object, another tenant, no session, mid-session downgrade; route all paths through one model (`backend-engineering` places checks).
4. **Lifecycle state machine:** Sign-up → verification → active → enrolment/recovery → suspension → closure, specifying session, token, invite, API-key effects per transition (`privacy-engineering` erases copies).
5. **Inventory existing routes first:** Audit handlers, jobs, client DB queries, storage URLs, exports, admin tools; close bypasses first.
6. **Migrate credentials deliberately:** Rehash on next login for provider/hash changes; else reset with notice and tested recovery.
7. **Launch readiness:** Run negative tests against deployed env, walk recovery with real email, verify login/sign-up/reset rate limits, maintain mass-revocation and secret-rotation runbooks.

*Calibration:* Recommend framework/managed auth + default-deny with 1-line reasons and draft matrix for beginners; align directly on model/tokens/sessions with experts, reviewing matrix and recovery.

## Pitfalls

- **Client-side checks:** Enforce server-side or via DB policy; hidden buttons aren't controls.
- **Stale claims:** Keep role/membership tokens short-lived or recheck server-side.
- **Loose invites:** Bind to invited email and workspace, single-use, with expiry.
- **Account enumeration:** Uniform response and timing on login/sign-up/reset; send specifics via email.
- **Weak reset:** Random, single-use, short-lived, account-bound tokens; change nothing pre-token; end other sessions on success.
- **Fixation/zombie sessions:** Regenerate IDs on login/privilege change; invalidate server-side on logout.
- **Folklore passwords:** Allow long passphrases and pasting, check breached blocklists, drop composition/rotation (NIST SP 800-63B-4), offer passkeys for high-value accounts.
- **OAuth interception:** Auth code + PKCE and exact redirect URI matching (RFC 9700).
