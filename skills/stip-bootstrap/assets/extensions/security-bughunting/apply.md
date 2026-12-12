# security-bughunting — apply

## Method

Hunt each slice as it lands—slice one sets the pattern later slices copy:

1. **Rules of engagement:** Change, local/test fixtures, synthetic data only; no third-party systems or destructive tests on shared envs (prod checks need owner authorization, non-destructive only).
2. **Map diff surface:** Entry points, roles, objects/owners, outbound calls, sinks, built client artifacts.
3. **Claims → hypotheses** per class: object/function/property authz, per-sink injection, SSRF, business logic (sequence, limits, races), response/artifact exposure.
4. **Test cheaply:** Owner, second user, anonymous caller, lower role; tamper IDs, fields, methods, step order, concurrency; trace source to sink.
5. **Minimal failing test:** Shortest impact sequence (expected vs. actual) as an automated HTTP/handler-seam test—proof now, regression guard later.
6. **Class-level fix:** Central authz, sink's safe API, or allow-list so undiscovered instances close too; verify green.
7. **Variant analysis:** Model root cause, match known bug, generalize one element at a time until noise dominates; propose Semgrep/CodeQL CI rule for recurring patterns.
8. **Report & pre-deploy:** Title, steps, expected vs. actual, impact, fix, regression test, variants searched, limits. Keep negative tests in CI, scan prod bundles/source maps for secrets, verify RLS/bucket policies reject public-key calls, confirm debug/admin unreachable, inventory legacy routes.

## Pitfalls

- **Single-account tests:** Use second real account + tenant—bugs hide on own objects (OWASP WSTG).
- **Unproven suspicions/dismissals:** Reproduce minimally before reporting; test before dismissing.
- **Pattern filters:** Use sink's safe API—filters get bypassed (CISA).
- **Stopping at UI/scanners:** Send raw HTTP off happy path; scanners miss business logic.
- **Source-only review:** Inspect bundles, source maps, live storage/DB rules where AI apps leak keys and open tables.
- **Copying real data:** Read synthetic records/schemas only—copying real data is exposure (PTES).
- **Untested guards:** Watch regression tests fail on vulnerable version first.
- **One-off fixes:** Hunt sibling routes/modules after every fix.
