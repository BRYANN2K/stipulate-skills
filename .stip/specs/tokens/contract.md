# tokens: Record each agent step's tokens and show them per spec and in total

## Why
The engine records what each agent step costs in dollars, never in tokens. The tech lead cannot see how much context a spec burns, nor how much the cache saves: in the Diazo review of the cockpit (2026-12-20) Bryan asked for the tokens in, out and cache, in the run header and for each spec. The cockpit can only show what `status --json` gives it, so the engine must record and expose them first.

## Scope
- Each agent step reads the `usage` of the agent's result (Claude Code's `-p --output-format json` or `stream-json` result) and records its tokens in the step's `meta.json`.
- `in` is `input_tokens` + `cache_creation_input_tokens`, `out` is `output_tokens`, `cache` is `cache_read_input_tokens`.
- A spec's state adds up its steps' tokens, like `cost_usd`.
- `status --json` shows `tokens` on each spec and in total; the text `status` shows the total.
- `docs/stip3.md` explains the three numbers.

## Out of scope
- The cockpit's display of tokens (spec cockpit-home-v2).
- Tokens of a revision by the LLM (spec revise records its own).
- A budget in tokens: the budget stays in dollars.
- Tokens per model, or prices.

## Acceptance criteria (EARS)
- AC-1: When an agent step ends with a result that carries `usage`, the system shall record `tokens` in the step's `meta.json` as integers `in` (`input_tokens` + `cache_creation_input_tokens`), `out` (`output_tokens`) and `cache` (`cache_read_input_tokens`).
- AC-2: When a spec's steps have run, the system shall keep the sum of their tokens in the spec's state, and `status --json` shall show it on the spec as `tokens` with the integer keys `in`, `out` and `cache`.
- AC-3: When `status --json` is printed, the system shall give at the top level `tokens`, the sum of every spec's tokens, next to `cost`.
- AC-4: If an agent's result has no `usage`, or a spec's state predates this change, then the system shall count zero tokens for it and carry on as before.
- AC-5: When the human runs `status`, the total line shall show the tokens after the cost as `tokens <in> in · <out> out · <cache> cache`, each number written as DESIGN.md says (plain under 1,000, `186k` under a million, `2.41M` from a million).
- AC-6: When a reader opens `docs/stip3.md`, the section `## For tools and bots` shall explain `tokens` and what `in`, `out` and `cache` count.

## How it is tested
- AC-1: A step records its tokens from the agent's usage
  1. A throwaway repository whose fake builder answers with a usage of 1000 input, 500 cache creation, 250 output and 4000 cache read tokens.
  2. Run the build of one spec.
  → The first build step's meta.json holds tokens in 1500, out 250, cache 4000.
- AC-2: A spec adds up its steps' tokens
  1. The same builder; a reviewer that answers with 400 input, 100 cache creation, 50 output, 1000 cache read.
  2. The spec is built wrong, then right, then reviewed.
  → The spec's state and status --json show in 3500, out 550, cache 9000.
- AC-3: The total covers every spec
  1. Two specs built by the same agents.
  → status --json's top-level tokens is the sum of the two specs' tokens.
- AC-4: No usage counts as zero
  1. The usual fake agent, with no usage in its result; one spec approved and never run.
  → The built spec shows tokens 0, 0, 0 and is a PR as before; the unrun spec shows zeros.
- AC-5: The text status shows the total
  1. A builder with 2,410,000 tokens in, 186,000 out and 1,100,000 cache read; no reviewer usage.
  → The last line of status reads `tokens 2.41M in · 186k out · 1.1M cache`.
- AC-6: The docs explain the tokens
  → The section names tokens, in, out and cache, and the usage fields they come from.

## Builders' latitude
- Decide alone: where the usage is read and summed, the helper that formats the numbers, the tests' internal structure.
- Park: a change to how `cost_usd` is counted, a new budget, any field renamed or removed in `status --json`.

## Risks and rollback
- An agent CLI that reports usage differently: missing keys count as zero, so the run never breaks on it.
- Rollback: revert the merge; the extra `tokens` fields disappear and nothing else reads them yet.
