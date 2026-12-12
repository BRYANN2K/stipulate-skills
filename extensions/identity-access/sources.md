# identity-access — sources

Editorial synthesis written on 2026-12-07 from research gathered on 2026-12-06. The phase references adapt these sources to Stip; they are not endorsed by their authors. Verify the current version of evolving standards before deriving a requirement from them.

## Standards and guidance

- [A01:2025 Broken Access Control](https://top10.owasp.org/2025/A01_2025-Broken_Access_Control) — OWASP Top 10:2025. Incidence, deny by default, server-side enforcement.
- [OWASP Top 10:2025 introduction](https://top10.owasp.org/2025/0x00_2025-Introduction) — OWASP. The 2025 list, including A07 Authentication Failures.
- [API1:2023 Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization) — OWASP API Security Top 10. Object-level checks on every data access.
- [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — OWASP. Deny by default, RBAC, ABAC and ReBAC, static resources inside policy, testing authorization.
- [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — OWASP. Generic error responses, account enumeration, login protection.
- [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — OWASP. Identifier regeneration, timeouts, server-side invalidation.
- [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — OWASP. Reset tokens, uniform responses, session handling after reset.
- [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html) — NIST. Password length and blocklists, no composition rules or forced rotation, password managers, phishing resistance.
- [NIST SP 800-63B-4, final publication](https://csrc.nist.gov/pubs/sp/800/63/b/4/final) — NIST CSRC. Published 31 July 2025.
- [RFC 9700: OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html) — IETF (January 2025). PKCE and exact redirect URI matching.
- [Passkeys](https://fidoalliance.org/passkeys/) — FIDO Alliance. Definition of passkeys as phishing-resistant credentials.

## Incident evidence

- [CVE-2025-48757](https://cveawg.mitre.org/api/cve/CVE-2025-48757) — MITRE CVE record. Incorrect authorization (CWE-863), CVSS 9.3, disputed by the vendor.
- [Statement on CVE-2025-48757](https://mattpalmer.io/posts/statement-on-CVE-2025-48757/) — Matt Palmer, researcher. Scan scope (170 of 1,645 projects), exposed data, an unauthenticated payment-status write.

The vendor disputes the CVE and states that customers are responsible for their own data protection. The extension uses it as an example of missing access rules, not as a judgement on the vendor.

Boundaries agreed during the rewrite: `security-engineering` owns database policies behind public keys as a cross-cutting control, and `privacy-engineering` owns erasing every copy of deleted data. This package keeps the access model, the identity lifecycle up to account closure, and recovery.

Some pages (FIDO Alliance, NIST CSRC) refuse or time out automated fetches. Their references come from the 2026-12-06 research notes and were not re-read on 2026-12-07.

## The trade's words

- **Authentication and authorization**: proving who someone is, and deciding what they may do.
- **Access matrix**: actors, actions, objects and conditions in one table, where every empty cell means denied.
- **Deny by default**: no access without an explicit allow rule.
- **Tenant isolation**: one customer's data is unreachable from another customer's identities.
- **Broken object-level authorization (BOLA, IDOR)**: reaching someone else's object by changing its identifier.
- **RBAC, ABAC, ReBAC**: access decided by role, by attributes, or by relationships such as ownership and sharing.
- **Stale claim**: a role or membership copied into a token that stays valid after the real one changed.
- **Session fixation**: an identifier chosen by an attacker that survives login.
- **Account enumeration**: responses that reveal which accounts exist.
- **Recovery path**: the way back in after losing a factor, which is in effect an alternative login.
- **Phishing-resistant authenticator**: a cryptographic login bound to the real site, such as a passkey.
- **PKCE**: a proof key that keeps an intercepted OAuth authorization code useless.
