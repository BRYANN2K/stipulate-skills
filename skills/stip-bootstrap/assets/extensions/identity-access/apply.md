# identity-access — apply

## Method

1. **Write the access matrix first.** List the actors, the actions, the objects and the conditions: ownership, tenant, role, object state. Draft it for the user to confirm, and keep it with the change. Choose the model from the matrix. Roles suit coarse duties. Attributes or relationships suit ownership and sharing.
2. **Build the walking skeleton.** One actor signs up, verifies, signs in and reads their own object. The same actor is then refused another user's object, end to end, in a deployed environment with real email delivery to a test inbox. This slice proves the session, the authorization point and the deny path before features pile on.
3. **Grow in slices, one matrix row or one lifecycle step at a time, denials first.** For each slice, write the denied cells as failing tests before the allowed path:
   - another user's object;
   - another tenant;
   - no session;
   - a role downgraded mid-session.

   `backend-engineering` decides where each check sits in the code. Here, the aim is that every path consults the same model.
4. **Design the lifecycle as one state machine.** The states run from sign-up through verification, active use, factor enrolment and recovery, to suspension and account closure. For each transition, state what happens to sessions, tokens, invitations and API keys. Erasing the account's data from backups, analytics and providers follows `privacy-engineering`.
5. **In an existing project, inventory every route to data before adding one.** That means handlers, background jobs, client-side database queries, storage URLs, exports and admin tools. Close the routes that bypass the model first. They are where leaks already happen.
6. **Migrate credentials deliberately.** For a provider change or a new hashing scheme, rehash on the next login so passwords keep working. Otherwise, reset with notice and a recovery path ready.
7. **Prepare the launch.** Run the matrix's negative tests against the deployed environment. Walk recovery end to end with real email. Confirm that login, sign-up and reset are rate-limited. Keep a runbook for revoking every session and for rotating signing secrets.

For a beginner, recommend the framework's authentication or a managed provider and default-deny policies, explain each choice in a sentence, and draft the matrix for them. For an experienced engineer, discuss the model, token format and session strategy directly. Then focus review on the matrix and the recovery path.

## Pitfalls, stated as practice

- **When a check could live in the client,** place it on the server or in a database policy, because a modified client skips anything the client enforces. Hiding a button is a courtesy, not a control.
- **When roles or memberships travel inside a token,** keep the token short-lived or check membership on the server for each request, because a removed member otherwise keeps a stale claim until the token expires.
- **When sending an invitation,** bind it to the invited address and one workspace, make it single-use and give it an expiry, because a forwarded or leaked invite link is a way into someone else's tenant.
- **When login, sign-up or reset receives a request,** answer the same way and at a similar speed whether or not the account exists. Send the specifics through the email channel, because any difference in response lets an attacker enumerate accounts.
- **When building password reset,** issue random tokens that are single-use, short-lived and bound to one account. Change nothing until a token is presented, and end other sessions once the reset succeeds, because the reset path is an alternative login.
- **When a session starts or gains privilege,** regenerate its identifier. On logout, invalidate it on the server, because a fixed or stolen identifier outlives a deleted cookie.
- **When setting password rules,** accept long passphrases and pasting from password managers, and check new passwords against a blocklist of known-breached ones. Drop composition rules and scheduled rotation, because NIST found they push people toward weaker secrets. Offer passkeys for valuable accounts, since passwords and typed one-time codes are not phishing-resistant.
- **When users sign in through OAuth or OpenID Connect,** use the authorization code flow with PKCE and exact matching of the redirect URI, because loose matching lets an attacker intercept codes (RFC 9700).
