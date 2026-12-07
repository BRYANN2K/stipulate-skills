# identity-access — check

## Review lens

Start from the access matrix, not from the code. For each denied cell, is there a test that proves the denial through the real path? Then walk the edges of the lifecycle: recovery, logout, member removal, role change and deletion.

Acceptable work makes the allowed paths work. Good work shows more:

- Every denied cell is observed denied, including other-tenant and anonymous requests.
- Every route to data goes through the same model: API, client-side data API, storage, jobs and admin tools.
- The recovery path gives an attacker nothing that the rightful owner does not already control.

## Observations that count as evidence

- **Swapped identifier.** Signed in as user B, a request for user A's object, made by changing its identifier, is refused through the real API and through any client-side data API.
- **Anonymous and stored files.** An unauthenticated request, or one from another tenant, for each private object type in the matrix, stored files included, is refused.
- **Uniform responses.** Login, sign-up and reset requests for an existing and an unknown account give the same status, body and comparable timing.
- **Reset token.** A reset token fails on its second use and after expiry. After a reset, a session cookie captured before it is refused.
- **Logout and removal.** After logout, after member removal and after a role downgrade, replaying the earlier session, token or API key is refused by the server.
- **Invitations.** An invitation link fails on second use, after expiry, and when accepted by a different address.
- **Identity events.** Logins, failed logins, recoveries, role changes and impersonations appear in logs without passwords, tokens or reset links.

Some things do not count as evidence:

- a policy file that exists but whose effect was never observed;
- middleware that is present but never seen refusing a request;
- a hidden button;
- a test suite that only exercises allowed paths;
- a provider's general security claims.

## The failure path to exercise

The typical failure is broken object-level authorization. The happy path works, and the denial was never tried. Exercise it with two users in two tenants. For each endpoint and data API in the change:

- swap object identifiers;
- swap tenant identifiers;
- drop the session;
- downgrade the role while a session is open.

Then attack recovery. Request a reset for the other user, and note what the response reveals and what the requester can do next. Confirm that an old session dies when the password changes.

## Candidate criteria

Shapes the contract can adopt as `AC-n`. Fill in the brackets:

- For every denied cell of the access matrix, an automated test through the real API shows the request refused, including other-tenant and anonymous requests.
- Every object type in the access matrix, stored files included, has an explicit rule. An anonymous request for a private object is refused.
- Login, sign-up and reset respond identically for existing and unknown accounts.
- A reset token works once, expires after [the declared lifetime], and a successful reset ends every other session.
- After logout, member removal or [role change], the earlier session, tokens and API keys are refused by the server [immediately, or within the declared token lifetime].
- An invitation works once, only for the invited address, and expires after [the declared lifetime].
- Password rules match [the declared standard]: minimum length, a breached-password blocklist, no composition rules, and pasting allowed.

## Limits

Several things are beyond an agent working alone:

- real email deliverability across providers;
- how real users handle phishing;
- whether support staff can be talked into a false recovery;
- the internal security of a hosted provider;
- attacks at production scale, such as credential stuffing.

A human penetration test also stays outside an agent's reach. Criteria that depend on these stay `unverified`, with the reason and the observation that would settle them.
