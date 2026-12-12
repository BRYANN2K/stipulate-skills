# security-engineering — apply

## Method

Model this slice little and often. Beginners: offer safe defaults with one-line reasons (managed IdP, RLS on, secrets manager, rate limits, debug off); experienced engineers: reuse threat models/libraries and debate trade-offs.

1. **Sketch the slice** (actors, processes, stores, external services, boundaries, assets) in text/Mermaid in the change folder for later code comparison.
2. **Walk crossings with STRIDE** plus business-logic abuse cases (double-redeemed coupons, throwaway farming, mass invite spam); hand personal harms/LINDDUN to `privacy-engineering`.
3. **Rank after eliciting** by impact, likelihood, and exposure—hold severity debates until the list is complete.
4. **Decide per threat**: mitigate, eliminate, transfer, or accept (accepted risks require reason, owner, review date).
5. **Turn mitigations into tests** via safe defaults; write the denying test first at the boundary seam (handler/policy) so it fails before the control exists.
6. **Embed controls in the walking skeleton** (server-side authz, secret injection, layered rate limits: per-target + per-IP + global cap + fail-closed uniform response) so later slices inherit them.
7. **Hand attack hypotheses to `security-bughunting`**; reconcile the sketch with built code and fix drift.
8. **Harden production path**: deploy-time secret injection (never baked in), hardened prod settings (debug off, allowed hosts, secure cookies, HTTPS), least-privilege roles, RLS/storage rules on exposed tables/buckets, dev/registry MFA, CI signed provenance, and paid-provider billing alerts.

## Pitfalls

- **Stopping at a list ("admiration for the problem")**: end every threat in a decision and testable requirement.
- **Sanitizing instead of safe APIs**: eliminate injection classes with parameterized queries or auto-escaping templates (CISA).
- **Client-side or hidden-route checks**: enforce per-object authz server-side through one mechanism.
- **Cleaning git history first**: revoke and rotate leaked secrets at the provider before rewriting history (GitGuardian).
- **Unprotected browser DB/storage keys** (Supabase, Firebase): enable RLS/storage rules on everything reachable (e.g., Moltbook).
- **Unverified dependencies**: confirm existence, intent, and lockfile pin to prevent slopsquatting.
- **LLM lethal trifecta** (private data + untrusted content + outbound channel): remove one leg or require human confirmation (`ai-engineering` owns injection tests).
- **Secrets/PII in logs**: log who, what, when for auth failures, denials, and privilege changes—never tokens, passwords, or personal data.
