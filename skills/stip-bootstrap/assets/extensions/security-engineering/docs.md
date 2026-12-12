# security-engineering — docs

## Readers and their needs

- **Maintainers**: the slice's threat model (sketch, ranked threats, decisions) kept beside the code so future changes update it, plus residual risks with owners and review dates.
- **On-call**: a secret-rotation runbook (secret, store, consumers, who can rotate, steps, confirming old value fails), dependency-advisory response steps, and security event/alert destinations.
- **Security reviewers**: controls relied on and their evidence; cite versioned OWASP ASVS requirement IDs when used (unversioned IDs drift).
- **Outside researchers**: `/.well-known/security.txt` (RFC 9116) with contact and policy link.
- **Users**: plain-language release notes for security-relevant behavior changes (sign-outs, new limits, new 2FA) without attacker-useful detail.
- Keep reproduction details of unfixed weaknesses private until fixed; post-breach duties toward people belong to `privacy-engineering`, incident process to `sre-operations`.
