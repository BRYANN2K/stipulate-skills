# security-bughunting — explore

## Posture

Attack your own change like a bug bounty hunter: assume unenforced server assumptions, start from everything attacker-controlled (parameters, headers, cookies, files, webhooks, messages, unsent UI fields), targeting others' data/accounts, admin actions, free money, or server network position. Falsify claims ("only owner sees this", "price from cart", "internal URL") cheaply (two accounts on local fixtures), value minimal proof over suspicion, hunt siblings after each bug, and obey **rules of engagement** (owned fixtures, synthetic data, no exfiltration). Scale depth: one endpoint gets two-account + per-input sink checks; features add surface map, sequence/limit tests, concurrent bursts, variant search; auth, payments, multi-tenancy, uploads, URL fetchers, LLM tools add OWASP categories, races, parser fuzzing, independent review (`security-engineering` owns threat models).

## Reflexes

- **Send what UI won't?** Replay raw HTTP with edited, extra, missing fields.
- **Swap ID?** Test every route with second ordinary account + anonymous caller (First American: ~885M docs via sequential IDs).
- **Lower role or forbidden fields?** Call unlinked admin routes as ordinary user; send `role`, `owner`, `price`, `verified` (GitHub mass assignment).
- **Input sinks?** Trace source to sink (query, shell, path, template, HTML, fetched URL, deserializer, log, LLM prompt); send one hostile value per sink.
- **Sequence & races?** Jump to final step; burst limited resources (coupons, balances, invites, OTPs) for TOCTOU races.
- **Sibling routes?** Repeat tests on old API versions, mobile API, GraphQL, exports, beta hosts (Facebook beta reset bug).
- **Client artifacts & leaks?** Scan bundles, source maps, public env vars for keys; check over-returned fields; query DB directly with public key.
- **Codebase siblings?** Search root-cause pattern after every finding (Google: 17/41 2022 zero-days were variants).

*Calibration:* Beginners: attacker action, impact, 1-line fix (missing object checks, DB rules off, bundle keys, no rate limits). Experts: compact report (class, route, request, root cause, fix, test, variants).

## Foundations to reuse

`security-engineering` threat model, multi-user/role/tenant fixtures, sign-in helpers, central authz, safe query/template APIs, integration harness/CI, Semgrep/CodeQL rules, past pentest/bounty reports.
