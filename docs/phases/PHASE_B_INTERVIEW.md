# Phase B — The Differentiator: a real technical and project interviewer

> **State:** 🟡 **Started — 2 of 5 slices complete (B1, B2 — B2 behind a flag, off by default)**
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
B3     intellect   "…and here is why that claim looks unsupported"
B4     feedback    "…and here is precisely which answer lost points"
B5     HR depth    "…and this is what a behavioural round should actually test"
```

**Dependency:** `B1 ✅ → B2 ✅ → B3 → B4`, with `B5` after B1+B3.
**B3 without B2 has nothing to probe.** That is why B2 came first.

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

## 5. B3 — Adaptive probing on answer substance — ⚪ **NOT STARTED**

> **Status:** class 2 (length gate only, now section-budgeted)
> **Deps:** B1 ✅, B2 ✅ · **Complexity:** M · **Closes risk R3**
> **Schema note:** the B3 columns (`interviews.followup_depth`, `interviews.followup_plan`,
> `interview_turns.assessment`, `interview_turns.dimension`) **already exist**, because revision
> `c2d5f8b13e46` carries them ([ADR-018](../adr/018-b2-migration-reconciliation.md)). **Nothing reads
> or writes them yet** — B3 must test them when it lands. No B3 acceptance criterion is met.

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
| B2 Project evidence | ✅ | 3 → **1 behind flag** | 65 backend + 12 frontend |
| B3 Adaptive probing | ⚪ Next | 2 → — | — |
| B4 Per-question eval | ⚪ | 5 → — | — |
| B5 HR depth | ⚪ | 2 → — | — |

**Phase B is 40% complete (2 of 5).**

---

## 9. What remains, and in what order

1. ~~**B2** — structured project evidence.~~ ✅ Done; unblocked B3.
2. **B3** — substance-based probing. Closes R3; makes the differentiator real.
3. **B4** — per-question feedback. Turns a number into coaching.
4. **B5** — HR depth. Lower priority (P4).

**Do not skip to C or D.** Breadth without depth is a question bank with more tabs.
