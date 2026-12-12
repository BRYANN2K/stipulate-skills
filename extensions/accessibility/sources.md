# accessibility — sources

Accessed 2026-12-06. Primary sources unless marked secondary. W3C standards and laws keep their own scope; they bind a project only when its `spec.md` declares them.

- [What's new in WCAG 2.2](https://www.w3.org/WAI/standards-guidelines/wcag/new-in-22/) — W3C WAI, 2023. New criteria; 4.1.1 removed.
- [WCAG 2.2 published as ISO/IEC 40500:2025](https://www.w3.org/WAI/news/2025-10-21/wcag22-iso) — W3C, 2025.
- [WCAG 3 introduction](https://www.w3.org/WAI/WCAG3) — W3C WAI. Still a draft; not a basis for claims.
- [Understanding Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html) — W3C.
- [ARIA Authoring Practices: Read Me First](https://www.w3.org/WAI/ARIA/apg/practices/read-me-first/) — W3C APG. "No ARIA is better than bad ARIA"; a role is a promise.
- [Using ARIA](https://www.w3.org/TR/using-aria/) — W3C, discontinued in favour of APG.
- [The WebAIM Million](https://webaim.org/projects/million/) — WebAIM, 2026. The most common detectable failures; the ARIA correlation.
- [Screen Reader User Survey #10](https://webaim.org/projects/screenreadersurvey10/) — WebAIM, 2024. Heading navigation.
- [Easy Checks](https://www.w3.org/WAI/test-evaluate/preliminary/) and [Involving Users in Evaluating Web Accessibility](https://www.w3.org/WAI/test-evaluate/involving-users/) — W3C WAI.
- [What we found when we tested tools on the world's least-accessible webpage](https://accessibility.blog.gov.uk/2017/02/24/what-we-found-when-we-tested-tools-on-the-worlds-least-accessible-webpage/) — Mehmet Duran, GDS, 2017.
- [Automated testing study](https://www.deque.com/blog/automated-testing-study-identifies-57-percent-of-digital-accessibility-issues) — Deque, 2021. Secondary (vendor study).
- [Accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility) — Apple Human Interface Guidelines. Text size, gestures, keyboard, Reduce Motion.
- [Building a more accessible GitHub CLI](https://blog.github.com/engineering/user-experience/building-a-more-accessible-github-cli/) — GitHub, 2025. Terminal accessibility.
- [Designing safer web animation for motion sensitivity](https://alistapart.com/article/designing-safer-web-animation-for-motion-sensitivity/) — Val Head. Vestibular triggers.
- [Toggle buttons](https://inclusive-components.design/toggle-button/) and [Menus and menu buttons](https://inclusive-components.design/menus-menu-buttons/) — Heydon Pickering, Inclusive Components.
- [Inclusive Design Principles](https://inclusivedesignprinciples.info/) — Swan, Pouncey, Pickering, Watson.
- [forced-colors](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/forced-colors) — MDN.
- [ARIA snapshots](https://playwright.dev/docs/aria-snapshots) — Playwright. Accessibility-tree snapshots in tests.
- [European Accessibility Act, Directive (EU) 2019/882](https://eur-lex.europa.eu/eli/dir/2019/882/oj/eng) — European Union. Scope, dates and the microenterprise exemption.
- [FTC order against accessiBe](https://ftc.gov/news-events/news/press-releases/2025/04/ftc-approves-final-order-requiring-accessibe-pay-1-million) — US FTC, 2025. Penalty for overlay conformance claims.
- [VPAT](https://www.itic.org/policy/accessibility/vpat) — ITI. The template behind accessibility conformance reports.

## The trade's words

- **POUR**: perceivable, operable, understandable, robust.
- **Name, role, value**: what assistive technology must know about each control.
- **Accessibility tree**: the semantic structure exposed to assistive technology.
- **A role is a promise**: ARIA declares behaviour the author must then build.
- **Focus order, focus visible, focus not obscured**: where focus goes, that it shows, and that nothing hides it.
- **Keyboard trap**: focus that cannot leave a component.
- **Live region**: an area whose changes are announced.
- **Reflow**: content fitting narrow widths and high zoom without two-dimensional scrolling.
- **Vestibular trigger, reduced motion**: motion that causes dizziness, and the setting that limits it.
- **Forced colours**: the operating system's high-contrast mode replacing author colours.
- **Conformance versus usability**: criteria met, versus the task working for disabled people.
