# ADR-020 — Per-question coaching lives in its own table, behind a quote rule

**Date:** 2026-11-29 · **Status:** Accepted · **Slice:** B4

## Context

B4 adds a grade for each answered question, so feedback stops being a single number. Three
constraints shaped the design.

1. **The scored result must not move.** `interviews.overall_score` feeds
   `services/readiness.py` and the officer aggregate. `docs/ROADMAP.md` states the acceptance
   criterion plainly: readiness values must be unchanged by this feature.
2. **Evidence must be checkable.** The whole-interview scorer already refuses to trust a
   model's `evidence` unless it appears verbatim in a candidate turn. Per-question feedback
   makes a much stronger claim — "your answer lost points *here*" — so an invented quote
   would be actively misleading.
3. **A live room found something the tests did not.** With the first implementation, three
   criteria in one row quoted the same sentence and carried the same note. It looked like
   three findings and was one. Every unit test passed; the defect was only visible on screen.

## Decision

**1. A separate table, `interview_question_scores`.** Not a JSON column on `interviews`, not a
column on `interview_scores`. Readiness and the officer aggregate read `overall_score` and
nothing else, so results in another table cannot reach them unless a future query explicitly
joins it. "Coaching only" is therefore a property of the schema, and the invariance test
proves it on values rather than on the absence of an exception.

**2. A quote or no score.** Every kept criterion must carry a span that appears verbatim in
that specific answer, checked with the scorer's own `normalise_for_match`. A criterion whose
quote is not found is dropped, not repaired. A key outside the rubric is ignored rather than
inventing a criterion.

**3. Every criterion needs distinct evidence.** `question_scoring.dedupe_evidence` keeps the
first use of a span and drops any later criterion whose quote is the same span, or contained
in one already used. The prompt says the same thing, but the check is deterministic so a model
that ignores the instruction cannot reintroduce the defect. Returning **one** criterion is a
correct outcome; three criteria backed by one sentence is not.

**4. The pass runs after the score commits, and may not raise.** It is called from
`_coach_questions_safely` after `score_interview` has committed, on both completion paths. It
catches `AIOutputError`, `BudgetExceededError`, `LLMProviderError` and, as a last resort, any
exception — recording the affected answer as `failed`. Coaching is a bonus; it must never cost
a student a scored interview. (B4 found and fixed two ways it could: an assertion in the B3
follow-up path that crashed a scored interview, and an uncaught provider error.)

**5. Idempotent.** `answer_turn_id` is UNIQUE, so an answer has at most one evaluation and a
retry regenerates rather than duplicating.

**6. No new rubric.** Per-question criteria reuse the interview rubric's keys, and the
display score renormalises weights over the criteria actually graded, so an answer to a
database question is not punished for `role_fit`.

## Consequences

**Good**

- The invariance test can compare real values, because the two numbers live in different places.
- Evidence is checkable by the student: the quote is on screen, so a wrong claim about their
  answer is visible and falsifiable.
- A provider outage degrades coaching only, never the score.
- B4 fixed two latent crashes in the B3 interview path as a side effect.

**Bad**

- One cheap model call per answered question (≈10 per interview). Capped by the existing
  per-user budget, and the reason the flag ships **off**.
- Per-question scores carry `prompt_version` but not `rubric_version`, so they are not
  comparable across rubric versions. Recorded in `docs/BACKLOG.md`.
- The `bank` model-answer path is rarely taken in practice: interview turns are not attached
  to `QuestionBank` rows by default, so most model answers are `guidance`.

**Neutral**

- `docs/ROADMAP.md` proposed `v3/question_eval.md`; the file is `v3/question_coaching.md`.

## Alternatives considered

- **A JSON column on `interviews`.** Rejected: nothing stops an aggregate from summing it, and
  the "coaching only" guarantee would rest on reviewers remembering.
- **Scoring each answer with the full 3-sample rubric.** Rejected: cost, and it would invite
  averaging into the overall score — exactly the leak this ADR prevents.
- **Trusting the model's quotes.** Rejected: an invented quote is the one error a student
  cannot detect from the UI.
- **Letting several criteria share a sentence.** Rejected after seeing it live: it inflates the
  apparent number of findings and makes the grade arbitrary.
