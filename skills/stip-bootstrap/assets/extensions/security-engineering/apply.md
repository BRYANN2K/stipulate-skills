# security-engineering — apply

## Method

Model little and often: the slice in this change, in a short session, rather than the whole system once.

1. **Sketch the slice.** Actors, processes, stores, external services, trust boundaries and assets. Keep it as text or Mermaid in the change folder, so it can be compared with the code later.
2. **Walk each crossing with STRIDE.** Add abuse cases for the business rules: a coupon redeemed twice, a free tier farmed with throwaway accounts, an invitation sent to thousands. Harms to people, such as linking or re-identification, go to `privacy-engineering`, which uses LINDDUN.
3. **Rank after eliciting.** Use impact, likelihood and exposure. Holding the severity debate until the list is complete keeps ideas coming.
4. **Decide per threat.** Mitigate, eliminate, transfer or accept. An accepted risk carries its reason, its owner and a review date.
5. **Turn each mitigation into a testable requirement**, built through the project's safe default where one exists. Write the denying test first at the boundary seam, such as the HTTP handler or the policy function, so that it fails until the control exists.
6. **Put the controls in the walking skeleton.** The first slice carries the authorization check, the secret injection and the limits for the new boundary, so later slices inherit them instead of each inventing its own.
7. **Hand attack hypotheses to `security-bughunting`.** After implementation, compare the sketch with the code as built, and correct whichever one is wrong.
8. **Prepare the path to production.** Secrets injected from the manager rather than baked into images or bundles; production settings hardened (debug off, allowed hosts, secure cookies, HTTPS); least-privilege service and database roles; row-level security and storage rules on every exposed table and bucket; MFA on developer and registry accounts; artifacts built in CI with signed provenance; billing alerts on paid providers.

## Pitfalls, stated as practice

- When the threat list grows, end each threat in a decision and a testable requirement, because a list of findings changes nothing. The Threat Modeling Manifesto calls stopping there "admiration for the problem".
- When input reaches a query, shell or template, remove the class with a safe API, such as parameterized queries or auto-escaping templates, because sanitizing is bypassable and hard to enforce at scale (CISA).
- When a route is hidden or the client checks the role, enforce access on the server, per object, through the one mechanism, because a modified client skips every client-side check.
- When a secret leaks, revoke and rotate it at the provider first, then clean the history, because deleting a commit leaves the credential valid. GitGuardian finds most leaked secrets still valid long after exposure.
- When a database or storage key ships to the browser by design, as with Supabase or Firebase, turn on row-level security or storage rules for everything that key reaches, because those rules are then the only control. Moltbook's production key reached a database that had none.
- When a dependency is added, confirm it exists, is the package you meant and is pinned in the lockfile, because hallucinated names invite slopsquatting.
- When an LLM feature combines private data, untrusted content and an outbound channel, remove one leg or put a human confirmation on the outbound action, because prompt injection otherwise becomes exfiltration. This domain owns that boundary design; `ai-engineering` owns the injection tests that probe it.
- When logging security events, record who, what and when for authentication failures, denials and privilege changes, and keep tokens, passwords and personal data out, because logs are a widely readable data store.
