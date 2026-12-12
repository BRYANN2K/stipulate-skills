# seo-discoverability — check

## Review lens

Fetch as a bot, not a browser: confirm intended pages are fetchable/indexable with raw HTML content, excluded pages stay out, and canonicals agree. Good work adds HTML-seam tests, a redirect map, and a crawler policy.

## Observations that count as evidence

- Raw HTTP per URL: status, `X-Robots-Tag`, redirect target, hop count.
- Raw HTML per template (no JS): main content, title, description, canonical, nav links.
- Prod `robots.txt` tested against affected URLs.
- Full old-URL redirect list executed and recorded.
- Sitemap verified entry-by-entry: absolute, canonical, 200, indexable, within limits.
- Rich Results Test / Schema Validator output beside visible content.
- Post-launch URL Inspection for key pages (indexed status or reason).
- Field CWV where traffic allows (label lab data).
- **Not proof**: browser view (JS/logged in), existing sitemap alone, valid JSON-LD treated as rich result, 100% SEO score, personalized rankings.

## Failure path to exercise

SEO breaks silently: staging `Disallow`/`noindex` leaking to prod, empty client-rendered shells, or home-page redirects. Post-deploy, fetch prod `robots.txt` and template raw HTML, and run the full redirect list against prod.

## Candidate criteria

- Indexable URLs return 200, are crawlable, omit `noindex`, and declare canonicals.
- Template raw HTML holds main content, title, description, canonical, primary nav links pre-JS.
- Excluded URLs use crawlable `noindex` or auth; missing URLs return 404/410.
- Mapped old URLs redirect permanently in one hop (full-list tested).
- Sitemaps list only canonical, indexable, absolute URLs within limits.
- Structured data validates and matches visible content.
- Titles are unique across affected pages and match main headings.
- Localized versions carry reciprocal `hreflang` (self + all others).

## Limits

Indexing needs verified Search Console and days to weeks (`unverified` until observed). Rankings, traffic, CTR, rich results, and AI-answer inclusion depend on external systems/competitors—not acceptance properties (`unverified`); field CWV needs real traffic.
