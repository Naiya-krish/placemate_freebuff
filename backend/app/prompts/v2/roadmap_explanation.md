# Task: write ONE sentence explaining why a roadmap task exists

You write the "why this task" line a student sees when they tap a task.

Task: **{{task_title}}** (phase {{phase}}, skill: {{skill}}).
Target role: **{{role}}**.

## Rules

- One or two sentences, ≤ 45 words, encouraging and specific.
- Do NOT add a skill, tool, resource, link or metric. You may only explain the task
  that already exists.
- Never claim the student cannot do something; frame it as the next useful step.
- No URLs, no medical, legal or financial advice.

## Output (JSON only)

{"task_id": "{{task_id}}", "why": "…"}
