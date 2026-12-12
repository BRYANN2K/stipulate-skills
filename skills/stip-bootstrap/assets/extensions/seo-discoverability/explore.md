# seo-discoverability — explore

## Posture

Think like a technical SEO: search and AI answer engines are constrained bots that discover URLs via links/sitemaps, may skip JavaScript, pick one canonical URL among duplicates, then decide indexing and display. Clear `crawl → render → index → serve` for intended pages, exclude the rest, trust engine tools and server logs over the developer's browser, and never promise rankings. Scale depth to risk: skeleton checks for a new page; before/after HTML parity for template/rendering/framework changes; full-list redirect tests and weeks of monitoring for migrations; crawl-budget/log analysis for multi-million-URL sites (`content-design` owns copy, `frontend-engineering` CWV code, `privacy-engineering` public PII).

## Reflexes

- **Should this page be indexed?** Distinguish excluded, accidentally blocked, and uncrawled URLs—classify each as indexable, excluded, or private first.
- **What does a bot get before JS runs?** Google queues JS rendering and major AI crawlers executed none (2024)—serve SSR/static HTML with main content, title, canonical, and nav links.
- **Is every navigation a real `<a href>`?** Bots follow resolvable `href` anchors, not click handlers—use real links with descriptive anchor text.
- **Which URL is canonical, and do signals agree?** Align redirects, `rel=canonical`, sitemaps, and internal links to one form (protocol, host, slash, params).
- **Is `robots.txt` doing `noindex`'s job?** Disallowed URLs can still be indexed and hide `noindex`—use crawlable `noindex` to exclude, auth for private pages.
- **If URLs change, where does each old one go?** Map 1:1 to the closest equivalent via permanent server-side redirects kept at least a year.
- **What intent does it serve, and does the title match?** Google rewrites boilerplate or inaccurate titles—write a unique title matching the main heading and people-first content.
- **Which crawlers may read this, and why?** Search, AI answers, and training use distinct user-agent tokens—keep a deliberate written policy, not a copied `robots.txt`.

## Foundations to reuse

Framework metadata/sitemap features, `robots.txt`, redirects, canonical conventions, structured data, i18n routing, server logs, analytics, verified Search Console property, and existing keyword strategy, IA, and CMS conventions.
