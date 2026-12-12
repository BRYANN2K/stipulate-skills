# security-bughunting — sources

Practitioner synthesis from research consulted on 2026-12-06. The method is our adaptation; the cited organizations do not certify it. Check the current version of an evolving standard before deriving a requirement from it.

## Method and testing

- [Access control vulnerabilities](https://portswigger.net/web-security/access-control), PortSwigger; horizontal and vertical escalation, IDOR, multi-step flaws.
- [Business logic vulnerabilities](https://portswigger.net/web-security/logic-flaws), PortSwigger; flawed assumptions, client-side trust, why scanners miss logic flaws.
- [Smashing the state machine](https://portswigger.net/research/smashing-the-state-machine), James Kettle, 2023; race conditions, single-packet attack, atomic fixes.
- [Testing for Insecure Direct Object References](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/05-Authorization_Testing/04-Testing_for_Insecure_Direct_Object_References/), OWASP WSTG; testing with two or more users.
- [Introduction to Business Logic Testing](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/10-Business_Logic_Testing/00-Introduction_to_Business_Logic/), OWASP WSTG; workflow circumvention, function-use limits.
- [OWASP API Security Top 10 2023](https://api-security.owasp.org/editions/2023/en/0x11-t10), OWASP; BOLA, BFLA, BOPLA, unmanaged endpoints.
- [Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html), OWASP; allow-lists and the 2012 GitHub case.
- [Pre-engagement Interactions](https://pentest-standard.readthedocs.io/en/latest/preengagement_interactions.html), PTES, community copy; scope, permission, proofs without personal data.
- [Variant analysis](https://trailofbits.com/skills/variant-analysis/), Trail of Bits; steps and failure modes.
- [Quality reports](https://docs.hackerone.com/en/articles/8475116-quality-reports), HackerOne; report structure.
- [Eliminating SQL Injection Vulnerabilities](https://www.cisa.gov/resources-tools/resources/secure-design-alert-eliminating-sql-injection-vulnerabilities-software), CISA and FBI; safe APIs over sanitization.
- [Row Level Security](https://supabase.com/docs/guides/database/postgres/row-level-security), Supabase; tables without it are open to the public key.
- [Think Like an Attacker?](https://shostack.org/archive/2008/09/think-like-an-attacker), Adam Shostack; the mindset needs a concrete method.

## Variants and incidents

- [0-day In-the-Wild Exploitation in 2022… so far](https://projectzero.google/2022/06/2022-0-day-in-wild-exploitationso-far.html), Maddie Stone, Google Project Zero; zero-days as variants of patched bugs.
- [The Ups and Downs of 0-days](https://security.googleblog.com/2023/07/the-ups-and-downs-of-0-days-year-in.html), Google TAG, 2023; 17 of 41 zero-days in 2022 were variants.
- [First American Financial Corp. Leaked Hundreds of Millions of Title Insurance Records](https://krebsonsecurity.com/2019/05/first-american-financial-corp-leaked-hundreds-of-millions-of-title-insurance-records/), Brian Krebs; sequential-id exposure.
- [Facebook patches beta site bug](https://www.theregister.com/2016/03/08/facebook_patches_beta_site_bug_pays_bounty/), The Register; reset-code brute force on an unthrottled beta host.
- [What We Can Learn from the Capital One Hack](https://krebsonsecurity.com/2019/08/what-we-can-learn-from-the-capital-one-hack/), Brian Krebs; SSRF to cloud credentials.
- [Exposed Moltbook Database](https://www.wiz.io/blog/exposed-moltbook-database-reveals-millions-of-api-keys), Wiz, 2026; key in the production bundle, row-level security off.
- [Statement on CVE-2025-48757](https://mattpalmer.io/posts/statement-on-CVE-2025-48757/), Matt Palmer, 2025; exposed endpoints across generated apps.

## AI-generated code

- [Asleep at the Keyboard?](https://arxiv.org/abs/2108.09293), Pearce et al., IEEE S&P 2022; vulnerable completions in risky scenarios.
- [2025 GenAI Code Security Report](https://www.veracode.com/blog/2025-genai-code-security-report/), Veracode (vendor research); OWASP Top 10 flaws in generated samples.

## Credit

The per-class hunting pass was first inspired by [Claude-BugHunter](https://github.com/elementalsouls/Claude-BugHunter) by Sachin Sharma, code under MIT and documentation under CC BY 4.0. This package is written from the sources above; it does not copy or redistribute that project's skills, and it keeps a strictly defensive, authorized scope.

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
