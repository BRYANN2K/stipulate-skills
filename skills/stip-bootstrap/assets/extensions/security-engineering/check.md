# security-engineering — check

## Review lens

Confirm the sketch matches built code (every route, store, outbound call), then trace ranked threats to decisions and mitigations to tests. Good work routes controls through the default path so later features inherit them, naming an owner and review date per accepted risk.

## Observations that count as evidence

- Test failing when mitigation is removed, passing when restored.
- Anonymous and second-user requests refused on the exposed interface with expected status.
- Burst test tripping limits on login, OTP, signup, SMS, or AI endpoints, plus provider spending cap.
- Bundles, source maps, image layers, and logs secret-free, with source and rotation named.
- Lockfile resolving pinned versions/digests plus current-commit audit.
- Verified provenance/signature linking artifact to commit and checks.
- Forced IdP/policy failure denying access without leaking stack traces, queries, or secrets.
- **Not proof alone**: older-commit scans/pentests, Scorecard/vendor scores, policy docs, untested mitigations, tests never seen failing.

## Failure path to exercise

Controls break on sibling paths—exports, old APIs, admin tools, background jobs, direct DB clients with public keys. Call every sketched asset path unauthorized, then fault IdP/policy lookup to confirm fail-closed denial.

## Candidate criteria

- Anonymous/second-user requests to `<resource>` are refused (automated test on exposed interface).
- On `<dependency>` failure, `<operation>` denies access without internal detail.
- `<secret>` absent from repo, bundle, artifacts, logs; source/rotation documented.
- Leaked `<secret>` revoked/replaced at provider; old value refused.
- Dependencies match lockfile pins; blocking advisories fixed or accepted (owner/review date).
- `<costly endpoint>` enforces burst-tested per-actor limit plus provider spending cap/alert.
- Released artifact traces to commit and security checks.
- Auth failures, denials, privilege changes logged (who/what/when) without credentials.

## Limits

Without access/credentials, agents cannot verify prod configs, provider consoles (IAM, spending caps), live traffic, pre-rotation abuse, or independent reviews—leave `unverified` with reason. Authorized non-destructive prod checks narrow the gap.
