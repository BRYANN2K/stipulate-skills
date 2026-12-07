# security-bughunting — apply

## Method

Hunt each slice as it lands rather than the finished feature at the end, because the first slice sets the pattern the next ones copy.

1. **Confirm the rules of engagement.** The change, its local or test fixtures, synthetic data, no third-party systems, nothing destructive on shared environments. A check against production happens only on the user's own system, with their authorization, and stays non-destructive.
2. **Map the attack surface of the diff.** Entry points, roles, objects and their owners, outbound calls, sinks, and the built client artifacts.
3. **Turn each claim into a hypothesis** for every class the change can reach: authorization by object, function and property; injection by sink; SSRF; business logic by sequence, limit and race; exposure in responses and artifacts.
4. **Test cheaply.** Act as the owner, a second user, an anonymous caller and a lower role. Tamper with ids, fields, methods, order and concurrency. Trace source to sink in the code.
5. **Prove minimally, as a failing test.** Write the shortest request sequence that shows impact, with expected versus actual, directly as an automated test at the HTTP or handler seam. It is the proof now and the regression guard later.
6. **Fix at the class level.** Use the central authorization check, the sink's safe API or an allow-list, so the fix covers instances not yet found. The test turns green.
7. **Run variant analysis.** Model the root cause, match the known bug exactly, generalize one element at a time, and stop when noise dominates. Where a pattern recurs, propose a CI rule.
8. **Report each finding**: title, steps, expected versus actual, impact, fix, regression test, variants searched, and the limits of the evidence.

Before deploy, keep the negative tests in CI so fixed classes stay fixed. Scan the production build output, source maps included, for secrets. With only the public key, confirm that row-level security and bucket policies refuse access. Confirm that debug endpoints and admin panels are unreachable, and inventory the legacy routes that still answer.

## Pitfalls, stated as practice

- When testing authorization, use a second real account and a second tenant, because bugs stay invisible while you only touch your own objects (OWASP WSTG).
- When you suspect a bug, prove it with a minimal reproduction before reporting it, and try it before dismissing it, because false alarms and untested doubts both cost trust.
- When a fix filters input by pattern, move it to the sink's safe API, because pattern filters are bypassable (CISA).
- When UI tests and the scanner pass, send raw requests beyond the UI and off the happy path, because logic flaws live there and scanners do not model intent.
- When the source looks clean, inspect the built artifact and the live storage rules too, because that is where AI-built apps leak keys and open tables.
- When showing impact, read a test record or a schema rather than real data, because a proof that copies data is itself an exposure (PTES).
- When writing the regression test, run it against the vulnerable version first and watch it fail, because a test that never failed proves nothing.
- When a fix lands, search for its siblings in other routes and modules, because fixing one instance leaves the variants open.
