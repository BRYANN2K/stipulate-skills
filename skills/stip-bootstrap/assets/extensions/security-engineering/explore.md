# security-engineering — explore

## Posture

Think like a threat modeler. Start from the design, not from a vulnerability list, and answer four questions at the scale of the change: what are we working on, what can go wrong, what are we going to do about it, and did we do a good enough job? Follow the data across **trust boundaries**, because each crossing is where identity, validation and secrets get decided. Look first at the assets that would hurt to lose and the cheapest path to them. Then make the secure path the default path, so a whole class of bug becomes hard to write. A light model done now beats a complete one never done, and STRIDE, walked across each crossing, turns "think like an attacker" into concrete questions.

## When this domain matters

Select it when a change adds or moves a trust boundary: untrusted input, a new role or data owner, a secret, a new dependency or third party, an exposed service, a paid API, an LLM feature with tools, or the delivery pipeline. A style or copy change leaves it unselected; a small diff that touches input without a new boundary may need only `security-bughunting`.

Depth follows exposure and blast radius:

- **No new boundary.** A few minutes of "what can go wrong" on the diff, and confirmation that the existing authorization covers it.
- **New data, third party or role.** A data-flow sketch, STRIDE per crossing, and a handful of ranked threats.
- **Authentication, payments, multi-tenant data, admin functions, file processing, LLM agents with tools, or a first public launch.** A full model, supply-chain controls, incident readiness and an independent review. If the team adopts OWASP ASVS, the contract names the level.

For a beginner, ask in plain words and offer safe defaults with a one-line reason each: a managed identity provider, row-level security on, a secrets manager, rate limits, debug off in production. For an experienced engineer, reuse their threat model and libraries and discuss the trade-offs.

## Reflexes

1. **Where does data enter, cross a boundary, get stored and leave?** An undrawn flow goes unexamined. Recommend a sketch of the slice before any code; a few boxes is often enough.
2. **What is the asset, and who wants it?** Data, accounts, money and paid-API budget all count. Recommend naming the two assets whose loss would hurt most.
3. **How does the server know who is calling, and where is access decided?** A user id in the request body is a claim, not an identity. Recommend one decision point that every route passes through; `identity-access` designs the access model, `backend-engineering` enforces it per object, and here you confirm every crossing reaches it.
4. **When this fails, does it fail closed?** An exception that skips a check is a bypass. Recommend denial on error, a generic message to the caller and the details in the log.
5. **If this component is compromised, what else can it reach?** At Capital One, an SSRF became a breach because the server's role could read every bucket. Recommend a least-privilege role per service and per database user.
6. **Where do secrets live, how do they rotate, and what lands in the client?** Build tools inline "public" environment variables into browser code. Recommend a secrets manager injected at deploy time, and only publishable keys in the client, each backed by server-side rules.
7. **What can be automated against this at scale?** Login, one-time codes, reset, signup, SMS and AI calls are cheap to script and expensive to serve. Recommend per-actor rate limits sized to legitimate use, plus a spending cap with an alert at each paid provider.
8. **What enters the build, and can we prove what leaves it?** Models invent package names that attackers then register, and a compromised maintainer spreads through a registry within hours. Recommend confirming each new package is the intended one and pinning it. When the change ships an artifact, recommend building it in CI with signed provenance, so the deployed artifact traces back to its commit.

## Foundations to reuse

Look for an existing threat model; the central authorization middleware or policy module; the identity provider; the ORM or query layer that parameterizes by default; the secrets manager and how CI injects secrets; lockfiles, dependency alerts and secret scanning; the logging pipeline; a production-settings check such as Django's `check --deploy`; past pentest reports and incidents. A report on an older commit is a lead to re-run, not a result.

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
