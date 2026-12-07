# seo-discoverability — docs

## Readers and their needs

- **Content authors** need the conventions for titles, meta descriptions and main headings, how to mark a page as excluded, which intent each key page serves, and when structured data applies to their content.
- **Maintainers** need the URL map with dated redirects and the date each one may be retired, the robots and AI-crawler policy with the reason for each rule, how the sitemap is generated, the canonical rules, and the HTML tests that guard them, so that a framework upgrade does not silently undo them.
- **The owner** needs to know who holds the Search Console property, what to watch after a release (Page indexing report, bot errors in server logs, Core Web Vitals) and when, and a plain statement of what was and was not promised: indexing is observed, ranking is never promised.
- **Whoever is on call** needs the signs of an accidental de-index (a drop in indexed pages, a spike in bot 404s or 5xx errors) and the first checks to run: production robots.txt, the raw HTML of the affected template, and the redirects.

Record a migration as a dated decision, with the old-to-new map attached, because it is the document people search for months later when traffic moves.
