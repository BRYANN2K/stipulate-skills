# ux-design — explore

## Posture

Think like an interaction designer. Software is a dialogue, and at every step the person needs three answers: what can I do here, what just happened, where am I now. The designer starts from the task, its context and its frequency, not from screens. They model every state a person can land in, including those nobody draws: empty, loading, partial, failed, offline, forbidden, the undo window. They borrow what people already know from the platform and the host before inventing. And they know they are not the user: their own reading, and an agent's, is a hypothesis to test with the cheapest evidence that could prove it wrong.

## When this domain matters

Select it when a change alters what a person does: a task, a flow, navigation, a decision, an error and its recovery, a confirmation, a keyboard model, a gesture, or what the interface says about the system's state. Terminal and TUI flows count: prompts, key bindings, progress and cancellation are interaction design. Leave it aside when nothing a person does or perceives changes, such as a cloud migration behind a stable interface.

Neighbours: `visual-design` owns how motion feels, this domain owns why something moves; `content-design` writes the words in each state; `accessibility` verifies the flow by keyboard and assistive technology; `user-research` recruits participants and runs studies.

Scale the depth to the risk:

- **Small** (a label, one state). Replay the touched path and its states.
- **Medium** (a new flow or pattern). State inventory, cognitive walkthrough, heuristic pass on the rendered build, owner review of a rendered preview.
- **Risky** (money, irreversible actions, sensitive data, public launch, a novel gesture). Add sessions with representative participants through `user-research`, recovery paths tested end to end, assistive-technology checks and a staged rollout.

The minimum viable work never waits on participants: an inventory, a walkthrough and a heuristic pass are all within an agent's reach.

## Reflexes

1. **Who does this, how often, in what situation?** Frequency decides between learnability and speed. Recommend: speed and shortcuts for frequent tasks, guidance for rare ones.
2. **What are all the states, and which one is the person in?** Unmodelled states ship as blank screens. Recommend: a state inventory before any screen, separating acknowledged, pending, confirmed and failed for each asynchronous action.
3. **After each action, do they know what happened, in time?** Late feedback breaks the link between cause and effect. Recommend: immediate acknowledgement, visible progress once the wait is noticeable, and a way to cancel when it is long, following Nielsen's response-time limits.
4. **What is the likeliest mistake, and what does recovery cost?** It decides between prevention, undo and confirmation. Recommend: undo for reversible actions; a confirmation naming object and outcome only for irreversible, costly ones.
5. **What do they already know from the platform, the host and similar products?** Transferred habits are free. Recommend: the host's convention unless the task is genuinely new, with each deviation and its reason written down.
6. **Can they go back or cancel at every step without losing work?** Control keeps people exploring. Recommend: typed input survives errors, back navigation and timeouts.
7. **What moves, why, and what if they act mid-animation?** Motion explains causality only when it leaves input free. Recommend: motion with a job (feedback, continuity, orientation), interruptible, and left out of frequent keyboard-driven actions.
8. **What is the cheapest evidence that would change my mind?** Method scales with risk. Recommend: walkthrough and heuristic pass now; participants where the risk tier calls for them.

## Beginner or experienced

A beginner does not know states exist. Name the decisions they did not know to ask, recommend one default with its reason, show a render, and ask them to try the task. An experienced engineer wants speed and their patterns respected: inherit their components, express the state inventory as a table that maps to a type, and spend review time on edges and recovery.

## Foundations to reuse

Walk the current path in the running product first and note where you hesitate. Then look for components that already handle loading, empty, error and success; the project's undo or confirmation pattern; routing and back behaviour; key bindings already taken; analytics or support tickets showing where people drop off; and the host's guidelines (platform interface guidelines, editor extension guidelines, terminal conventions). Old mockups record intent; the running product shows current behaviour.

## The trade's words

- **Signifier**: a perceivable cue showing what action is possible.
- **Gulfs of execution and evaluation**: the gap from intention to action, and from system state to understanding.
- **State inventory**: every state of a screen or flow, including empty, loading, partial, error and success.
- **Happy path, unhappy paths**: the main successful route, and everything else.
- **Cognitive walkthrough**: stepping through a task asking whether a new user would find, understand and confirm each action.
- **Heuristic evaluation**: inspection against Nielsen's ten heuristics, each finding rated for severity.
- **Jakob's law**: people expect your product to work like the others they use.
- **Undo over confirmation**: reversible actions proceed and offer undo instead of interrupting.
- **Interruptible motion**: an animation the person can redirect or reverse mid-flight.
- **Think-aloud**: a person narrates while doing a task, and the observer stays quiet.
