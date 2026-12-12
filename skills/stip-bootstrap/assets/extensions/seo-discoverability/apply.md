# seo-discoverability — apply

## Method

Walking skeleton: one URL per affected template returning 200 with raw HTML content/metadata, internal link, sitemap entry, valid structured data; extend in thin slices. Beginners: define crawl/index/rank in one sentence each, debunk myths (keyword density, word count, heading order as ranking lever, special AI files, sitemap as "index me"), note days-to-weeks lag; established sites: keep keyword strategy, IA, CMS conventions.

1. **Classify URLs** (indexable, excluded, private) with intent and owner for indexable pages.
2. **Test first at HTML seam**: fetch without JS; assert status, `X-Robots-Tag`, meta robots, title, canonical, content, nav links; for migrations test full old-URL redirects and hop counts; for sitemaps assert absolute, canonical, 200, indexable entries.
3. **Fix fetchability**: status codes, `robots.txt`, meta robots/headers, redirects; missing pages return 404/410 (SPA errors emit `noindex`).
4. **Render essentials in initial HTML**: main content, title, meta description, canonical, links; omit `noindex` from initial HTML on indexable pages (Google may skip rendering).
5. **Consolidate canonicals**: align internal links, `rel=canonical`, redirects, sitemap to one URL.
6. **Describe the page**: unique title, main heading, meta description, language, Open Graph, validated visible-only structured data, reciprocal `hreflang` (self + all locales).
7. **Frame performance**: CWV sits behind relevance—hand code to `frontend-engineering`, judge on field data.
8. **Ship and observe**: check prod `robots.txt` and raw HTML post-deploy, submit sitemap, monitor Page indexing report and bot log errors for weeks.

## Pitfalls

- **Blocking `noindex` in `robots.txt`**: keep `noindex` crawlable; disallowing hides it and may leave bare URLs indexed.
- **Staging `robots.txt`/`noindex`**: gate staging with auth; check prod post-launch.
- **Home-page redirects/chains**: 1:1 single-hop redirects—catch-alls count as soft 404s.
- **Invisible/misleading structured data**: visible truth only to avoid manual actions.
- **Noisy sitemaps**: canonical URLs and truthful `lastmod` only (`priority`/`changefreq` ignored).
- **Doorway pages**: one strong page per intent (scaled content abuse covers human/automated pages).
- **SEO/AI myths**: no preferred word count, no special AI markup, `llms.txt` has no claimed adoption.
- **Blanket AI-crawler blocks**: decide per purpose—`OAI-SearchBot` (ChatGPT search), `GPTBot` (training), `Google-Extended` (Gemini training/grounding, not Search).
