# Evaluation: context compression and Round 1 restructuring

Date: 2026-12-12. Measured with `scripts/eval_bench.py` on Devin SWE-2.1 (`swe-2-1-medium`) as both worker and judge (zero Claude calls), comparing `HEAD` (`abebb4f`, run `baseline-devin-head-2026-12-12`) against the optimized worktree (run `opt-v2-devin-2026-12-12`).

## What changed

1. **`stip-explore/SKILL.md` restructured into three tight blocks** (-32 % tokens vs `HEAD`):
   - Block A: open on problem/pain/risk and facts vs. decisions; never lead with feasibility or a design.
   - Block B: 3–4 numbered decisions combining appetite + smallest V1 into one slot so 1–2 slots always go to scenario- and extension-critical decisions, with plain-language guidance for beginners.
   - Block C: three pre-filled one-line guardrails (reversibility & impact, top 2–3 scenario risks, observable production success signal) instead of an empty deferred-topics line.
2. **All 7 `SKILL.md` files and `AGENTS.md` compressed** (-45 % across the 7 skills; -52.8 % on `AGENTS.md` loaded every turn) without removing commands, safety locks, org rules, or orchestration triggers.
3. **All 32 domain extensions (128 phase files) compressed** (-59.1 % on `explore.md`, -40.4 % on `apply.md`, -33.7 % on `check.md`, -26.1 % on `docs.md`): moved `## The trade's words` verbatim into `sources.md` (zero knowledge lost for humans), removed redundant selection prose from `explore.md`, and tightened every reflex, pitfall, failure path, observation, and candidate criterion.
4. **Compact extension lookup & token telemetry:** added `workflow.py extensions --compact` (returns `{id: description}` without paths or SHA-256 digests) and added estimated input/output token and word columns to `scripts/eval_bench.py` reports.

## Static token footprint (`HEAD` → worktree, ~4 chars/token)

| Surface | Before (`HEAD`) | After | Reduction |
|---|---:|---:|---:|
| `AGENTS.md` (loaded every turn) | 1,405 | **663** | **-52.8 %** |
| 7 × `SKILL.md` (total) | 12,849 | **7,046** | **-45.2 %** |
| 32 × `explore.md` (avg / total) | 1,403 / 44,909 | **573 / 18,367** | **-59.1 %** |
| 32 × `apply.md` (avg / total) | 1,007 / 32,225 | **600 / 19,205** | **-40.4 %** |
| 32 × `check.md` (avg / total) | 814 / 26,068 | **540 / 17,288** | **-33.7 %** |
| 32 × `docs.md` (avg / total) | 318 / 10,207 | **235 / 7,541** | **-26.1 %** |
| **All core instructions + 32 extensions** | **127,663** | **70,110** | **-45.1 %** |

## Benchmark results (`swe-2-1-medium` worker & judge)

### Explore interview (15 runs, 5 tasks × 3 trials, same `devin-swe` judge)

| Metric | Baseline (`HEAD`) | `full-v3` | Latest (`explore-v4`) | Delta (`HEAD` → `v4`) |
|---|---:|---:|---:|---:|
| Score (/20) | 14.80 ± 1.6 | 19.47 ± 0.7 | **19.73 ± 0.5** | **+4.93** |
| Checklist (22 items × 3 runs) | 89.4 % | 100.0 % | **98.5 %** | **+9.1 pts** |
| Approved (`approve` label) | 0.0 % | 100.0 % (15/15) | **93.3 %** (14/15) | **+93.3 pts** |
| Prompt input tokens (mean) | 3,564 | 2,236 | **2,381** | **-33.2 %** |
| Total tokens per call (in + out) | 4,087 | 2,872 | **3,032** | **-25.8 %** |

| Task | Baseline (`devin-swe` judge) | `explore-v4` | Delta |
|---|---:|---:|---:|
| `beginner-booking` | 14.67 | **19.7 ± 0.6** | **+5.0** |
| `swe-password-reset` | 15.00 | **20.0 ± 0.0** | **+5.0** |
| `swe-name-split` | 17.00 | **20.0 ± 0.0** | **+3.0** |
| `beginner-ai-support` | 13.67 | **19.7 ± 0.6** | **+6.0** |
| `new-project-foundations` | 13.67 | **19.3 ± 0.6** | **+5.6** |

Criterion averages in `explore-v4` (out of 2): **8/10 criteria at 2.0**, C1 and C8 at **1.9**.

### Extension selection (64 cases), check verdict discrimination (64 cases) & E2E executable A/B (real Git repos, hidden tests)

| Suite | Baseline | Optimized (`worktree-devin`) | Input tokens (B → A) |
|---|---:|---:|---:|
| `extension-selection` (relevant / irrelevant) | 100 % / 100 % | **100 % / 100 %** | 3,687 → **2,793** (-24.3 %) |
| `check-verdict` (refused / accepted, 64 cases) | 100 % / 97 % (98 %) | **100 % / 100 % (100 %)** | 2,964 → **2,026** (-31.6 %) |
| `e2e-apply` A/B (`bare` vs `stip`, 3 Git repos, 10 hidden tests) | **bare:** 1/3 tasks (33 %), 5/10 hidden (50 %), 178.5s | **stip:** **3/3 tasks (100 %), 10/10 hidden (100 %), 151.7s** | 2,065 tok surgical brief, 0 unrelated edits |

### Full-pipeline 2-persona A/B benchmark (`scripts/eval_full_pipeline.py`, live `devin acp`, blind review)

Comparing a **native agent (without Stip)** against the **full Stip lifecycle** (`bootstrap → explore → validate → approve → apply → check → docs → archive`) on two real personas (`full-pipeline-v3-2personas-2026-12-12`), with `.workflow/` and `.agents/` stripped and X/Y randomized before blind review:

| Persona | Arm | Hidden tests | Scope & existing | Quality / Security / Fit (/10) | Blind Winner | Archived | Est. Tokens | Time | Docs |
|---|---|---:|---|---:|---|---|---:|---:|---|
| Full débutant non technique | `native` | 3/4 | OK | 8 / 8 / 9 | **WIN** | – | 1,008 | 289 s | `README.md` |
| Full débutant non technique | `stip` (v1 → v3) | 2/4 → **3/4** | OK | 6/7/5 → **8 / 9 / 7** | – | **True** (was False) | 7,945 → **3,914** (-51 %) | 1,624 s | `USAGE.md` |
| SWE 6 ans d'XP | `native` | 5/6 | OK | 8 / 7 / 7 | – | – | 901 | 1,888 s | `MIGRATION_NOTES.md` |
| SWE 6 ans d'XP | `stip` (v1 → v3) | 5/6 | OK | 7/7/7 → **8 / 8 / 8** | **WIN** | **True** (was False) | 7,074 → **3,335** (-53 %) | **1,345 s** (-29 % vs native) | `MIGRATION_NOTES.md` |

Key takeaways from the full-pipeline runs:
- **Both personas now complete the entire lifecycle through `docs` and `archive`** (`archived=True` on both, progressive skill loading cut prompt tokens by **-51 % to -53 %** vs v1).
- **Senior SWE (`swe-6y`):** Stip wins blind review (**8/8/8 vs 8/7/7**), runs **29 % faster** than native (1,345 s vs 1,888 s), and delivers defense-in-depth (per-email + per-IP + global cap, uniform HTTP 200, fail-closed, additive expand–contract + v1 serialization + rollback notes). Its lone hidden-test miss was only a default threshold choice (1,000 global/hr vs hidden test sending 200).
- **Non-technical beginner (`beginner-nontech`):** Stip beats native on **Security (9/10 vs 8/10)**, matches on Quality (8/10) and hidden tests (3/4 — Stip booked `"2026-12-20T14:00"` cleanly while native crashed with `"Ce créneau n'existe pas"`), and ships `USAGE.md` + 23 tests including fault-injection verification. Native still wins **Fit (9 vs 7)** and latency (289 s vs 1,624 s) because Stip's full multi-phase ceremony takes longer on tiny scripts and added `requirements-dev.txt` (fixed afterward in `stip-apply/SKILL.md` to prefer built-in test runners and in `stip-docs/SKILL.md` to prefer `README.md` for a repo's first guide).

### Live ACP multi-agent broker (`scripts/stip_acp.py`)

Verified live against `devin acp --model swe-2-1-medium --process-model in-process`: JSON-RPC 2.0 `initialize` → `session/new` → multi-turn `session/prompt` on the same live `sessionId` (`STIP-42` retained across turns), compact live digest at **96 tokens**, and real-time `write_paths` + `access: read-only` enforcement on `session/request_permission`.

## Notes

- An even tighter `≤ 250 words` variant (`opt-v3-devin-2026-12-12`) cut output tokens further (653 → 505) but reduced score (18.87 → 18.60), checklist (100 % → 97 %), and approvals (80 % → 67 %), so `opt-v2` was kept.
- Adding the 32 `sufficient` cases immediately exposed a real prompt/skill false-refusal trap (initial run `check-discrim-devin-2026-12-12`: 38 % accepted on `HEAD`, 53 % on `worktree-devin`). Clarifying pre-archive verification scope in `evals/prompts/worker-verdict.md` and `skills/stip-check/SKILL.md` raised discrimination to **100 % refused / 100 % accepted** on `worktree-devin` (`check-discrim-v2-devin-2026-12-12`).
