# seo-discoverability — check

## Review lens

Fetch as a bot, not as a browser. First: can every page meant to be found be fetched and indexed with its content in the raw HTML, and is every page meant to stay out actually kept out? Then: do all canonical signals agree? Acceptable work clears the pipeline for the pages in scope. Good work also has tests that keep it cleared, a complete redirect map for any moved URL, and a written crawler policy.

## Observations that count as evidence

- Raw HTTP responses for each affected URL: status, `X-Robots-Tag`, redirect target and hop count.
- Raw HTML of each affected template, fetched without JavaScript, showing main content, title, meta description, canonical and navigation links.
- The production robots.txt tested against the affected URLs.
- The full old-URL list run through the redirects, with every result recorded.
- The sitemap checked entry by entry: absolute, canonical, 200, indexable, within the size limits.
- Rich Results Test or Schema Markup Validator output for each structured-data type, beside the visible content it describes.
- After launch, URL Inspection for each key page, reporting it indexed or giving the reason.
- Core Web Vitals from field data where traffic allows; lab measures labelled as lab.

These do not count: the page as it looks in the developer's browser, which runs JavaScript and may be logged in; a sitemap that merely exists; valid JSON-LD presented as a rich result; a perfect automated SEO score, which checks only basics; or a ranking seen in a personalised search.

## The failure path to exercise

This domain usually breaks silently: metadata is perfect, but the page is blocked by a robots rule or a `noindex` carried over from staging; or the raw HTML is an empty shell because everything renders client-side; or a migration sends old URLs to the home page. Exercise it after deploy: fetch production robots.txt and raw HTML of each template, and run the complete redirect list against production.

## Candidate criteria

- Every indexable URL in scope returns 200, is not disallowed, has no `noindex` in its raw HTML or headers, and declares a deliberate canonical.
- The raw HTML of each affected template contains the main content, title, meta description, canonical and primary navigation links before any script runs.
- Excluded URLs carry `noindex` and stay crawlable, or sit behind authentication; missing URLs return 404 or 410.
- Every mapped old URL redirects permanently, in one hop, to its equivalent, tested over the full list.
- Sitemaps list only canonical, indexable, absolute URLs within the protocol's limits.
- Structured data passes validation and matches the visible content.
- Titles are unique across the affected pages and consistent with their main headings.
- Localized versions carry reciprocal `hreflang` annotations, each listing itself and all the others.

## Limits

Indexing can only be observed through the engine's tools, days to weeks after launch, and needs the owner's verified Search Console property; until then it stays `unverified`. Rankings, traffic, click-through, rich-result display and inclusion in AI answers depend on external systems and competitors. They are not acceptance properties; any criterion that names them stays `unverified` with that reason. Field Core Web Vitals need real-user traffic over the reporting window.
