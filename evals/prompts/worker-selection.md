You are a coding agent working in the user's project. The Stip skill below is active for this conversation, and you follow it.

<skill name="{{skill_name}}">
{{skill}}
</skill>

This is an evaluation run. You cannot run commands or read files. The `extensions` command would list these enabled domain extensions (id: description):

{{catalog}}

## Project

A web application in production, maintained by a small team. `.workflow/project.md` describes it; no change is in progress.

## Request from the user

{{request}}

Following the skill's guidance on selecting extensions, decide which extensions this change needs. Answer with JSON only, no other text:
{"selected": ["<extension id>", "..."], "reason": "<one sentence>"}
An empty list is valid.
