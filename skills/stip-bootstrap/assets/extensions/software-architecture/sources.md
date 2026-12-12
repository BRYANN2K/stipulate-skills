# software-architecture — sources

Editorial synthesis written on 2026-12-07 from research gathered on 2026-12-06. The phase references adapt these sources to Stip; they are not endorsed by their authors.

## Adapted material

- [mattpocock/skills](https://github.com/mattpocock/skills) — Matt Pocock, MIT licence. Ideas adapted and rephrased, with no text copied:
  - [codebase-design](https://github.com/mattpocock/skills/tree/main/skills/engineering/codebase-design): deep modules described by leverage and locality, the deletion test, the interface as the test surface, and a seam that becomes real only with a second adapter.
  - [DESIGN-IT-TWICE.md](https://github.com/mattpocock/skills/blob/main/skills/engineering/codebase-design/DESIGN-IT-TWICE.md): comparing radically different interface shapes, produced by parallel sub-agents under different constraints, on depth, locality and seam placement, then recommending one.
  - [ADR-FORMAT.md](https://github.com/mattpocock/skills/blob/main/skills/engineering/domain-modeling/ADR-FORMAT.md): the bar for writing a decision record (hard to reverse, surprising without context, a real trade-off) and superseding records when decisions change.

## Primary sources

- [A Philosophy of Software Design](https://web.stanford.edu/~ouster/cgi-bin/book.php) — John Ousterhout, 2nd ed. (2021). Complexity, deep modules, design it twice, defining errors out of existence.
- [CS190 lecture notes: modular design](https://web.stanford.edu/~ouster/cgi-bin/cs190-winter18/lecture.php?topic=modularDesign) — John Ousterhout, Stanford. Deep versus shallow modules, classitis, information leakage.
- [On the Criteria To Be Used in Decomposing Systems into Modules](https://doi.org/10.1145/361598.361623) — David Parnas, Communications of the ACM (1972). Information hiding.
- [Documenting Architecture Decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions) — Michael Nygard (2011). Decision records kept with the code.
- [Software Architecture Guide](https://martinfowler.com/architecture/) — Martin Fowler. Architecture as "the important stuff"; internal quality and cruft.
- [Is High Quality Software Worth the Cost?](https://martinfowler.com/articles/is-quality-worth-cost.html) — Martin Fowler. Internal quality pays back quickly.
- [Monolith First](https://martinfowler.com/bliki/MonolithFirst.html) — Martin Fowler (2015). Extract services once boundaries are known.
- [Strangler Fig Application](https://martinfowler.com/bliki/StranglerFigApplication.html) — Martin Fowler. Incremental replacement of a system.
- [Parallel Change](https://martinfowler.com/bliki/ParallelChange.html) — Danilo Sato on martinfowler.com. Expand, migrate, contract.
- [Legacy Seam](https://martinfowler.com/bliki/LegacySeam.html) — Martin Fowler, after Michael Feathers. Seams for changing behaviour without editing in place.
- [Choose Boring Technology](https://mcfunley.com/choose-boring-technology) — Dan McKinley (2015). Innovation tokens and known failure modes.
- [Amazon 2015 letter to shareholders](https://www.sec.gov/Archives/edgar/data/1018724/000119312516530910/d168744dex991.htm) — Jeff Bezos. One-way and two-way doors.
- [The Standard of Code Review](https://google.github.io/eng-practices/review/reviewer/standard.html) — Google Engineering Practices. Approving changes that improve overall code health.
- [Hyrum's Law](https://www.hyrumslaw.com/) — Hyrum Wright. Every observable behaviour gets depended on.
- [Tidy First?](https://www.oreilly.com/library/view/tidy-first/9781098151232/) — Kent Beck (2023). Separating structure changes from behaviour changes.
- [Alistair Cockburn](https://alistaircockburn.com/Bio) — Alistair Cockburn. The walking skeleton.
- [Building Evolutionary Architectures](https://evolutionaryarchitecture.com/) — Neal Ford, Rebecca Parsons, Patrick Kua. Fitness functions that protect architectural properties.

## Evidence on assisted code

- [AI Copilot Code Quality 2025](https://www.gitclear.com/ai_assistant_code_quality_2025_research) — GitClear. Vendor research: cloned lines rose and moved lines fell between 2020 and 2024.
- [Announcing the 2024 DORA report](https://cloud.google.com/blog/products/devops-sre/announcing-the-2024-dora-report) — Google Cloud. AI adoption associated with lower delivery stability.
- [DORA 2025 report](https://dora.dev/research/2025/dora-report/) — DORA. AI as an amplifier of existing strengths and weaknesses.

Several publisher pages (ACM, SEC, O'Reilly) refuse automated fetches. Their references were taken from the 2026-12-06 research notes and were not re-read on 2026-12-07.

## The trade's words

- **Deep module**: a small interface over substantial behaviour, so callers learn little and get much.
- **Interface**: everything a caller must know, including signature, invariants, ordering, errors and configuration.
- **Information hiding**: each module owns one design decision that others need not know (Parnas).
- **Seam**: a place where behaviour can be substituted without editing the code there (Feathers).
- **Deletion test**: imagine removing a module to see whether it hides complexity or only forwards it.
- **Coupling and cohesion**: how much modules depend on each other, and whether a module's parts change for the same reason.
- **One-way and two-way doors**: decisions that are costly to reverse, and decisions that are cheap to reverse.
- **Design it twice**: sketch two radically different shapes before choosing one (Ousterhout).
- **Decision record**: a short note with the context, the decision and the reason, kept with the code.
- **Fitness function**: an automated check that protects an architectural property, such as a dependency rule in CI.
- **Walking skeleton**: the thinnest working end-to-end version of the system, deployed.
- **Expand–contract and strangler fig**: change a contract by adding the new form, migrating callers and removing the old; replace a system piece by piece around the old one.
