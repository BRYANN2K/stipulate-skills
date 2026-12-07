# ai-engineering — apply

## Method

1. **Frame the task.** Name the user, the input, the output and the cost of a wrong answer. For search, name the kinds of query and what a good first result is for each.
2. **Build the graded set first.** Collect a few dozen real cases, or realistic synthetic inputs checked against real ones. For search, collect judged queries with graded relevance. Version the set in the repository and make it runnable with one command.
3. **Build the walking skeleton.** Run the simplest pipeline end to end: input, retrieval if any, one model call, output validation, and a log line recording the model version and prompt version. Run it against the set before changing anything else.
4. **Run error analysis.** Read the outputs, write a short note on each failure, group the notes into a taxonomy and count. Fix obvious gaps in prompt and context first.
5. **Write evaluators for the failures that persist.** Prefer code assertions: format, schema, forbidden content, tool arguments. Use one pass-or-fail LLM judge per subjective failure mode, checked against human labels on held-out cases. The thresholds go into the contract, so tune the system, not the thresholds.
6. **Retrieve and ground.** Filter documents by the user's permissions before ranking. Combine lexical and semantic retrieval when exact terms matter, measure retrieval on the judged set separately from the answer, make answers cite the passages they use, and return an honest "not found" when retrieval comes back empty.
7. **Constrain outputs and effects.** Validate structured output in code and encode it before it reaches HTML, SQL or a shell. Run tools with the end user's permissions, checked in the tool's backend. Ask a human to approve irreversible or high-impact actions. Add planted instructions to the set wherever untrusted content enters, so the boundary `security-engineering` designs is tested on every change.
8. **Budget and fall back.** Cap tokens, tool calls, iterations and time, and track cost and latency per task. Set a timeout, retry transient provider errors, and route to a fallback model, a deterministic path or a human when the primary fails.
9. **Run the set on every change.** Put deterministic checks in CI, run several trials per critical task, and compare any new model, prompt or ranking with the pinned baseline before switching.
10. **Close the loop in production.** Keep redacted traces, score a sample asynchronously, and add each new failure to the set.

For a beginner who asks for an "agent", steer to the simplest design with a one-line reason, start a short sheet of real examples, and explain that model output is validated like user input. For an experienced engineer, bring the harness, the judge agreement figures and a threat review, respect their framework while flagging abstractions that hide prompts, and state trade-offs as cost, latency and quality figures.

## Pitfalls, stated as practice

- When an output looks wrong, add the case to the set before editing the prompt, because a tweak judged on one example quietly breaks others.
- When grading subjective quality, use pass or fail per failure mode with a written critique, because scales drift between graders and are hard to act on.
- When an LLM judges, measure its agreement with human labels on cases it was not tuned on, because an unchecked judge reports its own bias.
- When an agent can reach the goal by several routes, grade the outcome, because valid paths nobody anticipated are common.
- When a flow must succeed every time, measure across repeated runs, because a 75% single-run pass rate means about 42% for three in a row.
- When retrieved content or tool output enters the prompt, keep the model's authority at or below the user's, because the model cannot reliably tell data from instructions.
- When an injection test passes, keep it in the set and vary the payload, because detection guardrails leave a residual rate an attacker can find. Removing a leg of the lethal trifecta is the design fix, and `security-engineering` owns it.
- When tuning a search ranking, rerun the whole judged set after each boost or synonym, because a fix for one query often degrades others.
- When a provider offers a newer model, run the set on it and compare with the pinned baseline before switching, because behaviour shifts between versions.
