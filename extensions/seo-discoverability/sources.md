# seo-discoverability — sources

Primary sources behind this extension, accessed on 2026-12-06 unless noted. The method and candidate criteria are Stip's synthesis, not Google's or any other publisher's requirements.

Google Search Central:

- [Understand JavaScript SEO basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics) — render queue, `href` links, soft 404s in single-page apps, `noindex` and rendering.
- [Introduction to robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/intro) — robots.txt does not prevent indexing.
- [Block Search indexing with noindex](https://developers.google.com/search/docs/crawling-indexing/block-indexing) — `noindex` must be crawlable; meta tag versus header.
- [Consolidate duplicate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls) — canonical signals and common mistakes.
- [Site moves with URL changes](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes) — URL mapping, permanent redirects, keeping them a year or more.
- [Make your links crawlable](https://developers.google.com/search/docs/crawling-indexing/links-crawlable) — anchors and anchor text.
- [Build and submit a sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) — limits, canonical absolute URLs, `lastmod`.
- [Large site owner's guide to managing your crawl budget](https://developers.google.com/search/docs/crawling-indexing/large-site-managing-crawl-budget) — who needs crawl-budget work.
- [Creating helpful, reliable, people-first content](https://developers.google.com/search/docs/fundamentals/creating-helpful-content) — people-first content, E-E-A-T, no preferred word count.
- [SEO Starter Guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide) — heading order matters for screen readers, not for Search; no keywords meta tag. Consulted 2026-12-07.
- [Spam policies](https://developers.google.com/search/docs/essentials/spam-policies) — scaled content abuse, cloaking, doorways.
- [AI features and your website](https://developers.google.com/search/docs/appearance/ai-features) — no special files or markup needed.
- [Structured data policies](https://developers.google.com/search/docs/appearance/structured-data/sd-policies) — visible-content rule, no guarantee, manual actions.
- [Title links](https://developers.google.com/search/docs/appearance/title-link) — title practices and causes of rewriting.
- [Understanding page experience](https://developers.google.com/search/docs/appearance/page-experience) — relevance first; page experience helps among comparable pages and guarantees no ranking. Consulted 2026-12-07.
- [Core Web Vitals](https://developers.google.com/search/docs/appearance/core-web-vitals) — the metrics and their place in page experience. Consulted 2026-12-07.
- [Localized versions of your pages](https://developers.google.com/search/docs/specialty/international/localized-versions) — `hreflang`, each version listing itself and all others. Consulted 2026-12-07.
- [Page indexing report](https://support.google.com/webmasters/answer/7440203) — indexing statuses; some exclusion is normal.
- [Google-Extended](https://developers.google.com/crawling/docs/google-extended) — training and grounding control, no effect on Search.

Others:

- [Overview of OpenAI crawlers](https://developers.openai.com/api/docs/bots) — OpenAI; `OAI-SearchBot`, `GPTBot`, `ChatGPT-User`.
- [How Google handles JavaScript throughout the indexing process](https://vercel.com/blog/how-google-handles-javascript-throughout-the-indexing-process) — Vercel and MERJ (2024); empirical study of rendering.
- [The rise of the AI crawler](https://vercel.com/blog/the-rise-of-the-ai-crawler) — Vercel and MERJ (2024); major AI crawlers did not execute JavaScript.
- [The /llms.txt file](https://llmstxt.org/) — Jeremy Howard; the proposal, with no search-engine adoption claimed.
- [The Open Graph protocol](https://ogp.me/) — social preview metadata for shared links.
- [Getting started with schema.org](https://schema.org/docs/gs.html) — Schema.org vocabulary. Carried over, consulted 2026-09-07.

The writing method of this package adapts Matt Pocock's `writing-for-agents` skill ([mattpocock/skills](https://github.com/mattpocock/skills), MIT).

## The trade's words

- **Crawl / render / index / serve**: the stages a page passes through on its way to results.
- **Canonical URL**: the representative URL chosen among duplicates.
- **`noindex` versus `Disallow`**: an indexing directive versus a crawl restriction.
- **Soft 404**: an error or empty page served with a 200 status.
- **Semantic structure**: HTML that states what things are (headings, main content, real links, language), which helps bots parse the page and assistive technology read it.
- **Structured data (JSON-LD)**: machine-readable facts about visible content that can make a page eligible for a rich result.
- **Core Web Vitals**: field measures of loading, responsiveness and visual stability that are part of page experience.
- **`hreflang`**: annotations linking language and regional versions of a page.
- **Crawl budget**: how much of a very large site an engine will crawl; rarely a concern below about a million pages.
- **Scaled content abuse**: mass-produced pages made mainly to manipulate rankings, whoever or whatever writes them.
- **URL Inspection / Page indexing report**: Search Console's views of how Google sees a URL and why it is or is not indexed.
- **User-agent token**: a robots.txt name such as `Googlebot`, `OAI-SearchBot`, `GPTBot` or `Google-Extended`.
