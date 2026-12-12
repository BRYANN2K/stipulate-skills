# debugging-diagnosis — sources

Editorial synthesis written on 2026-12-07 from research gathered on 2026-12-06. The phase references adapt these sources to Stip; they are not endorsed by their authors.

## Adapted material

- [mattpocock/skills](https://github.com/mattpocock/skills) — Matt Pocock, MIT licence. Ideas adapted and rephrased, with no text copied:
  - [diagnosing-bugs](https://github.com/mattpocock/skills/tree/main/skills/engineering/diagnosing-bugs): the feedback loop as the core of debugging and its ordered list of ways to build one; tightening the loop to be fast, precise and deterministic; raising the reproduction rate of intermittent bugs; minimising until every element is load-bearing; three to five ranked falsifiable hypotheses shown to the user; tagged debug logs; a regression test at a seam that exercises the real pattern, with a missing seam reported as a finding; stating the confirmed cause in the commit.
  - [tdd](https://github.com/mattpocock/skills/tree/main/skills/engineering/tdd): red before green.

## Primary sources

- [The Debugging Book: Introduction to Debugging](https://www.debuggingbook.org/html/Intro_Debugging.html) — Andreas Zeller. The scientific method applied to debugging, defect, infection and failure, keeping a log, fixing the cause rather than the symptom.
- [The Debugging Book: Reducing Failure-Inducing Inputs](https://www.debuggingbook.org/html/DeltaDebugger.html) — Andreas Zeller. Minimising a failing input automatically.
- [Effective Troubleshooting](https://sre.google/sre-book/effective-troubleshooting/) — Google, Site Reliability Engineering. Hypothetico-deductive troubleshooting, common pitfalls, the value of negative results, mitigation first.
- [Debugging: the nine indispensable rules](https://dwheeler.com/essays/debugging-agans.html) — David A. Wheeler, review of David Agans' book (2002). Make it fail, quit thinking and look, change one thing at a time, keep an audit trail, check the plug.
- [Debugging Rules!](https://debuggingrules.com/) — David Agans. Companion site of the book.
- [A debugging manifesto](https://jvns.ca/blog/2022/12/08/a-debugging-manifesto/) — Julia Evans (2022). Inspect before squashing; there is always a reason.
- [The Infinite Hows](https://www.kitchensoap.com/2014/11/14/the-infinite-hows-or-the-dangers-of-the-five-whys/) — John Allspaw (2014). Contributing factors instead of a single root cause.
- [git-bisect](https://git-scm.com/docs/git-bisect) — Git project. Bisection and automated `bisect run` exit codes.
- [A10:2025 Mishandling of Exceptional Conditions](https://top10.owasp.org/2025/A10_2025-Mishandling_of_Exceptional_Conditions) — OWASP Top 10:2025. Improper error handling and failing open.

## Evidence on assisted code

- [Stack Overflow Developer Survey 2025: AI](https://survey.stackoverflow.co/2025/ai) — Stack Overflow. AI output that is "almost right" as the top frustration, and slower debugging of generated code.

Agans' nine rules were confirmed through Wheeler's review rather than the book. The companion site refuses automated fetches and was not re-read on 2026-12-07.

## The trade's words

- **Feedback loop**: one command that goes red on this exact symptom and green once it is fixed.
- **Minimal reproduction**: the smallest input and code path that still fails, where every remaining element is needed.
- **Falsifiable hypothesis**: a candidate cause stated with a prediction that an experiment can prove wrong.
- **Bisection**: halving the search space between a known good state and a known bad one, in history, input or configuration.
- **Defect, infection, failure**: the wrong code, the wrong state it creates, and the visible symptom (Zeller).
- **Heisenbug**: a failure that changes or vanishes when observed.
- **Flaky test**: a test that passes and fails on the same code.
- **Fail open, fail closed**: unsafe or safe behaviour when an error occurs.
- **Regression test**: a test that pins the fixed behaviour so the defect cannot return unnoticed.
- **Contributing factors**: the conditions that together produced a failure, rather than one root cause.
- **Audit trail**: the written log of hypotheses, experiments and results.
