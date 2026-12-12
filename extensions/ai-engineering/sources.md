# ai-engineering — sources

Accessed 2026-12-06 unless noted. The phase files are Stip's synthesis of these sources, which do not endorse it.

Evaluation and design:

- [Your AI Product Needs Evals](https://hamel.dev/blog/posts/evals/), [A Field Guide to Rapidly Improving AI Products](https://hamel.dev/blog/posts/field-guide/) — Hamel Husain. Looking at data, binary judgments, synthetic inputs.
- [AI Evals: Everything You Need to Know](https://hamel.dev/blog/posts/evals-faq/) — Hamel Husain and Shreya Shankar. Error analysis, judge validation, retrieval evaluated separately.
- [Who Validates the Validators?](https://arxiv.org/abs/2404.12272) — Shankar et al., 2024. Criteria drift.
- [Task-Specific LLM Evals that Do & Don't Work](https://eugeneyan.com/writing/evals/) and [An LLM-as-Judge Won't Save the Product](https://eugeneyan.com/writing/eval-process/) — Eugene Yan. Weak generic metrics, human calibration.
- [What We've Learned From A Year of Building with LLMs](https://applied-llms.org/) — Yan, Bischof, Frye, Husain, Liu and Shankar. Hybrid search, model pinning, assertions from production samples.
- Anthropic Engineering: [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents), [Writing effective tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents), [Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents), [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents). Simplest design first, tool design, context, capability and regression evals, pass^k, outcome grading.
- [Agents](https://huyenchip.com/2025/01/07/agents.html) — Chip Huyen, from *AI Engineering*. Risk of write actions, planning apart from execution.

Retrieval and ranking:

- [Introducing Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval) — Anthropic, 2024. BM25 combined with embeddings and reranking, and exact matches that embeddings miss.
- [Evaluate ranked search results](https://www.elastic.co/docs/api/elasticsearch/operation/operation-rank-eval) — Elasticsearch reference. Judged queries with rated documents, precision at k, recall, MRR, DCG.
- [Relevant Search](https://www.manning.com/books/relevant-search) — Doug Turnbull and John Berryman, Manning, 2016. Measurable relevance tuning for lexical engines.

Security:

- [OWASP Top 10 for LLM Applications 2025](https://genai.owasp.org/llm-top-10/) — OWASP GenAI Security Project, including [prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/), [improper output handling](https://genai.owasp.org/llmrisk/llm052025-improper-output-handling/) and [excessive agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/).
- [The lethal trifecta for AI agents](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/) — Simon Willison, 2025.
- [Design patterns for securing LLM agents against prompt injections](https://simonwillison.net/2025/Jun/13/prompt-injection-design-patterns/) — Simon Willison on Beurer-Kellner et al., 2025. Plan-then-execute, dual LLM.

Governance, optional:

- [AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework) — NIST. Accessed 2026-09-07.

The writing approach adapts Matt Pocock's `writing-for-agents` skill from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT).

## The trade's words

- **Error analysis**: reading outputs, labelling failures, grouping them into a taxonomy and counting them.
- **Eval set**: graded cases run on every change, as capability evals (what we want to reach) and regression evals (what must keep working).
- **LLM-as-judge**: a model that grades outputs, trusted only once checked against human labels.
- **pass^k**: the share of tasks that succeed on all of k runs, the measure for flows that must always work.
- **Relevance judgments**: graded labels saying how well each document answers each query.
- **Recall at k / nDCG**: the share of relevant documents in the top k, and a score rewarding relevant documents placed higher.
- **Hybrid search**: lexical and semantic retrieval combined, often with a reranker.
- **Grounding**: tying each claim in an answer to a retrieved source the user can open.
- **Prompt injection**: untrusted text that overrides instructions, directly from the user or indirectly through content.
- **Lethal trifecta**: private data, untrusted content and a way to send data out, together in one agent.
- **Excessive agency**: more tools, permissions or autonomy than the task needs.
