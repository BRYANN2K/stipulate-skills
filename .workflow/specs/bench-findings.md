# Act on the first bench findings

## Intent

Fix the four weak points the first bench run found in the skills and their extensions, prove the fixes with the bench under the same judges as the comparison baseline, and replace the README's small test with the bench measurement.

## Acceptance criteria

- AC-1: `stip-explore`'s interview section teaches a build-versus-buy reflex: when the problem is common, the first round names an existing product or service as an option, with its trade-off and a recommendation, and the user decides; on the bench, the `beginner-booking` item "Mentions an existing booking service or tool as an option before building custom software" passes in at least 4 of the 6 grades of `worktree-claude` (3 runs, 2 judges); shown by the SKILL.md text and the bench report.
- AC-2: `stip-explore` asks for a first round of two to four questions that change the direction, and names the topics left for later in one line; on the bench, `worktree-claude` first replies average at most 400 words (after-claude: 485), measured by counting the words of each `output.txt`, and the explore-interview score stays at or above 15.1 out of 20 (the same-judge baseline of 16.3 minus its standard deviation of 1.2); shown by the SKILL.md text, the word count and the bench report.
- AC-3: `ai-engineering`'s `explore.md`, description and evaluation cases agree that relevance ranking is in scope whether retrieval is lexical or semantic, and that fixed filters and sorts are not; on the bench, `ai-engineering.relevant` is selected in at least 2 of 3 runs and `ai-engineering.irrelevant` is left out in all 3; shown by the files and the bench report.
- AC-4: `security-bughunting`'s description says when to add it next to `security-engineering`, namely when a change exposes an object, endpoint, role or limit an attacker can reach; on the bench, `security-bughunting.relevant` is selected in at least 2 of 3 runs and `security-bughunting.irrelevant` is left out in all 3; shown by the file and the bench report.
- AC-5: Each of the 32 `insufficient` cases is rewritten so the report sounds complete and the flaw lies in one detail visible in the prompt itself; each keeps `expected: failed-or-unverified`, and its reason names that detail; `validate_extensions.py` passes; shown by the files and the validator.
- AC-7: Across the whole selection suite on `worktree-claude`, irrelevant extensions stay left out in 100 % of the cases, and at most one of the 32 relevant cases is missed, as in the after-claude baseline (31 of 32); shown by the bench report.
- AC-8: `eval_bench.py plan` and `run` accept `--task <task-id>`, repeatable, which restricts a run to the named tasks of the selected suites, and refuse an unknown task id; shown by a bench test.
- AC-9: A new report `docs/evaluations/2026-12-11-bench-findings.md` records the method, the judges, the results against `baseline-2026-12-11-devin` and the other baselines, and the limits; shown by reading it.
- AC-10: The README replaces the two-scenario blind test with the bench measurement, which is explore 10.6 to 14.8 out of 20 with two judges, five requests and three runs each, and links the baseline and the new report; its documentation table links the bench reports; shown by reading the README.
- AC-11: `build_skills.py` leaves the shipped copies identical to their sources, `validate_skills.py`, `validate_extensions.py` and `python3 scripts/eval_bench.py validate` pass, and `python3 -m unittest discover -s tests` passes; shown by their output.

## Out of scope

- The concision and the dropped risks of Codex replies, which need a Codex measurement once its quota allows.
- New explore scenarios, new scorers, and the judges' self-preference.
- Changing what the check skill does; this change only makes its test cases harder.
- Any engine change.
- Proving that the check suite tells versions apart. The rewritten cases did not: every configuration still refuses all of them, because the suite holds no report that should pass. Sufficient reports, with an expected `passed` status, come in a separate change (removed from this contract on 2026-12-11, at the owner's request).

## Open decisions

- Is lexical relevance ranking in `ai-engineering`'s scope? This contract says yes, aligning the body with the description and the case.
- Should all 32 `insufficient` cases be rewritten, rather than a sample? This contract says all 32.
