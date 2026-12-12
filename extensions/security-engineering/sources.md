# security-engineering — sources

Practitioner synthesis from research consulted on 2026-12-06. The method is our adaptation; the cited organizations do not certify it. Check the current version of an evolving standard before deriving a requirement from it.

## Threat modeling

- [Threat Modeling Manifesto](https://www.threatmodelingmanifesto.org/), Braiterman, Shostack, Wuyts et al.; the four questions, values and anti-patterns.
- [The Four Question Framework](https://github.com/adamshostack/4QuestionFrame), Adam Shostack; intent of the four questions.
- [Fast, Cheap and Good](https://arxiv.org/abs/2301.03593), Adam Shostack; lightweight threat modeling methods.
- [Think Like an Attacker?](https://shostack.org/archive/2008/09/think-like-an-attacker), Adam Shostack; why the slogan needs structured prompts.
- [Agile threat modelling](https://martinfowler.com/articles/agile-threat-modelling.html), Mohan and Gumbley on martinfowler.com; short sessions, data flow first, threats as acceptance criteria.
- [Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html), OWASP; data-flow diagrams, STRIDE, response options.
- [The Protection of Information in Computer Systems](https://web.mit.edu/Saltzer/www/publications/protection/Basic.html), Saltzer and Schroeder, 1975; least privilege, fail-safe defaults, complete mediation.

## Requirements and controls

- [OWASP Top 10:2025](https://top10.owasp.org/2025), OWASP; broken access control and mishandled exceptional conditions.
- [OWASP ASVS](https://github.com/OWASP/ASVS), OWASP; version 5.0 requirement catalog with versioned identifiers.
- [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), OWASP; deny by default, per-object checks.
- [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html), OWASP; rotation first, deploy-time injection.
- [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), OWASP; events to record and data to exclude.
- [Unrestricted Resource Consumption](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/), OWASP API Security 2023; rate and spending limits.
- [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/), NIST, 2025; rate limiting of authentication attempts.
- [Secure by Design at Google](https://blog.google/technology/safety-security/tackling-cybersecurity-vulnerabilities-through-secure-by-design/), Google, 2024; safe coding removes vulnerability classes.
- [Eliminating SQL Injection Vulnerabilities](https://www.cisa.gov/resources-tools/resources/secure-design-alert-eliminating-sql-injection-vulnerabilities-software), CISA and FBI, 2024; parameterized queries over sanitization.
- [NIST SP 800-218 SSDF](https://csrc.nist.gov/pubs/sp/800/218/final) and [NIST CSF 2.0](https://www.nist.gov/publications/nist-cybersecurity-framework-csf-20), NIST; development practices and outcome taxonomy for teams that adopt them.

## Supply chain, deployment and disclosure

- [Widespread Supply Chain Compromise Impacting npm](https://www.cisa.gov/news-events/alerts/2025/09/23/widespread-supply-chain-compromise-impacting-npm-ecosystem), CISA, 2025; pinning, rotation, MFA.
- [We Have a Package for You!](https://arxiv.org/abs/2406.10279), Spracklen et al., USENIX Security 2025; package hallucination rates.
- [Do Users Write More Insecure Code with AI Assistants?](https://arxiv.org/abs/2211.03622), Perry et al., CCS 2023; less secure code, more confidence.
- [OpenSSF Scorecard](https://github.com/ossf/scorecard), OpenSSF; repository health signals to investigate.
- [The State of Secrets Sprawl 2025](https://blog.gitguardian.com/the-state-of-secrets-sprawl-2025/), GitGuardian (vendor research); leaked secrets that stay valid.
- [Environment Variables](https://nextjs.org/docs/app/guides/environment-variables), Vercel; public variables inlined into browser code.
- [Deployment Checklist](https://docs.djangoproject.com/en/stable/howto/deployment/checklist/), Django; production hardening as an automated gate.
- [RFC 9116: security.txt](https://www.rfc-editor.org/rfc/rfc9116.html), IETF, 2022; disclosure contact.
- [SLSA specification](https://slsa.dev/spec/), OpenSSF; build provenance levels.
- [Sigstore](https://www.sigstore.dev/), OpenSSF; signing artifacts and verifying their provenance.
- [The Lethal Trifecta](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/), Simon Willison, 2025; prompt injection as exfiltration.

## Incidents

- [What We Can Learn from the Capital One Hack](https://krebsonsecurity.com/2019/08/what-we-can-learn-from-the-capital-one-hack/), Brian Krebs; SSRF plus an over-privileged role.
- [Exposed Moltbook Database](https://www.wiz.io/blog/exposed-moltbook-database-reveals-millions-of-api-keys), Wiz, 2026; public key without row-level security.
- [CVE-2025-48757](https://nvd.nist.gov/vuln/detail/CVE-2025-48757), NIST NVD; missing row-level security in generated apps, disputed by the vendor.

## The trade's words

- **Trust boundary**: where data or control passes between parties with different privileges.
- **Data-flow diagram**: actors, processes, stores and flows, drawn to find threats.
- **STRIDE**: spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege; prompts for each crossing.
- **Attack surface**: every entry point an untrusted party can reach.
- **Abuse case**: an unintended use of a feature, written so it becomes a requirement and a test.
- **Least privilege**: each component holds only the permissions its job needs.
- **Fail-safe default**: access is denied unless explicitly granted, including on error.
- **Complete mediation**: every access to every object is checked.
- **Safe coding**: APIs that make the vulnerable form hard to express, such as parameterized queries.
- **Residual risk**: what remains after a decision, owned by a named person.
- **Provenance**: a signed record of the source, commit and build that produced an artifact; SLSA grades how trustworthy it is.
- **Lethal trifecta**: private data, untrusted content and an outbound channel in one LLM agent; together they turn prompt injection into exfiltration.
