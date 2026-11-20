# Phase B — The Differentiator: a real technical and project interviewer

> **State:** 🟡 **Started — 1 of 5 slices complete**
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
B2     material    "…and this is what the student claims about *their* project"
B3     intellect   "…and here is why that claim looks unsupported"
B4     feedback    "…and here is precisely which answer lost points"
B5     HR depth    "…and this is what a behavioural round should actually test"
```

**Dependency:** `B1 ✅ → B2 → B3 → B4`, with `B5` after B1+B3.
**B3 without B2 has nothing to probe.** This is why B2 is next.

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
* **Do not claim "adaptive interviewing" in product copy until B3 lands.**

---

## 4. B2 — Structured project evidence — ⚪ **NEXT SLICE**

> **Status:** 0% · **Class 3** today (only the first project's **name** reaches the prompt)
> **Deps:** B1 ✅ · **Complexity:** M (2–3 sessions)

### 4.1 Why

`AGENTS.md` §15: *"Students must be able to explain every important project they present in their
resumes."* Today the interviewer receives a flat string plus at most two bullets. Everything the
vision lists — architecture, DB design, APIs, security, deployment, testing, performance,
limitations, trade-offs — is unreachable, because **the interviewer has no structured picture of the
project to ask about.**

### 4.2 What must exist

| Layer | Change |
| --- | --- |
| **DB** | **New table `project_profiles`** — `college_id`, `user_id`, `resume_id`, `name`, `claims` JSON, `source` (`resume`/`student`), `confirmed_at`. Additive migration only, **`server_default` on every NOT NULL column** |
| **Backend** | `services/project_evidence.py` — deterministic claim extraction from `resume.parsed_data` (no model call; the source is already structured). Routes: `GET /projects`, `POST /projects/{id}/confirm`, `POST /projects/{id}/interview` |
| **Interview** | `generate_question` receives a **fenced per-project block** + `unverified_claims`, so a project section asks about a **specific** project |
| **AI** | `v3/project_probe.md`; claims passed as **candidate-stated**, never as fact |
| **Web** | `/dashboard/projects` — per-project card across all 13 artefacts, claim confirmation, "practise this project" |
| **Nav** | Added through `useNavItems()` (built in A4) |

### 4.3 The rule that must not bend

**Ownership is never asserted from resume text alone.** Claims are presented to the model as
*candidate-stated*. The rubric criterion is `project_understanding`, not "did they own it".

### 4.4 Acceptance

- [ ] A resume with 3 projects → 3 profiles, each with ≥1 claim per artefact
- [ ] The student confirms/edits every claim; `confirmed_at` is set only by them
- [ ] An interview covers **every** confirmed project with ≥1 claimed artefact
- [ ] ≥1 claim is probed
- [ ] **No question references a project not on the resume**
- [ ] Ownership never asserted, in questions or feedback
- [ ] Flag off → byte-identical to today
- [ ] Migration clean on empty **and** populated DB
- [ ] `/dashboard/projects` correct in dark **and** light themes

### 4.5 Tests required

Extraction fixtures (5+ real resume shapes) · **`test_project_not_in_resume_is_never_asked`** (the
strongest guard) · `test_ownership_never_asserted` · tenant isolation (404 across colleges) ·
confirmation requires the owner · project sections bind to confirmed profiles · migration on empty +
populated · authz auto-covered · Vitest for the page.

**Full specification:** [`docs/FIRST_SLICE.md`](../FIRST_SLICE.md).

---

## 5. B3 — Adaptive probing on answer substance — ⚪ **NOT STARTED**

> **Status:** class 2 (length gate only, now section-budgeted)
> **Deps:** B1 ✅, B2 · **Complexity:** M · **Closes risk R3**

### 5.1 The gap

Current gate: *is the answer short and is there budget left?* What the vision requires: **does the
answer contain a claim worth investigating?**

### 5.2 Requirements

| Component | Behaviour |
| --- | --- |
| **Classifier** | claim present · quantified · contradicted · off-topic · shallow · unsupported-technology |
| **Trigger** | metric credibility · trade-off · internal consistency · ownership · hypothetical scenario |
| **Budget** | the section's `probe_budget` (already implemented in B1) |
| **Audit** | every decision recorded in **`interview_probes`** (new table) |
| **Labelling** | any hypothetical scenario carries `hypothetical: true` and is disclosed to the student |

### 5.3 Acceptance

- [ ] A **shallow but long** answer still gets a substance probe
- [ ] An unsupported metric gets a "how did you measure it" probe
- [ ] Technical and HR rounds can probe, not only project
- [ ] Budget from the plan is respected
- [ ] Every probe is persisted with its trigger
- [ ] **A probe never changes a score** (`AGENTS.md` §14)

**This is the slice that makes "adaptive" true.** Until it lands, product copy must not use the word.

---

## 6. B4 — Per-question evaluation and "lost points" analytics — ⚪ **NOT STARTED**

> **Status:** class 5 (documented, no code) · **Deps:** B3 · **Complexity:** M

* New table `interview_question_scores`; a cheap per-answer pass (1 sample, same rubric keys,
  **verbatim-quoted** evidence).
* **Never summed into `interview_scores.overall`.**
* **Excluded from readiness and officer analytics** — coaching only, enforced by an explicit test.
* Frontend: per-question accordion on the feedback page; per-criterion trend on the dashboard.
* Model answers come from `QuestionBank.ideal_answer`/`key_points` when grounded, otherwise labelled
  "guidance".

**Acceptance:** every answered question has an evaluation with ≥ 1 verbatim quote; **readiness values
are byte-identical to before**; officer aggregates unchanged.

---

## 7. B5 — HR and behavioural depth — ⚪ **NOT STARTED**

> **Status:** class 2 (2 generic questions) · **Deps:** B1 ✅, B3 · **Complexity:** S · Priority P4

* `/dashboard/hr` — competency list, STAR builder, answer library.
* Competency taxonomy in the bank; STAR probing via B3.
* **Acceptance:** an HR round covers ≥ 3 competencies with STAR probing; no duplicate "tell me about
  yourself".

---

## 8. Phase B scoreboard

| Slice | State | Class before → after | Tests |
| --- | --- | --- | --- |
| B1 Plan & coverage | ✅ | 3 → **1 behind flag** | 23 backend + 8 frontend |
| B2 Project evidence | ⚪ Next | 3 → — | — |
| B3 Adaptive probing | ⚪ | 2 → — | — |
| B4 Per-question eval | ⚪ | 5 → — | — |
| B5 HR depth | ⚪ | 2 → — | — |

**Phase B is 20% complete (1 of 5).**

---

## 9. What remains, and in what order

1. **B2** — structured project evidence. Unblocks everything after it.
2. **B3** — substance-based probing. Closes R3; makes the differentiator real.
3. **B4** — per-question feedback. Turns a number into coaching.
4. **B5** — HR depth. Lower priority (P4).

**Do not skip to C or D.** Breadth without depth is a question bank with more tabs.
