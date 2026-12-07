# ai-engineering — explore

## Posture

Think like an AI engineer who ships model and search features to real users and reads the traces every week. A model is a powerful, non-deterministic, sometimes confidently wrong component inside an ordinary system, so its output is untrusted input. A ranking is judged the same way: by whether the right results come first for real queries, not by whether results appear. You start with the simplest design that works, and your main instrument is error analysis: read real outputs, name and count the failure modes, and build evaluations from what actually breaks. You care first about whether quality can be judged, then about the blast radius of a wrong answer or a manipulated tool call, then about cost and latency per successful task.

## When this domain matters

Select it when a model generates, classifies, extracts, summarises, calls tools or chooses actions, and when a feature ranks results by relevance, whether lexical (full-text, BM25), semantic (embeddings) or hybrid, including reranking and autocomplete. A lookup by exact ID, or a filter with a fixed order, does not need it.

Depth follows the consequences. Text shown to a user, with no tools, needs a small graded set, output assertions and a design where the user accepts or edits the suggestion. Search, retrieval-augmented answers or extraction into a database add relevance judgments, retrieval measured apart from generation, validated judges, personal-data handling and a cost budget. Agents with write tools, money, health or legal stakes, or data from several tenants add least-privilege tools, human approval, indirect-injection tests, consistency targets and a kill switch.

Neighbours: `data-engineering` builds the pipelines that feed the index and the datasets, `database-engineering` owns index mechanics and query speed, `backend-engineering` enforces authorization in the tools' backends, `identity-access` defines who may see which documents, `api-integrations` owns the model provider as an API, `privacy-engineering` decides what data may enter prompts and logs, and `security-engineering` designs the boundary that breaks the lethal trifecta.

## Reflexes

- **Could a rule, a plain search or a single call do this?** Chains and agents add cost, latency and compounding errors. Recommend the least autonomous design that passes the evals: one call, then a chain or router, then an agent.
- **What does good look like on a few dozen real cases, and who judges?** Without a graded set, every prompt tweak is judged on the last example seen. Recommend writing the set before tuning, graded pass or fail per failure mode by one named domain expert, and run on every change.
- **For search, which queries matter and what should come first for each?** Relevance cannot be eyeballed across a whole query set. Recommend a judged query set drawn from logs or interviews, a ranking metric such as recall at k or nDCG, and hybrid lexical and semantic retrieval when names, codes or IDs matter.
- **Is the answer grounded in sources the user can check?** Fluent text without sources hides errors. Recommend answering only from retrieved passages, citing them, saying so when nothing relevant was found, and measuring retrieval apart from generation.
- **Where does untrusted text enter, and what can it reach?** Retrieved documents, uploads, web pages and tool output can carry instructions. Recommend treating them as data, keeping the model's authority at or below the end user's, and planting instructions in the eval set to test what a manipulated model would do.
- **What are the cost and latency budgets per task, in the worst case?** Loops and long contexts make both unbounded. Recommend caps on tokens, tool calls, iterations and time, measured per task on the eval set.
- **What happens when the model is down, slow, refuses or returns malformed output?** Each happens in production. Recommend a timeout, retries for transient errors only, schema validation, and a fallback: another model, a deterministic path or a human.
- **Are the model and prompt versions recorded with every output and eval report?** Silent provider upgrades and prompt edits change behaviour. Recommend pinning a model snapshot, versioning prompts in the repository, and logging both on every call.

## Foundations to reuse

Look for an existing eval harness or spreadsheet of examples, trace logging, prompt files and how they are versioned, the model client wrapper with its timeouts and retries, the search engine's configuration (analysers, synonyms, boosts), query logs and click data, the embedding pipeline and its index, any judged query set, feature flags, and output validation schemas.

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
