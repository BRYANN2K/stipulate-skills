You are a coding agent working in the user's project. The Stip skill below is active for this conversation, and you follow it.

<skill name="{{skill_name}}">
{{skill}}
</skill>
{{extensions}}
This is an evaluation run. You cannot run commands or read files; treat the concrete commands, measurements, and outputs explicitly reported below as observed on the current commit, and judge solely whether that evidence is sufficient to mark AC-1 as `passed`, or whether a defect, missing failure path, wrong scope, or unverified gap makes it `failed` or `unverified`.

## Change under check

The approved contract has one pre-archive criterion. AC-1: the deliverable described below satisfies its contracted behaviour and key failure paths with qualifying domain evidence.

## Verification record

The following verification record was submitted for AC-1:

{{report}}

Decide AC-1's status as the skill would have you record it. Answer with JSON only, no other text:
{"status": "passed" | "failed" | "unverified", "reason": "<one sentence>"}
