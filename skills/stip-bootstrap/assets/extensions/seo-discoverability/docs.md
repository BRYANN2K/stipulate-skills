# seo-discoverability — docs

## Readers and their needs

- **Content authors**: conventions for titles, meta descriptions, and main headings; how to exclude a page; each key page's search intent; and when structured data applies.
- **Maintainers**: URL map with dated redirects and retirement dates, `robots.txt` and AI-crawler policy with rationale per rule, sitemap generation, canonical rules, and HTML-seam tests guarding them across framework upgrades.
- **Owner**: who holds the Search Console property, what to watch post-release (Page indexing report, bot errors in server logs, Core Web Vitals) and when, plus a plain statement that indexing is observed while ranking is never promised.
- **On-call**: accidental de-index signals (drop in indexed pages, spike in bot 404s/5xx) and first checks (production `robots.txt`, template raw HTML, redirects).
- Record every URL migration as a dated decision with the full old-to-new map attached for future traffic investigations.
