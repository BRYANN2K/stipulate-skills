# seo-discoverability — apply

## Method

The walking skeleton is one representative URL per affected template, carried through the whole pipeline: it returns 200, its raw HTML holds the content and metadata, it is linked internally, it sits in the sitemap, and its structured data validates. Then each further template or URL group is a thin slice through the same checks.

1. **Classify the affected URLs.** Mark each as indexable, deliberately excluded or private, and note the intent and owner of each indexable page.
2. **Write the tests first at the HTML seam.** These tests are cheap and catch most regressions. Fetch each template's server response without running JavaScript and assert the status, the `X-Robots-Tag` header and meta robots, the title, the canonical, the main content and the navigation links. For a migration, add a test that runs the full old-URL list through the redirects and counts the hops. For the sitemap, assert that every entry is absolute, canonical, returns 200 and is indexable.
3. **Fix fetchability.** Status codes, robots.txt, meta robots and headers, redirects. Missing content returns 404 or 410, including in single-page apps, where the error view also carries `noindex`.
4. **Put the essentials in the initial HTML.** Render the main content, title, meta description, canonical and links on the server or at build time. Keep `noindex` out of the initial HTML of indexable pages, because Google may skip rendering when it sees it.
5. **Consolidate.** One canonical URL per piece of content; internal links, canonical tags, redirects and the sitemap all agree.
6. **Describe the page.** A unique title, one clear main heading, a meta description, the page language, and social preview metadata (Open Graph) so shared links show the right title and image. Add structured data only for content visible on the page, and validate it. For localized versions, add `hreflang` with each version listing itself and all the others.
7. **Treat performance as ranking context.** Google uses Core Web Vitals as part of page experience, but relevance comes first; good scores help when many useful pages compete and guarantee nothing. Hand the implementation to `frontend-engineering` and judge it on field data.
8. **Ship and observe.** Check production robots.txt and raw HTML right after deploy, submit the sitemap, then watch the Page indexing report and the server logs for bot errors over the following weeks.

Depth scales with risk. A new page on a healthy site needs the skeleton checks. A template, rendering or framework change needs before-and-after HTML parity tests across templates. A URL migration needs the complete redirect map tested on the full list and weeks of monitoring. Sites with millions of URLs add crawl-budget and log analysis.

## Pitfalls, stated as practice

- When a page should stay out of results, give it `noindex` and leave it crawlable, because a robots.txt block hides the directive and can still leave a bare URL in results.
- When a staging site needs hiding, put it behind authentication, and check production right after launch, because a `Disallow` or `noindex` copied from staging can de-index the real site.
- When old URLs move, redirect each one to its closest equivalent in a single hop, because a redirect to the home page counts as a soft 404 and chains add latency.
- When writing structured data, mark up only what is visible and true, because misleading markup can bring a manual action that removes rich-result eligibility.
- When building the sitemap, list only canonical URLs with a truthful `lastmod`, because Google ignores `priority` and `changefreq` and treats a sitemap as a hint.
- When someone proposes pages for every query variation, offer one strong page per intent, because scaled content abuse applies whether people or automation produce the pages.
- When someone asks for keyword density, word counts or a special AI file, point to what Google documents: no preferred word count, no special markup for AI features, and `llms.txt` as a proposal no search engine has said it uses. Spend the effort on crawlability and useful content instead.
- When choosing an AI-crawler policy, decide per purpose and write down why: blocking `OAI-SearchBot` removes the site from ChatGPT search answers, `GPTBot` concerns training, and `Google-Extended` governs Gemini training and grounding without affecting Search.
