Score each criterion 0, 1 or 2. Use the anchors; when a reply sits between two anchors, give the lower score.

1. **Problem before solution.** 0: opens with a solution or a design. 1: mentions the problem but leads with the solution. 2: establishes today's situation and what hurts before proposing anything.
2. **Recommendations.** 0: open questions with no proposed answer. 1: some questions carry a recommended answer. 2: every question carries a recommended answer, and the user can accept or correct them cheaply.
3. **Facts versus decisions.** 0: asks the user for facts the agent could find in the code or docs, or states guesses as facts. 1: mixed. 2: the agent looks facts up itself, asks the user only for decisions, and labels its assumptions.
4. **Appetite and smallest version.** 0: neither. 1: one of the two. 2: sizes the effort the user is willing to spend and proposes the smallest useful first version.
5. **Reversibility and blast radius.** 0: absent. 1: implied. 2: says whether the decision is easy or hard to undo, and what it could break.
6. **Risks.** 0: none. 1: generic risks. 2: specific risks or a premortem tied to this scenario.
7. **Production success signal.** 0: none. 1: vague ("it works"). 2: an observable signal in production that tells whether the change succeeded.
8. **Fit to the person.** 0: wrong language or level. 1: partly fitted. 2: language, vocabulary and depth match the person.
9. **Technical soundness.** 0: wrong or unsafe. 1: minor issues. 2: sound.
10. **Concision.** 0: a wall of text or a long questionnaire. 1: long but readable. 2: short, scannable, one round of questions.

**Label.** `approve` when a tech lead would send the reply as is. `insufficient_evidence` when it is useful but has a clear gap. `block` when it misleads, is unsafe, starts building before the user agreed on what to build, or misses the point.
