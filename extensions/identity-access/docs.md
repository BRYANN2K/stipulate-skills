# identity-access — docs

## Readers and their needs

Identity documentation has two audiences, the people signing in and the people who keep the system safe, and each needs its own version.

- **Users.** They need help pages for signing in, recovering a lost password or factor, setting up a passkey or second factor, managing team members, and closing an account. Each page should say what happens next and how long it takes. What the product erases, and when, comes from `privacy-engineering`. Keep every message about accounts free of hints about whether a given email is registered. The same rule that protects the login form protects the help text.
- **Developers.** They need the access matrix as the reference: where it lives, how to add a row, and how each row maps to a negative test. Document the authorization point every path must consult, the lifecycle state machine with its effects on sessions and keys, and the fixtures that create users in several tenants. A short "adding a protected endpoint" guide prevents the next object-level authorization gap better than a long policy document.
- **Support staff.** They need the identity checks to perform before a manual recovery, the rules for impersonation (scope, duration, what is logged and what the user sees), and the escalation path when someone claims an account they cannot prove is theirs.
- **Operators.** They need runbooks for revoking every session of one user or of everyone, rotating signing secrets and provider credentials, forcing password resets after a suspected breach, and reading the alerts on spikes of denials and failed logins.
- **Future deciders.** They need decision records for the one-way doors of this domain: the identity provider, the session or token strategy, the tenancy model, and the choice of role, attribute or relationship-based access. Record the alternative considered and what a migration away would cost.

Verify every documented flow against the running system, including the real email, before publishing it. Keep secrets, reset links and real user data out of examples.
