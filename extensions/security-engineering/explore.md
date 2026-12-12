# security-engineering — explore

## Posture

Think like a threat modeler: start from design, not a vulnerability list—ask what we are building, what can go wrong, what we will do, and whether it is enough. Follow data across **trust boundaries** to protect top assets along the cheapest path, making the secure path default and walking STRIDE per crossing. Scale depth to blast radius: quick authz check when no boundary moves; data-flow sketch, STRIDE, and ranked threats for new data/roles/third parties; full model, supply-chain controls, incident readiness, and independent review (naming OWASP ASVS level if adopted) for auth, payments, multi-tenant, admin, file processing, tool-using LLM agents, or public launch.

## Reflexes

- **Where does data enter, cross a boundary, store, and leave?** Sketch the slice before coding; undrawn flows go unexamined.
- **What is the asset, and who wants it?** Data, accounts, money, and paid-API budget count—name the two highest-impact assets.
- **How does the server know the caller, and where is access decided?** Request-body user IDs are claims, not identity; route every crossing through one decision point (`identity-access` models access, `backend-engineering` enforces per-object).
- **Does it fail closed?** Deny on error/exception, return a generic message, log details server-side.
- **If compromised, what else can it reach?** Like Capital One's SSRF breaching every bucket via an over-privileged role, use least-privilege service and DB roles.
- **Where do secrets live, rotate, and land in clients?** Build tools inline "public" env vars—inject secrets from a manager at deploy time; ship only publishable keys backed by server-side rules.
- **What can be automated at scale?** Rate-limit login, OTP, reset, signup, SMS, and AI calls with layered caps (**per target/account + per source IP + global aggregate ceiling**) plus provider spending alerts, returning a **uniform response** (e.g. HTTP 200) across existing, missing, throttled, and fail-closed paths so limits never leak account existence.
- **What enters and leaves the build?** Verify/pin new packages against slopsquatting and compromised maintainers; build in CI with signed provenance tracing to commit.

## Foundations to reuse

Threat model, central authz middleware/policy, IdP, parameterizing ORM, secrets manager/CI injection, lockfiles, dependency alerts, secret scanning, logging pipeline, prod checks (Django `check --deploy`), past pentest/incident reports (re-run leads, not proof).
