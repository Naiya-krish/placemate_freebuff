# Phase B — The Differentiator: a real technical and project interviewer

> **State:** 🟢 **Complete — 5 of 5 slices (B1–B5, every one behind a flag that defaults off)**
> **Purpose:** `AGENTS.md` §15 names *realistic, adaptive, project-based technical interviews* as the
> signature feature. Phases 1–2 built the interview **lifecycle**; this phase builds the interview
> **intellect**.
> **This is the phase that decides whether PlaceMate is a question bank or a product.**

---

## 1. The problem this phase solves

Measured against `AGENTS.md` §15, before Phase B:

| Requirement (verbatim intent) | Before Phase B |
| --- | --- |
| Conceptual questions | ✅ retrieved from a reviewed bank |
| Project architecture / stack / DB / API / auth / debugging / performance / scaling / system design | **Only if** the retrieved row happened to cover it |
| Adaptive follow-ups | A **word-count gate**: project round only, max 2 |
| Investigate unsupported claims | **Not implemented** in interviews at all |
| Grounded in reviewed bank + verified resume evidence | Bank yes; "project evidence" was a flat string of project **names** |
| Scenarios factually validated or marked hypothetical | No scenario mechanism |
| Evaluate technical accuracy, understanding, reasoning, problem-solving, communication | Rubric v2 yes — but **one whole-interview number** per criterion |

> **Verdict at the time:** the interview *lifecycle* was complete and well engineered.
> The interview *intellect* was thin.

---

## 2. Slice map

```
B1 ✅  structure   "we will examine architecture, then data, then reliability"
B2 ✅  material    "…and this is what the student claims about *their* project"
B3 ✅  intellect   "…and here is why that claim looks unsupported"
B4 ✅  feedback    "…and here is precisely which answer lost points"
B5 ✅  HR depth    "…and this is what a behavioural round should actually test"
```

**Dependency:** `B1 ✅ → B2 ✅ → B3 ✅ → B4`, with `B5` after B1+B3.
**B3 without B2 had nothing to probe.** That is why B2 came first.

---

## 3. B1 — Interview plan and dimension coverage — ✅ **COMPLETE (behind a flag)**

> **Flag:** `INTERVIEW_PLAN_ENABLED` — **off by default.** With it off, request bodies, prompts and
> question selection are byte-identical to before.

### 3.1 What it does

A **focus** maps to an ordered list of **sections**. Each section declares:

| Field | Meaning |
| --- | --- |
| `round` | project / technical / hr |
| `dimension` | *which* engineering skill is examined (15 possible) |
| `depth` | easy / medium / hard |
| `question_slots` | how many direct questions |
| `probe_budget` | how many follow-ups that section may spend |
| `goal` | student-facing one-liner |

The plan is **computed in code**, not by a model. The model decides *what* each question is; it never
decides *whether* a dimension is examined. ([ADR-011](../adr/011-deterministic-interview-plan.md))

### 3.2 The four focuses

| Focus | Sections | Dimensions covered |
| --- | --- | --- |
| `mixed` | 7 | project×3, conceptual, tradeoffs, debugging, HR |
| `project` | 6 | project×4, conceptual, HR |
| `technical` | 8 | project, conceptual, tradeoffs, database, API, security, debugging, HR |
| `system_design` | 7 | project, conceptual, performance, scalability, system design, database, HR |

**Every focus covers ≥ 4 dimensions** (`MIN_DIMENSIONS`), and project sections are dropped when the
resume has no projects.

### 3.3 The fifteen dimensions

`project_architecture` · `project_data` · `project_reliability` · `project_limits` · `conceptual` ·
`tradeoffs` · `database_design` · `api_design` · `security` · `debugging` · `performance` ·
`scalability` · `system_design` · `practical_implementation` · `hr_behavioural`

### 3.4 Files

| Layer | File | Change |
| --- | --- | --- |
| Planner | `backend/app/services/interview_planner.py` | **new** — dimensions, focuses, section specs, plan queries |
| Migration | `alembic/versions/b1c4e7a90d21_*.py` | **new** — `interviews.plan`, `questions.dimension` |
| Service | `services/interview_service.py` | plan-aware section resolution, probe budget, slot accounting, `asked_all` |
| Prompt | `prompts/v3/interview_question.md` | **new** — section goal, dimension, depth, fenced project evidence |
| WS | `api/routes/interviews.py` | `section` event; plan announced in `session` |
| Mock | `services/llm/mock.py` | per-dimension questions; no repeats |
| Web | `lib/interview-plan.ts`, `dashboard/interviews/page.tsx`, `interview/[id]/page.tsx`, `lib/types.ts` | focus selector, plan preview, current-dimension chip |
| i18n | `messages/{en,hi,bn}.json` | 10 new `interviews.*` keys |

### 3.5 Database — additive only

| Table | Column | Type | Default |
| --- | --- | --- | --- |
| `interviews` | `plan` | JSON | `'{}'` (`'{}'::jsonb` on Postgres) |
| `questions` | `dimension` | `String(40)`, indexed | `'general'`, backfilled from `topic` |

> **Defect found and fixed:** the migration first added **`NOT NULL` columns with no
> `server_default`**, which fails on any database that already has rows. It only worked on an empty
> DB. Both defaults were added and the migration verified on **empty and populated** schemas.

### 3.6 Bugs found by running it

| # | Bug | Why it was invisible in review |
| --- | --- | --- |
| 1 | Declared sections were dropped — the legacy 3/3/2 cap still applied, so a `technical` focus jumped project → HR | The code looked correct; only a trace showed the missing sections |
| 2 | Mock interviewer repeated questions verbatim | Needed a full-run trace to see |
| 3 | Probes were authorised by an already-consumed slot, so a probed section was asked **twice** | Took a diagnostic script |

### 3.7 Tests — `backend/tests/test_interview_plan.py` (23 tests)

Planner purity and determinism · coverage ≥ 4 per focus · round ordering · project sections removed
without projects · **plan is persisted and returned** · WS announces sections in plan order · **no
question repeats** · flag-off behaviour unchanged · migration on empty + populated DB ·
**`EXPECTED_SPECS` pins `FOCUS_SECTIONS`** so the client mirror cannot drift.

Frontend: `lib/interview-plan.test.ts` — 8 tests (coverage, ordering, fallbacks, labels).

### 3.8 Acceptance — met

- [x] ≥ 4 dimensions per focus
- [x] No question asked twice
- [x] Plan visible to the student before starting and stored on the interview
- [x] Flag off → byte-identical behaviour
- [x] Reference points from `QuestionBank.reference_key_points`, not `"- (see question bank)"`
- [x] Migration applies cleanly on empty **and** populated databases

### 3.9 What B1 deliberately does **not** do

* It does not make the interviewer substance-aware. **Structure only.**
* It does not know what the student's projects actually are (that is B2).
* **Do not claim "adaptive interviewing" in product copy until B3 lands.** — **B3 has now
  landed** (§5), but it is behind `INTERVIEW_PROBING_ENABLED` (default off), so the claim is only
  true once that flag is enabled in the environment being described.

---

## 4. B2 — Structured project evidence — ✅ **COMPLETE (behind a flag)**

> **Flag:** `PROJECT_INTERVIEW_ENABLED` — **off by default.** With it off the routes 404 and the
> interviewer receives exactly the pre-B2 flat project string, byte-identical.
> **Deps:** B1 ✅ · **Complexity:** M — shipped in one slice
> **Spec:** [`FIRST_SLICE.md` §3](../FIRST_SLICE.md) · **Migration ADR:**
> [`ADR-018`](../adr/018-b2-migration-reconciliation.md)

### 4.1 Why

`AGENTS.md` §15: *"Students must be able to explain every important project they present in their
resumes."* Today the interviewer receives a flat string plus at most two bullets. Everything the
vision lists — architecture, DB design, APIs, security, deployment, testing, performance,
limitations, trade-offs — is unreachable, because **the interviewer has no structured picture of the
project to ask about.**

### 4.2 What shipped

| Layer | Change |
| --- | --- |
| **DB** | **New table `project_profiles`** — `college_id`, `user_id`, `resume_id`, `name`, `ordinal`, `claims` JSON, `source` (`resume`/`student`), `confirmed`, `confirmed_at`. Additive migration `e4a9c1f7d2b8`, `server_default` on **every** NOT NULL column. The mislabeled `c2d5f8b13e46` was restored to B3 ([ADR-018](../adr/018-b2-migration-reconciliation.md)) |
| **Backend** | `services/project_evidence.py` — deterministic claim extraction from `resume.parsed_data` (no model call), weak matches downgraded to `inferred`, one line per artefact, newline-proof block builder. Routes: `GET /projects`, `GET /projects/{id}`, `POST /projects/sync`, `POST /projects/{id}/confirm` (confirm **and** withdraw), `DELETE /projects/{id}` |
| **Interview** | `generate_question` receives the confirmed profiles, the section's dimension picks the target project and orders the artefacts, and a project section whose target has real evidence uses **`v3/project_probe`**. With no confirmed profile the planner drops the project arc entirely |
| **AI** | `v3/project_probe.md` — ground every question in a specific confirmed line, never invent an artefact, "a number is the best probe", ownership never asserted, block marked untrusted before it is read |
| **Web** | `/dashboard/projects` — per-project card across all 13 artefacts, resume-vs-student provenance badges, coverage meter, unverified-claims panel, edit + confirm, remove, "practise this project". Real loading / empty / no-resume / error states |
| **Nav** | Added through `useNavItems()`; `nav.projects` added to en/hi/bn, and `PROJECT_INTERVIEW_ENABLED` is now exposed by `GET /config` |

### 4.3 The rule that must not bend

**Ownership is never asserted from resume text alone.** Claims are presented to the model as
*candidate-stated*; only a student confirmation sets `source: "student"` and `confirmed_at`; only
confirmed profiles reach an interview. The rubric criterion is `project_understanding`, not
"did they own it".

### 4.4 Files

| Layer | File | Change |
| --- | --- | --- |
| Migration | `alembic/versions/e4a9c1f7d2b8_project_profiles.py` | **new** — B2 table |
| Migration | `alembic/versions/c2d5f8b13e46_adaptive_followup.py` | **restored** to B3's schema (was overwritten by the B2 draft) |
| Model | `app/models/project.py` | `ProjectProfile` + `ARTEFACTS` |
| Service | `app/services/project_evidence.py` | extraction, completeness, unverified claims, interviewer block |
| Routes | `app/api/routes/projects.py` | five gated routes, tenant-scoped |
| Service | `app/services/interview_service.py` | `_confirmed_project_profiles`, `_project_order`, `_target_project`, `_prompt_for`, `_has_interview_projects` |
| Prompt | `app/prompts/v3/project_probe.md`, `manifest.json`, `v3/interview_question.md` | **new prompt** + `{{project_target}}` |
| Mock | `app/services/llm/mock.py` | `project_probe` task routed to the dimension pool |
| Flags | `app/core/flags.py` | `phase_b` group; `/config` never drops a shipped flag |
| Web | `app/dashboard/projects/page.tsx`, `hooks/use-nav-items.ts`, `lib/types.ts`, `lib/api.ts`, `messages/{en,hi,bn}.json` | the page, nav entry, types, i18n |
| Tests | `backend/tests/test_projects.py` (**65**), `frontend/src/app/dashboard/projects/page.test.tsx` (**12**) | see 4.7 |

### 4.5 Acceptance

- [x] A resume with projects → one profile per project, each claim keyed and provenance-tagged
- [x] The student confirms/edits every claim; `confirmed_at` is set only by them, and can be withdrawn
- [x] Interview project sections bind to **confirmed** profiles; the section's dimension picks the project
- [x] Confirmed metric claims are surfaced for probing (`unverified`)
- [x] **No question references a project not on the resume** (`test_project_not_in_resume_is_never_asked`)
- [x] Ownership never asserted, in the prompt or in the UI (resume claims are labelled as such)
- [x] Flag off → the legacy flat block, unchanged (`test_evidence_falls_back_when_the_flag_is_off`)
- [x] Migration clean on empty **and** populated DB; real dev DB upgraded with row counts intact
- [x] `/dashboard/projects` uses the existing tokens/cards; light + dark inherit from them
- [x] **Manual check in a real browser in both themes** — dark and light verified against the demo
      data, plus 390px mobile; the initial pass found a **duplicate app-shell mount** (2 headers,
      4 navs) which was fixed and re-measured to 1 header / 2 navs, identical to `/dashboard`

### 4.6 Defects fixed while completing B2

| # | Defect | Effect |
| --- | --- | --- |
| 1 | `c2d5f8b13e46` carried B2's table under B3's id | a revision id that lies; future B3 collision |
| 2 | `PROJECT_INTERVIEW_ENABLED` missing from the `/config` flag table | the client flag stayed off, so the page and nav were invisible even with the flag on |
| 3 | project sections were planned from resume **names** | an unconfirmed project could still open a project round |
| 4 | the evidence block ignored the section dimension | a `project_data` question could be answered only by deployment claims |
| 5 | `_One_line` did not defang `PROJECT:` inside a claim | a newline could forge a project line |
| 6 | the mock provider had no `project_probe` task | project rounds fell back to a generic payload |
| 7 | `str(project.get("tech") or [])` on a string iterated characters | malformed parser output produced junk claims |
| 8 | UI had hardcoded English artefact labels + a payload field the API no longer returns | missing i18n; stale types |
| 9 | a 500 from `/projects` was swallowed by the retry predicate | a failure looked like an empty list |
| 10 | the page wrapped itself in `AppShell` while `dashboard/layout.tsx` already does | **two headers and four navs**; a duplicated "PlaceMate" band. Found by a real browser check, fixed, re-measured to 1/2, now guarded by a test |

### 4.7 Tests — `backend/tests/test_projects.py` (65) + page Vitest (12)

Extraction on real shapes and on **malformed** input · generic-piece downgrade to `inferred` ·
thousands-separator metrics · block newline-proofing · instruction-like text flagged · flag gating
(404) and `/config` exposure · auth required · officer forbidden · **tenant isolation** (cross-college,
co-tenant, cross-resume → 404) · confirm / partial confirm / withdraw / unknown artefact / oversize /
cross-user · resync keeps confirmations · delete · parser end-to-end fixture · confirmed-only evidence ·
per-section target project · prompt selection (project_probe vs interview_question vs followup) ·
prompt contract + render with every supplied variable · injection boundary · **migration on empty and
populated DB**, downgrade, revision graph, B3 id integrity.

Frontend: real API data, confirm/edit/delete round trips, no-resume 404 state, retryable error state,
`inferred` badge, disclaimer present, alert on a failed save, and **no self-mounted `AppShell`**
(the duplicate-header regression).

### 4.8 What B2 deliberately does **not** do

* It does not decide *whether* an answer is shallow — that is **B3**.
* It does not score per question — that is **B4**.
* It does not verify that a project is real.
* It does not use B3's schema columns (`interviews.followup_*`, `interview_turns.assessment|dimension`)
  even though they exist — they ship with B3, which will test them.

---

## 5. B3 — Adaptive probing on answer substance — ✅ **COMPLETE (behind a flag)**

> **Flag:** `INTERVIEW_PROBING_ENABLED` — **off by default.** With it off the room runs the
> pre-B3 length gate byte for byte: no assessment call, no probe prompt, and all four B3 columns
> stay empty.
> **Deps:** B1 ✅, B2 ✅ · **Complexity:** M · **Closes risk R3**
> **Schema:** no new migration. `c2d5f8b13e46` already carried the four columns
> ([ADR-018](../adr/018-b2-migration-reconciliation.md)); B3 is the code that reads and writes
> them, and the layout of the audit record is [ADR-019](../adr/019-b3-audit-in-turns.md).

### 5.1 The gap

Before B3 the gate was: *is the answer short and is there budget left?* That is a proxy. What the
vision requires is a judgement on **substance**: does the answer contain a claim worth
investigating — a metric nobody measured, a mechanism nobody explained, a technology the student
never mentioned, a contradiction, a tangent, or a wall of buzzwords?

### 5.2 Requirements — as built

| Component | Behaviour | Where |
| --- | --- | --- |
| **Classifier** | One model call returns six closed-set labels: `claim_present` · `quantified_claim` · `contradicted_claim` · `off_topic` · `shallow` · `unsupported_technology`, plus a single `trigger`, a quoted `claim`, `claim_status`, and a `hypothetical` flag. Every field is validated against a closed set; unknown labels are dropped rather than trusted | `v3/answer_assessment.md`, `schemas/ai.py::AnswerAssessmentAI` |
| **Reconciliation** | **The model proposes, code disposes.** `reconcile()` drops a `quantified_claim` with no external number, drops an `unsupported_technology` the confirmed evidence already states, and rejects placeholder or markup claims. A hallucinated metric can never trigger a "how did you measure it" probe | `services/probing.py::reconcile` |
| **Trigger** | `metric_credibility` · `technical_depth` · `unverified_technology` · `internal_consistency` · `off_topic` · `shallow`, resolved by `TRIGGER_ORDER` so a missing measurement outranks a vague mechanism | `services/probing.py` |
| **Decision** | `decide()` is a **pure function** over `InterviewFacts` + `Assessment`: no DB, no clock, no model. Every declining branch names its reason | `services/probing.py::decide` |
| **Budget** | The section's own `probe_budget` (B1/[ADR-012](../adr/012-per-section-probe-budget.md)) is charged; `hr_behavioural` moved `0 → 1` in every focus so HR can probe | `services/interview_planner.py`, `_probe_budget_left` |
| **Cheap pre-checks** | No classification call when the answer is under 12 chars, when it answers a follow-up, or when the budget is already 0 — an exhausted budget spends no AI tokens | `_probe_or_legacy` |
| **Repair** | If probe generation fails validation, repeats a question, or the provider errors, a deterministic probe is used instead (`generation_fallback`) so the candidate is never punished for infrastructure failure | `probing.deterministic_probe`, `_generate_probe` |
| **Distinct angles** | `PROBE_ANGLES` gives each probe in an interview a different facet; `is_repetition` (prefix + Jaccard ≥ 0.6) is applied to model, mock and repaired output | `probing.is_repetition`, `angle_for` |
| **Audit** | Every answer — probe **and** silence — is recorded in `interview_turns.assessment`; the open thread in `interviews.followup_plan` | [ADR-019](../adr/019-b3-audit-in-turns.md) |
| **Labelling** | A probe that can only be grounded on an invented scenario carries `hypothetical: true`, the question text says so, and the room shows a **Hypothetical scenario** badge | `v3/interview_probe.md`, `components/interview/probe-notice.tsx` |

### 5.3 Acceptance — met

- [x] A **shallow but long** answer still gets a substance probe (`test_a_shallow_but_long_answer_still_gets_a_substance_probe`) — the legacy gate would not have fired
- [x] An unsupported metric gets a "how did you measure it" probe (`test_a_probe_is_persisted_with_its_trigger_and_dimension`)
- [x] Technical **and HR** rounds can probe, not only project (`test_an_hr_round_can_probe`)
- [x] Budget from the plan is respected and **never exceeded** (`test_probe_budget_is_never_exceeded`)
- [x] Every probe is persisted with its trigger (`test_a_probe_is_persisted_with_its_trigger_and_dimension`)
- [x] Every **follow-up** carries a trigger and a reason, including ones the legacy gate forced (`test_every_followup_records_why_it_was_asked`)
- [x] **A probe never changes a score** (`test_a_probe_never_changes_the_score`, `test_the_number_of_probes_is_not_a_scoring_input`, `test_probing_engine_exposes_no_scoring_api`)
- [x] Flag off → no assessment call, no `interview_probe` prompt, all four columns empty (`test_probing_off_keeps_the_legacy_behaviour`)
- [x] A probe does not disturb the state machine (`test_a_probe_does_not_advance_the_state_machine_twice`)
- [x] Tenant isolation: student A's confirmed evidence never reaches student B's probe (`test_tenant_isolation_probe_never_uses_another_students_evidence`)
- [x] No duplicate probe on a reconnect / `idempotency_key` replay (`test_idempotent_replay_does_not_create_a_duplicate_probe`)
- [x] Injection inside the answer cannot change the probe (`test_injected_instructions_cannot_change_the_probe`)

**This is the slice that makes "adaptive" true.** Product copy may now use the word, behind the flag.

### 5.4 Files

| Layer | File | Change |
| --- | --- | --- |
| Service | `app/services/probing.py` | **new** — reconciliation, `decide()`, `deterministic_probe()`, `is_repetition()`, `angle_for()`, `thread_plan()`, `failed_assessment()`, `as_dict()` |
| Service | `app/services/interview_service.py` | `_probing_enabled`, `_probe_variables`, `_generate_probe`, `assess_answer`, `_thread_depth`, `_probe_or_legacy`, `_record_probe`, `_legacy_probe_record`; `submit_answer` chooses probe/legacy and records the decision; `generate_question(probe=…)` writes the probe and stamps `dimension` |
| Schemas | `app/schemas/ai.py` | `ANSWER_CLASSES`, `PROBE_TRIGGERS`, `CLAIM_STATUSES`; `AnswerAssessmentAI`, `ProbeQuestionAI` |
| Prompts | `app/prompts/v3/answer_assessment.md`, `v3/interview_probe.md`, `manifest.json` | **new** classifier and probe contracts, registered on the `cheap` tier |
| Mock | `app/services/llm/mock.py` | `_mock_assessment`, `_mock_probe`, tasks routed |
| Planner | `app/services/interview_planner.py` | HR `probe_budget` `0 → 1` in all four focuses; `PLAN_VERSION` `b1.1 → b1.2` |
| API | `app/api/routes/interviews.py` | `_probe_intent()`; the `question` frame carries `probe: {trigger, reason, hypothetical}` |
| Flags | `app/core/config.py`, `app/core/flags.py`, `.env.example` | `INTERVIEW_PROBING_ENABLED` (default `false`) in the `phase_b` group |
| Model | `app/models/interview.py` | ORM now **declares** the four columns the migration already created |
| Web | `app/interview/[id]/page.tsx`, `components/interview/probe-notice.tsx`, `lib/types.ts`, `messages/{en,hi,bn}.json` | probe chip, hypothetical badge, types, i18n |
| Tests | `backend/tests/test_probing.py` (**62**), `components/interview/probe-notice.test.tsx` (**5**) | see 5.6 |

### 5.5 Defects fixed while completing B3

| # | Defect | Effect |
| --- | --- | --- |
| 1 | A follow-up forced by the **legacy length gate** after `decide()` had declined was persisted with the declined decision verbatim | the audit record and the student-facing chip had an **empty trigger and reason** for every follow-up after the first — found by playing a whole interview against the **live API**, not by reading code | `_probe_or_legacy` now describes the follow-up actually asked (trigger `shallow`, a real reason, `source: legacy_length_gate`) and writes it to the **answer turn**, which also gains `question_turn_id`; a genuine classifier probe keeps its own trigger |
| 2 | The ORM did not declare `followup_depth`/`followup_plan`/`assessment`/`dimension` although the migration created them | `create_all` databases (tests, fresh dev) silently lacked the B3 columns |
| 3 | `hr_behavioural` had `probe_budget = 0` in every focus | "HR rounds can probe" was unreachable |
| 4 | The mock classifier read an empty answer and labelled everything `shallow` | browser QA produced a metric probe on a blank answer |
| 5 | The untrusted fence leaked into the question text (`You quoted <UNTRUSTED_PROBE_CLAIM_…>`) | the student saw prompt plumbing instead of their own words |
| 6 | A repeated probe angle produced verbatim duplicate questions | the interview asked the same follow-up twice |

### 5.6 Tests — `backend/tests/test_probing.py` (62) + Vitest (5)

**Pure unit tests** (no DB, no model) — every classification → trigger mapping · anti-hallucination
drops (no external number, technology already in confirmed evidence) · placeholder and markup claims
rejected · every `declined_because` branch reachable (`engine_disabled`, `assessment_failed`,
`probing_a_probe`, `no_trigger`, `thread_depth`, `budget_exhausted`) · all six malformed-output shapes
fail closed · repetition detection (verbatim, reworded, distinct, empty) · probe angles distinct ·
deterministic probe quotes the candidate and invents nothing.

**End-to-end through the real WebSocket** — shallow-but-long gets a probe · unsupported metric gets a
measurement probe · **HR can probe** · budget never exceeded · every follow-up records why it was asked ·
**a probe never changes the score** (values, not "no exception") · probe count is not a scoring input ·
the engine exposes no scoring API · flag off keeps the legacy path · declined probes are still audited ·
no fence text leaks · hypothetical scenarios are disclosed · injection cannot change the probe ·
tenant isolation · idempotent replay does not duplicate a probe · the state machine is unchanged.

Frontend: reason chip renders, hypothetical badge renders, **absent `probe` renders exactly as
before**, nothing that looks like a score or a classification is shown, and an intent with no usable
detail renders nothing.

---

## 6. B4 — Per-question evaluation and "lost points" analytics — ✅ **DELIVERED**

> **Status:** shipped behind `INTERVIEW_PER_QUESTION_SCORES` (default **off**) · **Deps:** B3
> **Verified:** 2026-11-29 · 516 backend tests, 53 frontend, lint/mypy/tsc clean, live UI checked

**What it does.** Every answered question gets its own coaching grade: a score, the
**verbatim quote** from that answer which justifies it, what the answer missed, and what a
stronger answer would contain. It is shown as an accordion on the feedback page.

**The constraint that shaped it.** Per-question scores are **coaching only** and must never
reach the interview score, readiness or officer analytics. That is enforced structurally, not
by convention: results go to a separate table (`interview_question_scores`), and readiness and
the officer aggregate read only `interviews.overall_score`. An aggregate has to name the new
table explicitly to see it.

**Design decisions** (full reasoning in `docs/adr/020-b4-coaching-scores.md`):

| # | Decision | Why |
| --- | --- | --- |
| 1 | Separate table, not a column | Makes "coaching only" a schema property, not a promise |
| 2 | A quote or no score | A criterion whose quote is not found verbatim is dropped, using the scorer's own normalisation |
| 3 | Every criterion needs **distinct** evidence | Found in the live room: one sentence was justifying three criteria. A deterministic post-check drops reused spans |
| 4 | Never invent a model answer | Bank content is labelled `bank`, generated text `guidance`, and the UI shows which |
| 5 | Runs **after** the score commits, may not raise | Coaching must never cost a student a scored interview |
| 6 | Idempotent (`answer_turn_id` UNIQUE) | A retry regenerates instead of duplicating |
| 7 | Reuses the interview rubric's keys | Comparable with the whole-interview criteria; no second vocabulary |

**Files:** `services/question_scoring.py` (new), `prompts/v3/question_coaching.md` (new),
`models/interview.py`, `schemas/ai.py`, `schemas/interview.py`, `services/interview_service.py`,
`services/llm/mock.py`, `api/routes/interviews.py`, `alembic/versions/b4c7e2a91f03`,
`tests/test_question_scoring.py`; frontend `components/interview/question-coaching.tsx`,
`lib/types.ts`, the feedback page, and 9 i18n keys in `en/hi/bn`.

**Defects found and fixed while building it** (two would have taken a *scored* interview down):

| # | Defect | Effect |
| --- | --- | --- |
| 1 | A B3 `assert` on `probe["decision"] == "probe"` | A short answer hitting the legacy length gate **crashed a scored interview**. Latent since B3; found by a B4 test |
| 2 | `LLMProviderError` escaped the per-answer handler | A provider outage during coaching aborted the room **after** the score was final |
| 3 | The mock quoted the untrusted-fence marker line | Every quote failed the verbatim check, so no criterion ever survived |
| 4 | One span evidenced three criteria, with one note | Reads as three findings but is one; the grade was meaningless. Found only in the live UI |
| 5 | `dimension` empty on every row | B3 stamps it on the interviewer turn; the pairing read the answer turn first |
| 6 | Heading and hint collided on one line | Unreadable section header. Found only in the screenshot |

**Acceptance:**

| Criterion | Evidence |
| --- | --- |
| Every answered question has an evaluation with ≥1 verbatim quote | `test_every_kept_criterion_carries_a_verbatim_quote`; live room showed one quote per row, each present in that answer |
| Readiness values unchanged | `test_per_question_scores_never_change_the_scored_result` compares **values** (score, criteria, readiness, interview score, officer status) between a flag-off and a flag-on run |
| Officer aggregates unchanged | same test |
| Coaching cannot be summed into the score | separate table; `is_coaching_only: true` on every payload item |
| A fabricated quote is never shown | `test_a_fabricated_quote_is_dropped_and_the_rest_kept` |
| No two criteria share evidence | `test_no_two_criteria_share_the_same_evidence` |
| Generated text is labelled | `test_an_ungrounded_model_answer_is_labelled_guidance`; live UI shows "guidance" |
| Flag off = pre-B4 behaviour | `test_flag_off_makes_no_model_call_and_writes_nothing` |
| Live UI, dark / light / 390 px | verified 2026-11-29: section present, 9 rows, quotes verbatim, `aria-expanded` tracked, no horizontal overflow at 390 px |

**Known limits:** coaching quality is unmeasured (mock provider only, no real model call); the
bank path is rare in practice, so most model answers are `guidance`; per-question scores are
not comparable across rubric versions (they carry `prompt_version`, not `rubric_version`); one
cheap model call per answered question, which is why the flag ships off.

---

## 7. B5 — HR and behavioural depth — ✅ **DELIVERED (behind a flag)**

> **Flag:** `HR_DEPTH_ENABLED` — **off by default.** Off collapses HR back to one section with
> the slots summed (`_collapse_hr`), so the off-state keeps B4's plan shape byte for byte.
> **Deps:** B1 ✅, B3 ✅ · **Complexity:** S · **Priority:** P4 · **Verified:** 2026-11-30
> **ADR:** [ADR-021](../adr/021-b5-competency-coverage.md)

**What it does.** Before B5 the HR round was one section, two generic questions, drawn from a
flat list. Both slots could land on the same theme and the round still looked complete, and no
HR answer was ever probed for structure. B5 makes two things explicit and testable:

1. **Competency coverage is plan data.** Eight competencies (`services/competencies.py`), each
   with reviewed prompts; `build_plan` puts a **distinct** `competency` on every HR section, so
   "an HR round covers ≥ 3 competencies" is a property of the persisted plan, assertable without
   a model.
2. **STAR is checked by code, not by the classifier.** `detect_star` / `missing_star` /
   `star_trigger` are pure functions shared by the interview and the answer library. A behavioural
   answer with no Result earns a `missing_result` probe; no Action earns `missing_action`; both get
   their own behavioural wording.
3. **The answer library** — `/dashboard/hr`: the competency list with coverage, a STAR builder, and
   the student's own saved stories. Private, never generated, **never used as interview evidence**.

**Design decisions** (full reasoning in `docs/adr/021-b5-competency-coverage.md`):

| # | Decision | Why |
| --- | --- | --- |
| 1 | Coverage lives in the plan, not in a model promise | A model cannot re-theme a round it never chose; the test reads the plan document |
| 2 | STAR is deterministic and overrides a weaker classifier trigger inside an HR section | A fluent answer can read as substantive while saying nothing that happened |
| 3 | Result before Action | "What happened?" is the more useful follow-up than "what did you do?" |
| 4 | The library is advisory and never interviewer evidence | It is the student's own words about their own life; the check coaches, it does not gate |
| 5 | Flag off → 404, not 403 | A disabled feature must not be enumerable |

**Files:** `services/competencies.py` (new), `services/interview_planner.py` (competency per HR
section, `_collapse_hr`, `PLAN_VERSION b1.3`), `services/probing.py` (`missing_result` /
`missing_action` triggers, STAR override, behavioural probe wording and angles), `services/
interview_service.py` (facts carry `competency`/`answer`/`hr_depth`), `models/story.py` (new),
`api/routes/hr.py` (new), `api/router.py`, `schemas/ai.py`, `core/config.py` + `core/flags.py` +
`.env.example`, `prompts/v3/answer_assessment.md` + `interview_probe.md`, `services/llm/mock.py`,
`alembic/versions/b5d81f3c2a44_answer_stories.py` (new), `scripts/seed_questions.py`;
frontend `app/dashboard/hr/page.tsx` (new), `lib/types.ts`, `lib/interview-plan.ts`,
`hooks/use-nav-items.ts`, `messages/{en,hi,bn}.json`.

**Defects found while completing it:**

| # | Defect | Found by |
| --- | --- | --- |
| 1 | **`_thread_depth` never reset at a section boundary** — once any earlier section had probed, every later section's first answer saw `thread_depth >= MAX_THREAD_DEPTH` and could never be probed. A **B3 bug**, latent since B3 | a B5 diagnostic printing `declined_because` |
| 2 | `_section_by_dimension` matched `(round, dimension)` only; all HR slots share `hr_behavioural`, so it always returned the first — wrong competency | reading the code after #1 |
| 3 | `INTERVIEW_PER_QUESTION_SCORES` missing from `FLAG_DEFAULTS` (a **B4** gap) | `test_flag_table_covers_every_declared_boolean` |
| 4 | The STAR detector missed ordinary story wording ("I split the work", "I traced it", "our final-year project was…") | the **live UI check** |
| 5 | `missing_star` reported `situation` and `task` separately, so a complete story still said "missing: task" | the **live UI check** |
| 6 | A behavioural probe could carry technical wording / a technical angle ("one example from the code", "if you rebuilt it") | the **live HR round** |
| 7 | Alembic used the raw SQLite URL while the API used the anchored one — `alembic upgrade` and the server could migrate two different files | preparing the live check |

**Acceptance:**

| Criterion | Evidence |
| --- | --- |
| An HR round covers ≥ 3 competencies | `test_the_mixed_focus_meets_the_three_competency_acceptance_bar`; live room announced `ownership`, `teamwork`, `learning` |
| STAR probing fires on a no-Result answer | `test_a_behavioural_answer_missing_a_result_gets_a_probe_in_a_live_round`; live HR round gave 3 `missing_result` probes |
| A behavioural probe never reads technical | `test_a_behavioural_probe_never_reads_like_a_technical_one`, `test_a_star_probe_is_never_written_as_a_technical_one`; live round had zero technical-worded HR questions |
| No duplicate "tell me about yourself" | `test_no_plan_schedules_the_generic_opener_twice` |
| The library is private and never evidence | tenant-isolation, owner-only and "never used" tests in `tests/test_hr_depth.py` |
| Flag off = pre-B5 shape | `test_flag_off_collapses_hr_back_to_the_pre_b5_shape` |
| Live UI, dark / light / 390 px | verified 2026-11-30: 8 competencies, `0/8` → save shows "Still missing: result" → add result shows "Complete STAR story" → delete works; 1 header / 2 navs; no overflow at 390 px |

**Known limits:** only the `mixed` focus covers ≥ 3 competencies — `project`, `technical` and
`system_design` spend their slots on technical depth and cover **2** (by design; the acceptance
bar is met by the default focus). STAR detection is heuristic — conservative and now tested on
real wording, but a story stating its outcome very unusually may still be flagged. Probe wording
quality is unmeasured (mock provider only). The library is not yet offered *during* an HR round;
stories are rehearsal material only. `next_competency` is unused by the interview path (coverage
comes from the plan's section order); it is tested and kept for future use.

---

## 8. Phase B scoreboard

| Slice | State | Class before → after | Tests |
| --- | --- | --- | --- |
| B1 Plan & coverage | ✅ | 3 → **1 behind flag** | 23 backend + 8 frontend |
| B2 Project evidence | ✅ | 3 → **1 behind flag** | 65 backend + 12 frontend |
| B3 Adaptive probing | ✅ | 2 → **1 behind flag** | 62 backend + 5 frontend |
| B4 Per-question eval | ✅ | 5 → **1 behind flag** | 24 backend + 8 frontend |
| B5 HR depth | ✅ | 2 → **1 behind flag** | 35 backend + 4 frontend |

**Phase B is complete (5 of 5).** Every slice ships behind a flag that defaults to off.

---

## 9. What remains, and in what order

1. ~~**B2** — structured project evidence.~~ ✅ Done; unblocked B3.
2. ~~**B3** — substance-based probing.~~ ✅ Done; closes R3, makes the differentiator real.
3. ~~**B4** — per-question feedback.~~ ✅ Done; turns a number into coaching.
4. ~~**B5** — HR depth.~~ ✅ Done; competency coverage and STAR probing, behind `HR_DEPTH_ENABLED`.

**Phase B is closed. Next: C1** (coding and DSA platform), and only after the Phase-B flags have
been exercised together in a real environment. **Do not skip to C or D** while a Phase-B flag
has never run with the others on.
