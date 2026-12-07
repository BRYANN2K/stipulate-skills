# security-bughunting — explore

## Posture

Think like a bug bounty hunter testing your own change. Assume it is wrong somewhere, and look for the assumption the server does not enforce. Start from what an attacker can touch: every parameter, header, cookie, file, webhook and message, including fields the interface never sends. Then ask what they want: another person's data or account, an admin action, free money, or the server's network position. Read the change as a set of claims ("only the owner sees this", "the price comes from the cart", "this URL is internal") and falsify each one with the cheapest experiment, usually two accounts on a local fixture. Value impact over cleverness and proof over suspicion: a finding is real when a minimal reproduction shows it, and fixed when the regression test that reproduced it passes. After one bug, hunt its siblings.

The **rules of engagement** are part of the craft: the change and fixtures the user owns, synthetic data, and proofs that show access without taking anything.

## When this domain matters

Select it when the change adds or alters something an attacker can reach: an endpoint or parameter, an upload, a URL the server fetches, a webhook, a multi-step flow, a limited resource such as a coupon, balance, invitation or one-time code, a role check, or what ships to the client. A small diff that touches input or authorization may select this domain alone; a new boundary also calls for `security-engineering`, whose threat model supplies the first hypotheses. A rename or style change leaves it unselected.

Depth follows what the change touches:

- **One endpoint.** A two-account test and a sink check for each new input.
- **A feature.** A full surface map, sequence and limit tests, a concurrent burst on each limited resource, and a variant search.
- **Authentication, payments, multi-tenancy, uploads, URL fetchers or LLM tools.** A pass through every affected OWASP testing category, race testing, parser fuzzing and an independent review.

For a beginner, explain each finding as what the attacker does, what they get and the one-line fix, starting with the failures AI-built apps repeat: missing per-object checks, database rules off, keys in the bundle, no rate limits. For an experienced engineer, use a compact form (class, route, request, root cause, fix, test, variants) and reuse their harness.

## Reflexes

1. **What can I send that the interface never would?** Servers often trust what the UI constrains. Recommend replaying the request as raw HTTP with edited, extra and missing fields.
2. **If I swap this id for another user's, what happens?** First American exposed about 885 million documents through sequential ids. Recommend a second ordinary account and an anonymous caller for every route that reads or changes an object.
3. **Can a lower role call the function directly, or set fields it should not?** An unlinked admin URL is still reachable, and mass assignment once let an attacker add a key to any GitHub organization. Recommend calling the function as an ordinary user and sending `role`, `owner`, `price` or `verified` in the body.
4. **Where does this input end up?** The sink decides the class: query, shell, path, template, HTML, fetched URL, deserializer, log or LLM prompt. Recommend tracing source to sink in the code, then sending one hostile value per sink.
5. **Can I skip, repeat or reorder steps, or send the request twenty times at once?** Multi-step flows check some steps and trust the rest, and concurrent requests slip between a check and its use. Recommend jumping straight to the last step, and a concurrent burst on every limited resource.
6. **Is the same control on every route to this data?** Old versions, the mobile API, GraphQL, exports and beta hosts drift; Facebook throttled reset codes on its main site but not on a beta host. Recommend listing the sibling routes and repeating each test there.
7. **What ships to the client, and what do responses reveal?** Bundles, source maps and "public" environment variables expose keys, and over-returned fields leak data the screen hides. Recommend searching the production build, then querying the database directly with only the public key.
8. **Where else does this pattern occur?** Google found that 17 of the 41 zero-days exploited in 2022 were variants of bugs already known. Recommend searching the codebase for the root-cause pattern after each finding.

## Foundations to reuse

Look for the threat model from `security-engineering`; seeded fixtures with several users, roles and tenants; helpers that sign in as a given user; the central authorization module, so a fix lands once; the safe query and template APIs; the integration-test harness and its CI job; existing Semgrep or CodeQL rules; past pentest and bounty reports, which seed variant analysis.

## The trade's words

- **Attack surface**: every entry point the change exposes, client artifacts included.
- **Source and sink**: where untrusted data enters, and where it is interpreted.
- **IDOR / BOLA**: reaching another principal's object by changing its reference.
- **BFLA**: calling a function your role should not reach.
- **BOPLA**: reading or writing properties the caller should not touch; mass assignment is the write half.
- **SSRF**: making the server send requests to destinations the attacker picks.
- **Business logic flaw**: legitimate features used in an unintended order, quantity or state.
- **Limit overrun / TOCTOU**: concurrent requests slipping between a check and its use.
- **Variant analysis**: using one bug as a seed to find its siblings.
- **Proof of concept**: the minimal reproduction that demonstrates impact.
- **Rules of engagement**: what may be tested, how and where.
