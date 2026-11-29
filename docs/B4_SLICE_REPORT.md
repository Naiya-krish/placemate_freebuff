# B4 Slice Report — Per-question evaluation and "lost points" analytics

**Slice:** Phase B, B4 · **Flag:** `INTERVIEW_PER_QUESTION_SCORES` (default `false`) ·
**Schema:** `b4c7e2a91f03` · **Tests:** 24 backend (B4) + 516 backend total, 8 frontend (B4) + 53 total
**Verified:** 2026-11-29 · ruff / ruff format / mypy / tsc clean · live UI checked in dark, light and 390 px

> **Scope discipline.** B4 only. B5 (HR depth) and Phase C/D/E are untouched.
> The dashboard per-criterion trend line was in the roadmap for B4 and is **not** built;
> it is recorded in `docs/BACKLOG.md` rather than quietly dropped.

---

## 1. What B4 changes, in one paragraph

The feedback screen used to show one number for the whole interview. B4 adds a grade for
**each answered question**: what that answer earned, the **sentence from the answer** that
justifies it, what it missed, and what a stronger answer would contain. It is coaching, and
the design makes that structural rather than a promise: results live in their own table, so
they cannot reach the interview score, readiness or officer analytics unless a query
explicitly joins them.

---

## 2. Architecture — coaching beside the score, never inside it

| Layer | File | Nature |
| --- | --- | --- |
| Pairing | `question_scoring.pair_answers` | pure — answer to the question that prompted it |
| Proposal | `prompts/v3/question_coaching.md` + `QuestionEvaluationAI` | one cheap call per answer, closed shape |
| Evidence check | `question_scoring.evaluate_answer` | deterministic — verbatim quote or the criterion is dropped |
| Distinctness | `question_scoring.dedupe_evidence` | deterministic — one span per criterion |
| Wiring | `interview_service._coach_questions_safely` | after the score commits; may not raise |
| Storage | `interview_question_scores` | separate table (ADR-020) |
| Transport | `FeedbackOut.question_scores` | `is_coaching_only: true` on every item |
| UI | `components/interview/question-coaching.tsx` | accordion; quote per criterion; bank vs guidance |

**The prompt contract (`question_coaching:v3`, `cheap`, temperature 0.2).** Receives the
question, the answer, the confirmed project evidence, the rubric and any reference points.
Returns 1–4 criteria, each with a rubric `key`, a 0–10 `score`, a **verbatim** `quote` and a
`note`; plus `missed` (act-on phrases) and `model_answer`. It is told to score only the keys
the answer can address, to reproduce the candidate's words exactly, never to fix their
grammar inside a quote, and that returning **one** criterion is a correct answer.

**Two deterministic gates after the model speaks:**

1. **Verbatim.** A quote that does not appear in that answer (after the scorer's own
   normalisation) is dropped, not repaired.
2. **Distinct.** A criterion reusing a span already used — or a sub-span of one — is dropped.

The second gate exists because the first implementation passed every unit test and still
produced three criteria quoting the same sentence. The live room found it.

---

## 3. Files changed

**Backend**

| File | Change |
| --- | --- |
| `alembic/versions/b4c7e2a91f03_question_scores.py` | new — one additive table; `server_default` on every NOT NULL column; `answer_turn_id` UNIQUE |
| `app/models/interview.py` | `InterviewQuestionScore` |
| `app/schemas/ai.py` | `QuestionPointAI`, `QuestionEvaluationAI` |
| `app/schemas/interview.py` | `FeedbackOut.question_scores` |
| `app/services/question_scoring.py` | new — pairing, evaluation, dedupe, weights, pass runner |
| `app/services/interview_service.py` | `_coach_questions_safely`, wired after the score on both completion paths; a B3 `assert` replaced |
| `app/prompts/v3/question_coaching.md` | new |
| `app/prompts/manifest.json` | `question_coaching:v3` |
| `app/services/llm/mock.py` | `_mock_question_coaching`, `_distinct_span` |
| `app/api/routes/interviews.py` | `_feedback` attaches coaching when enabled |
| `app/core/config.py`, `app/core/flags.py`, `.env.example` | `INTERVIEW_PER_QUESTION_SCORES` |
| `tests/conftest.py` | flag on for the suite |
| `tests/test_question_scoring.py` | new — 24 tests |
| `tests/test_projects.py` | head → `b4c7e2a91f03`; asserts the new table arrives |

**Frontend**

| File | Change |
| --- | --- |
| `lib/types.ts` | `QuestionScore`, `Feedback.question_scores?` |
| `components/interview/question-coaching.tsx` | new — accordion |
| `components/interview/question-coaching.test.tsx` | new — 8 tests |
| `app/interview/[id]/feedback/page.tsx` | renders `<QuestionCoaching />` |
| `messages/{en,hi,bn}.json` | 9 `feedback.*` keys |

**Docs** — `PHASE_B_INTERVIEW.md` §6, `PHASES.md`, `ROADMAP.md`, `BACKLOG.md`,
`PROJECT_MAP.md`, `database.md`, `api.md`, `adr/020-b4-coaching-scores.md` (new), this report.
`docs/prompts.md` is the product prompt, not a prompt registry, so the `question_coaching:v3`
contract lives in §2 above and in the prompt file itself.

---

## 4. Database — one additive revision

```
e4a9c1f7d2b8 (B2) → b4c7e2a91f03 (B4)   current head
```

| Check | Result |
| --- | --- |
| Empty DB → `upgrade head` | exit 0; head `b4c7e2a91f03`; table + 3 indexes present |
| `downgrade -1` then `upgrade head` | round-trips cleanly |
| Real dev DB `backend/placemate-demo.db` | stamped `b4c7e2a91f03`, data intact |

No existing column touched. `answer_turn_id` is UNIQUE, so "one evaluation per answer" is a
database guarantee, not a convention.

---

## 5. Security and fairness

| Concern | How it is handled | Test |
| --- | --- | --- |
| Coaching leaks into the score | separate table; readiness and officer read only `overall_score` | `test_per_question_scores_never_change_the_scored_result` compares **values** |
| A fabricated quote | verbatim check against that answer | `test_a_fabricated_quote_is_dropped_and_the_rest_kept` |
| One sentence posing as several findings | `dedupe_evidence` | `test_no_two_criteria_share_the_same_evidence` |
| Generated text passed off as reviewed | `model_answer_source` + a UI label | `test_an_ungrounded_model_answer_is_labelled_guidance` |
| A criterion outside the rubric | ignored | `test_a_criterion_outside_the_rubric_is_ignored` |
| Provider failure costing a scored interview | contained; answer marked `failed` | `test_a_provider_failure_on_one_answer_does_not_fail_the_interview` |
| Cross-tenant read | interview ownership + `college_id` filter | `test_coaching_is_tenant_isolated` |
| Prompt injection in the answer | fenced as untrusted data; the model cannot change rubric keys | fence + schema tests |
| Double-grading on retry | `answer_turn_id` UNIQUE | `test_running_the_pass_twice_does_not_duplicate_rows` |

---

## 6. Feature flag

`INTERVIEW_PER_QUESTION_SCORES`, default **`false`**, in the `phase_b` group. Off: no model
call, no rows, and `question_scores: []` — the pre-B4 report byte for byte. Asserted by
`test_flag_off_makes_no_model_call_and_writes_nothing`.

---

## 7. Exact commands and results

```powershell
cd backend
$env:DEBUG=""; $env:ENV="development"
& "../.venv/Scripts/python.exe" -m pytest tests -q --no-header -p no:cacheprovider
& "../.venv/Scripts/python.exe" -m pytest tests/test_question_scoring.py -q
& "../.venv/Scripts/python.exe" -m ruff check .
& "../.venv/Scripts/python.exe" -m ruff format --check .
& "../.venv/Scripts/python.exe" -m mypy app
cd ../frontend
npx vitest run
npx tsc --noEmit
npx eslint src --max-warnings=0
```

| Check | Result |
| --- | --- |
| `pytest tests` | **516 passed**, 0 failed |
| `pytest tests/test_question_scoring.py` | **24 passed** |
| `ruff check .` | clean |
| `ruff format --check .` | all files formatted |
| `mypy app` | Success |
| `vitest run` | **53 passed** (8 new) |
| `tsc --noEmit` | 0 errors |
| `eslint src --max-warnings=0` | 0 errors; **2 pre-existing warnings** in `app/layout.tsx` and `components/app-shell.tsx`, untouched by B4 |

> **Environment note.** This shell exports `DEBUG=release`, which `Settings.debug` cannot parse;
> the suite must run with `DEBUG` cleared. Pre-existing local quirk, not a B4 defect.

---

## 8. Live UI verification (2026-11-29)

Run against the real Next.js feedback page with `INTERVIEW_PER_QUESTION_SCORES`,
`INTERVIEW_PROBING_ENABLED`, `INTERVIEW_PLAN_ENABLED` and `PROJECT_INTERVIEW_ENABLED` on,
playing a full interview through the live API first.

| Check | Result |
| --- | --- |
| Section renders | ✅ "Question-by-question coaching", 9 rows on a played interview |
| Coaching is not the score | ✅ hint reads "Coaching only. It never changes your interview score or readiness."; a "coaching only" badge on every row |
| Quotes are real | ✅ each criterion shows a span present in that answer |
| One span per criterion | ✅ one criterion per row after the dedupe fix (was three identical) |
| Label honesty | ✅ "guidance" shown; no false "reviewed" |
| Topic shown | ✅ `conceptual`, `tradeoffs`, `debugging`, `hr_behavioural` (was empty) |
| Accordion behaviour | ✅ one panel open at a time, `aria-expanded` tracked |
| Dark theme | ✅ clean |
| Light theme | ✅ clean |
| 390 px | ✅ section width 358 px, no horizontal overflow, quotes wrap |
| Console | ✅ no errors from the app (only pre-login `401` refresh attempts, as designed) |

**Bugs this check found that the unit tests did not:**

| # | Found by | Defect | Fix |
| --- | --- | --- | --- |
| 1 | DOM read | All three criteria in a row shared one quote and one note | `dedupe_evidence` + a test |
| 2 | API dump | `dimension` empty on every row | prefer the question turn's dimension |
| 3 | Screenshot | Heading and hint collided into one unreadable line | stack them |

---

## 9. Defects found and fixed during B4

| # | Defect | Effect | Fix |
| --- | --- | --- | --- |
| 1 | B3 asserted `probe["decision"] == "probe"` | a short answer hitting the legacy length gate **crashed a scored interview** | guarded branch; the follow-up is recorded either way |
| 2 | `LLMProviderError` escaped the per-answer handler | a provider outage aborted the room **after** the score was final | caught explicitly, plus a catch-all |
| 3 | The mock quoted the fence marker | every quote failed the verbatim check | strip tags and marker lines |
| 4 | Shared evidence across criteria | fake plurality; meaningless grade | `dedupe_evidence` |
| 5 | Empty `dimension` | rows showed no topic | question turn first |
| 6 | Colliding heading | unreadable section header | flex-col |

Defects 1 and 2 are the important ones: both could take a real scored interview down, and
neither was reachable from the tests that existed before B4.

---

## 10. Remaining limitations — stated plainly

1. **Coaching quality is unmeasured.** Everything runs on the deterministic mock; no real
   Gemini/Vertex call was made, and no labelled answer set exists, so **no accuracy figure is
   claimed**.
2. **The bank path is rare in practice.** Interview turns are not attached to `QuestionBank`
   rows by default, so nearly every model answer is `guidance`, not `reviewed`. Correct
   behaviour, but the "reviewed" label will seldom appear.
3. **Not comparable across rubric versions.** Rows carry `prompt_version` but not
   `rubric_version`.
4. **One cheap call per answered question** (~10 per interview). Bounded by the existing
   per-user budget, and the reason the flag ships off.
5. **The dashboard per-criterion trend line is not built.** Per-question data exists; the
   chart does not.
6. **B4 did not fix the B3 gap** — an ungrounded project probe is still labelled as fact. Pinned
   by `test_known_gap_ungrounded_project_probe_is_labelled_as_fact`.
7. **A coaching failure is silent to the student.** A `failed` row shows "not evaluated"; there
   is no retry button yet.

All seven are recorded in `docs/BACKLOG.md`.

---

## 11. Updated Phase B progress

**4 of 5 slices complete (80%).** B1 ✅, B2 ✅, B3 ✅, B4 ✅ — each behind its own default-off
flag. B5 is next and closes Phase B.

---

## 12. Next recommended slice

**B5 — HR and behavioural depth.** The HR round is the last weak one: two generic questions
and no competency coverage. B5 adds a competency taxonomy, a STAR builder and answer library on
`/dashboard/hr`, and reuses B3 so an HR answer can be probed for the missing STAR element. Its
acceptance test is that a round covers at least three competencies with STAR probing and never
asks "tell me about yourself" twice.
