---
name: stip-check
description: Verify an applied change on two separate axes, every acceptance criterion against fresh observed evidence on the current working tree, and code health against the repository's standards. Exercise the failure path, then record the check report; corrections go back through stip-apply.
license: Apache-2.0
metadata:
  version: "2.2.0"
  author: BRYANN2K
---

# stip-check

Verify the result against the approved contract without redesigning or adding requirements. Review on **two separate axes** (ideally separate passes or reviewers).

## 1. Spec axis (evidence-based)

Read `brief <id> --phase check` and selected extensions' `check.md` (review lens, qualifying observations, failure paths, limits). Verify **only** the approved `AC-n` (unadopted candidate criteria are not requirements; keep thresholds as approved).

For every `AC-n`, observe actual behaviour on the current tree and cite command/protocol, environment/version, data covered, and limits:
- **Building, existing files, written tests, or tool exit alone are not behavioural evidence** — the observed outcome is.
- **Exercise the failure path:** invalid input, denied caller (another user or anonymous), timeout, empty state, forced dependency failure.
- **Assign honest statuses with concrete reasons:**
  - `passed` — cites the direct observation matching the criterion and its failure path (when relevant). Do not falsely mark a pre-archive criterion `unverified` for lacking post-release production traffic when its contracted behaviour, failure paths, and qualifying domain observations are concretely evidenced on the current tree.
  - `failed` — cites the contradicting observation (wrong status, leak, missing check, broken threshold).
  - `unverified` — cites exactly what observation is missing and why (e.g., stale commit, wrong environment/scope, simulated only, unexercised failure path, missing production access/credentials/real users). Keeps the change from passing until observed or revised via `stip-validate`.
- **Keep evidence types distinct:** simulated tests vs. real observations vs. post-release operational metrics.

## 2. Code-health axis

Check the diff against repository standards (linters, conventions, patterns), then inspect:
- **Duplication** that will drift; **shallow vs. deep modules**; **glossary-aligned naming**;
- **Test quality** (attached to agreed seams, fails when behaviour breaks, mocks only at system boundaries);
- **Code smells** (long functions, repeated conditionals, dead code, primitive obsession);
- **Security basics** (input validation at trust boundaries, no secrets in code/logs, server-side authorization).

Classify findings as **blocking** (fix via `stip-apply`), **follow-up** (future change), or **contract change** (back to `stip-validate`).

## 3. Record & reconcile

1. Run `snapshot` after the last source edit.
2. Submit results JSON (stdin or outside repo) covering each `AC-n` exactly once (keep secrets/private payloads out of `evidence`, as `evidence.md` is committed):
   ```text
   {"subject_digest":"<digest>","criteria":[{"id":"AC-1","status":"passed|failed|unverified|not-applicable|pending-docs","evidence":"<command/result>"}]}
   ```
   Under `.workflow/org/` with check gates, include `"gates":[{"id","status":"passed|failed|not-applicable","evidence","by"}]` (a `person` gate requires the person's actual answer quoted in `evidence`).
3. Run `check <id> --results <file-or-dash>`. Advances to `checked` only if every criterion is `passed` (or `pending-docs` in v2) and every gate passes; otherwise exits 2 in `applying` (`not-applicable` requires contract revision).
4. Report gaps and code-health findings; corrections return to `stip-apply`, then re-check. Once `checked`, continue immediately into `stip-docs` without waiting for another user turn.

## Orchestration & Runtime

For schema v2, read [references/orchestration.md](references/orchestration.md): dispatch check tasks to sessions distinct from implementers without prescribing verdicts; accept all apply/check contributions and ensure workers are quiescent before finalizing. A favorable review or completed session never replaces observed evidence.

```text
python3 <this-skill-directory>/scripts/workflow.py --root <physical-project-root> <command>
```

Offline runtime (Python 3.10+, Git; `--help` for arguments). Evidence is snapshot-bound; never fabricate observations to advance state.
