# privacy-engineering — sources

Practitioner synthesis from research consulted on 2026-12-06. The method is our adaptation; the cited organizations do not certify it. It is not legal advice: a law binds the contract only when the project declares it in `spec.md`.

## Method

- [Privacy Design Strategies](https://www.cs.ru.nl/~jhh/publications/pds-booklet.pdf), Jaap-Henk Hoepman, 2022; the eight strategies and their tactics.
- [LINDDUN threat types](https://linddun.org/threat-types/) and [LINDDUN GO](https://linddun.org/go/), KU Leuven DistriNet; privacy threat categories and a lightweight card method.
- [Privacy as Contextual Integrity](https://digitalcommons.law.uw.edu/wlr/vol79/iss1/10), Helen Nissenbaum, Washington Law Review, 2004.
- [Privacy by Design: The 7 Foundational Principles](https://www.ipc.on.ca/en/media/1516/download), Ann Cavoukian, IPC Ontario; privacy as the default setting.
- [Privacy in the product design lifecycle](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/designing-products-that-protect-privacy/privacy-in-the-product-design-lifecycle/kick-off/), ICO, 2023; early data mapping, impact screening, synthetic prototypes.
- [Deletion on Google Cloud](https://docs.cloud.google.com/security/deletion), Google Cloud; staged deletion, backup expiry, crypto-erasure.

## Re-identification

- [How do we ensure anonymisation is effective?](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/how-do-we-ensure-anonymisation-is-effective), ICO, 2025, under review; motivated intruder, singling out, linkability.
- [Simple Demographics Often Identify People Uniquely](https://dataprivacylab.org/projects/identifiability/paper1.pdf), Latanya Sweeney, 2000; ZIP code, sex and birth date.
- [Revisiting the Uniqueness of Simple Demographics](https://crypto.stanford.edu/~pgolle/papers/census.html), Philippe Golle, 2006; replication.
- [Estimating the success of re-identifications in incomplete datasets](https://pmc.ncbi.nlm.nih.gov/articles/PMC6650473), Rocher, Hendrickx and de Montjoye, Nature Communications, 2019; fifteen attributes.
- [EDPB pseudonymisation guidelines](https://edpb.europa.eu/news/news/2025/edpb-adopts-pseudonymisation-guidelines-and-paves-way-improve-cooperation_en), EDPB, 2025; pseudonymised data remains personal data.
- [EDPS v SRB, C-413/23 P](https://eur-lex.europa.eu/case/EN/C_413_23_P), CJEU, 2025; recipient-relative view of pseudonymised data.

## Trackers, identifiers and AI

- [Best practices to avoid sending personally identifiable information](https://support.google.com/analytics/answer/6366371), Google; identifiers leaking through URLs, titles and events.
- [Cookie Banner Taskforce report](https://www.edpb.europa.eu/our-work-tools/our-documents/other/report-work-undertaken-cookie-banner-taskforce_en), EDPB, 2023; refusal option, pre-ticked boxes, deceptive design.
- [AI Privacy Risks and Mitigations for LLMs](https://www.edpb.europa.eu/documents/support-pool-of-experts/ai-privacy-risks-mitigations-large-language-models-llms_en), Isabel Barberá for the EDPB support pool, 2025; author's view, not an EDPB position.

## Law, for projects that declare it

- [GDPR Article 5](https://gdpr-info.eu/art-5-gdpr/), with Articles 12, 25, 33 and 35 on the same site; principles, defaults, deadlines and impact-assessment triggers (unofficial copy of the regulation).
- [EDPB Guidelines 4/2019 on Article 25](https://www.edpb.europa.eu/sites/default/files/files/file1/edpb_guidelines_201904_dataprotection_by_design_and_by_default_v2.0_en.pdf), EDPB; data protection by design and by default.
- [NIST Privacy Framework 1.0](https://csrc.nist.gov/pubs/cswp/10/nist-privacy-framework-version-10/final), NIST; voluntary, law-agnostic risk management. Version 1.1 was a draft at the last review.
- [ISO 31700-1:2023](https://www.iso.org/standard/84977.html), ISO; public summary of consumer privacy-by-design requirements; the paid full text was not read.

## Incidents

- [FTC action against GoodRx](https://www.ftc.gov/news-events/news/press-releases/2023/02/ftc-enforcement-action-bar-goodrx-sharing-consumers-sensitive-health-info-advertising), FTC, 2023; health data shared with advertisers.
- [Facebook stored passwords in plain text](https://krebsonsecurity.com/2019/03/facebook-stored-hundreds-of-millions-of-user-passwords-in-plain-text-for-years/), Brian Krebs, 2019; secrets in logs and broad internal access.
- [Tea's official statement](https://simonwillison.net/2025/Jul/26/official-statement-from-tea/), via Simon Willison, and [TechCrunch's report](https://techcrunch.com/2025/07/26/dating-safety-app-tea-breached-exposing-72000-user-images), 2025; a legacy bucket, retained identity photos, location metadata.

## The trade's words

- **Data minimization**: process only what each purpose needs.
- **Purpose limitation**: no reuse in ways incompatible with the stated purpose.
- **Storage limitation**: keep identifiable data only as long as the purpose requires.
- **Privacy by default**: the out-of-the-box setting is the most protective one that still works.
- **Contextual integrity**: a flow is appropriate when it matches the norms of its context.
- **Quasi-identifier**: an attribute harmless alone that identifies a person in combination.
- **Motivated intruder test**: could a determined, resourced person re-identify this data?
- **Pseudonymization**: identifiers replaced while re-linking stays possible, so the data remains personal.
- **Data map**: the inventory of personal data, purposes, recipients, locations and retention.
- **Processor**: a third party that processes personal data on your behalf.
- **DPIA**: data protection impact assessment for likely high-risk processing.
- **LINDDUN**: privacy threat categories used to elicit threats across a data flow.
