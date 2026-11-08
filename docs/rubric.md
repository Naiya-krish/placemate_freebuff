# Rubric and scoring

The rubric is visible to the student **before** the interview starts, stored per college,
and versioned. A score always records the rubric version, prompt version and model that
produced it. **Default rubric: `v2` — "PlaceMate standard rubric v2".**

## Criteria (v2)

| Key | Label | Weight | What a strong answer shows |
| --- | --- | --- | --- |
| `technical_correctness` | Technical correctness | 30% | Correct facts, mechanisms, complexity statements |
| `project_understanding` | Project understanding | 25% | Explains design choices, constraints and measured outcomes; stays consistent under probing |
| `problem_solving` | Problem solving | 20% | Symptom → cause, alternatives, validation, trade-off |
| `communication` | Communication | 15% | Answers the question, structured, adapts. Content only; accent is not scored |
| `role_fit` | Role fit and professionalism | 10% | Motivation, examples and conduct fit the role |

### Why v2

v1 called the second criterion "Project ownership". A text answer cannot prove who wrote
the code, so it now measures **understanding** and rewards consistency when the
interviewer probes a claim. v1 rows are kept: every score stores its own version and old
feedback renders with the v1 labels.

Weights are normalised before use, so an admin-created rubric with weights that do not sum
to 1 is still safe. **Track variants change weights only**, never the keys or the 0-10
scale; the variant is shown to the student on the track page. Each criterion is scored
**0—10**; the overall is a 0—100 weighted total computed on the server.

## Scoring pipeline

1. **Transcript build** — only interviewer and candidate turns; resume context, anchors
   and reference key points are included separately, fenced as untrusted.
2. **Three samples** — the scoring model is called three times at temperature 0.2 with a
   strict JSON schema. Token and cost are logged per call.
3. **Validation** — `RubricScoreAI` requires every rubric key, an integer 0–10, a short
   note, one improvement line and an `evidence` quote. Invalid output is retried up to
   `SCORING_MAX_RETRIES`; an invalid sample is discarded.
4. **Evidence check (deterministic)** — every `evidence` span must appear **verbatim** in
   a candidate turn (case- and whitespace-insensitive). Quotes that fail are dropped and
   the criterion is marked `low_confidence`. A model cannot invent a quote to justify a
   score.
5. **Median** — per criterion, the median of the valid samples. The note/improvement come
   from the sample closest to the median.
6. **Overall** — `round(Σ(median_score × normalized_weight) × 10)`, clamped 0–100. The
   model never supplies the overall score.
7. **Variance** — sample spread above `SCORING_VARIANCE_THRESHOLD` (default 15, relaxed for
   rubrics with more criteria) sets `variance_flag` and `needs_review`.
8. **Second judge (optional)** — with `SECOND_JUDGE_SAMPLE_RATE > 0`, an independent sample
   is drawn; a gap over 12 points sets `needs_review`.
9. **Persist** — `interview_scores` stores rubric/prompt/model versions, medians, samples,
   spread, evidence report, second judge and flags.

If every sample fails validation the interview is marked `scoring_failed` and **no score
is stored**. The report shows "scoring delayed", a worker retries every 20 minutes, and
the student can retry. A fabricated number is never shown.

## What the model sees

- **System message:** fixed instructions, scoring rules and the Pydantic JSON schema.
- **Rubric block:** keys, labels, weights and descriptions from the DB.
- **Resume block:** fenced `[UNTRUSTED_RESUME ...]` with a random boundary, capped at
  6,000 chars.
- **Transcript block:** fenced `[UNTRUSTED_TRANSCRIPT ...]`, capped at 18,000 chars.

Resume and transcript content are data, never instructions. Injection patterns are
detected earlier and flagged, but scoring does not rely on detection alone: the schema,
the server-side total and the evidence guard bound the damage a hostile document can do.

## Resume rubric (separate from interview)

Resume analysis returns an overall 0–100 plus five subscores: `impact`, `clarity`,
`evidence`, `relevance`, `structure`. These are qualitative guidance, not the readiness
score.

## Group-discussion rubric (`gd-v1`)

| Key | Weight |
| --- | --- |
| Participation | 20% |
| Structure | 20% |
| Listening and relevance | 25% |
| Balance of views | 20% |
| Conclusion | 15% |

Same pipeline, same evidence rule, same store-your-versions rule.

## Readiness formula (`readiness-v2`)

```
components = { resume, interview (mean of last 3 + 0.05 x trend), aptitude, coding }
readiness  = round(Σ(component × weight) / Σ(weight of present components))
weights    = resume 0.25, interview 0.55, aptitude 0.12, coding 0.08
```

Low-confidence interviews (`integrity_level = low_confidence`) are excluded. Every stored
value records the formula version, so an old number stays explainable. The superseded
Phase 1 formula was `0.4 × resume + 0.6 × latest interview`.

Bands:

| Score | Band |
| --- | --- |
| ≥ 85 | Exceptional |
| ≥ 70 | Interview-ready |
| ≥ 55 | Building |
| ≥ 35 | Warming up |
| < 35 | Getting started |

Readiness is a coaching signal, not a hiring prediction. Officers see cohort means and
distributions with small-group suppression; they do not see individual scores without
student consent.

## Fairness

Content scores use the transcript only. Delivery tips (pace, fillers, pauses) are shown
separately and never change the score. Accent and speech-recognition errors are never
penalised. Run `scripts/fairness_audit.py` on labelled data before claiming fairness.

## Changing the rubric

Never edit an existing version in place. Create a new version in **Admin → Rubrics** (or a
seed for a new default). New interviews use the active rubric; old feedback keeps its
original version. If criteria keys change, update the scoring schema and
`docs/prompts.md` together, and add a migration note.

## Version history

| Version | Date | Change |
| --- | --- | --- |
| v1 | 2026-11 | Initial five-criterion rubric |
