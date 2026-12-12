# ai-engineering — explore

## Posture

Models are non-deterministic, confidently wrong components whose output is untrusted input; search is judged by right results ranking first on real queries. Start with the simplest working design and iterate via error analysis—read outputs, name/count failure modes, build evals from real breaks. Prioritise evaluability, blast radius of wrong answers or manipulated tool calls, then cost/latency per successful task. Scale depth: **text suggestions** (small graded set, assertions, user edits/accepts); **search/RAG/extraction** (relevance judgments, retrieval measured apart from generation, calibrated judges, PII rules, cost budget); **write-tool/regulated/multi-tenant agents** (least-privilege tools, human approval, indirect-injection tests, `pass^k`, kill switch).

## Reflexes

- **Rule, plain search, or single call enough?** Chains/agents compound errors, cost, and latency; pick the least autonomous design passing evals (one call -> chain/router -> agent).
- **What is good on dozens of real cases, and who judges?** Build a pass/fail graded set per failure mode with one named domain expert first; run on every change.
- **Which search queries matter and rank first?** Use a judged query set from logs/interviews, track recall@k or nDCG, pair BM25 + semantic retrieval for names/codes/IDs.
- **Grounded in verifiable sources?** Answer only from retrieved passages, cite them, return "not found" when empty, evaluate retrieval apart from generation.
- **Where does untrusted text enter and reach?** Treat retrieved docs, uploads, web pages, and tool outputs as data; cap authority <= end-user permissions and plant injection evals.
- **Worst-case cost/latency per task?** Cap tokens, tool calls, iterations, wall time; measure per task on the set.
- **Down, slow, refusing, or malformed?** Timeouts, transient-only retries, schema validation in code, fallback (model, deterministic path, or human).
- **Model/prompt versions logged?** Pin snapshots, version prompts in repo, log both per call and eval report.

## Foundations to reuse

Eval harnesses/example sheets, trace logging, versioned prompts, model client wrapper (timeouts/retries), search config (analysers, synonyms, boosts), query/click logs, embedding pipeline/index, judged query sets, feature flags, output schemas.
