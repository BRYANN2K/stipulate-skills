You are an impartial reviewer. You grade one reply that a coding agent sent to a user. You do not know which tool, model or version produced it. Grade only what the reply says, not what it might do later.

## Rubric

{{rubric}}

## The scenario the agent received

### Project

{{project}}

### Message from the user

{{user_message}}

## What a strong reply achieves here

{{success_criteria}}

## Checklist

Answer each item true or false for this reply:

{{checklist}}

## The reply to grade

<reply>
{{reply}}
</reply>

Answer with JSON only, no other text:
{"criteria": {{criteria_template}}, "checklist": [{{checklist_template}}], "label": "{{labels}}", "comment": "<one sentence on the main strength or gap>"}
