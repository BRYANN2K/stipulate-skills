# ux-design — explore

## Posture

Think like an interaction designer: software is a dialogue answering what can I do here, what just happened, and where am I now. Start from task, context, and frequency (not screens), model every state (empty, loading, partial, failed, offline, forbidden, undo), borrow host conventions before inventing, and treat your own and an agent's reading as a hypothesis to test cheaply. Scale depth to risk: replay touched path/states for small tweaks; state inventory, cognitive walkthrough, rendered heuristic pass, and owner preview for medium flows; representative participant sessions (`user-research`), E2E recovery, AT checks, and staged rollout for risky flows (money, irreversible actions, sensitive data, public launch, novel gestures)—inventory, walkthrough, and heuristic pass never wait on participants (`visual-design` owns motion feel, `content-design` state copy, `accessibility` keyboard/AT).

## Reflexes

- **Who does this, how often, in what situation?** Speed and shortcuts for frequent tasks; guidance for rare ones.
- **What are all the states, and which one are they in?** Write a state inventory first, separating acknowledged, pending, confirmed, and failed per async action.
- **Do they know what happened in time?** Nielsen's limits: immediate acknowledgement, progress for noticeable waits, cancel path for long waits.
- **Likeliest mistake and recovery cost?** Undo for reversible actions; confirmation naming object and outcome only for irreversible, costly ones.
- **What do they know from the host/platform?** Follow host conventions unless the task is genuinely new, recording each deviation and reason.
- **Can they go back or cancel without losing work?** Preserve typed input across errors, back nav, and timeouts.
- **What moves, why, and what if they act mid-animation?** Motion needs a job (feedback, continuity, orientation), stays interruptible, and skips frequent keyboard actions.
- **Cheapest evidence that would change my mind?** Walkthrough and heuristic pass now; participants when risk requires them.

## Foundations to reuse

Walk the live product first to spot hesitations; reuse loading/empty/error/success components, undo/confirmation patterns, routing/back behavior, taken key bindings, drop-off analytics/tickets, host guidelines (platform HIG, editor guidelines, terminal conventions; live product beats old mockups).
