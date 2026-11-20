# PlaceMate — Prioritised, Dependency-Aware Development Roadmap

> **Date:** 2026-11-18 · **Companion to:** [`AUDIT_REPORT.md`](AUDIT_REPORT.md) ·
> [`RISKS.md`](RISKS.md) · [`FIRST_SLICE.md`](FIRST_SLICE.md)
> **Authority:** `AGENTS.md` one-slice-at-a-time workflow.

---

## 0. Ordering rule

1. **Correctness and security before features.** A broken or unprotected system has no value
   regardless of what it can demo.
2. **Then the differentiator** — realistic, adaptive, project-based technical interviews
   (`AGENTS.md` §15, P1). This is what makes PlaceMate different from a question bank.
3. **Then breadth** — coding/DSA, core CS, aptitude, HR, company prep, simulation.
4. **Then analytics and administration polish.**

Every slice is **independently shippable**, sits **behind a flag that defaults off**, and leaves
`make test` green.

**Complexity:** **S** ≤ 1 session · **M** 2–3 sessions · **L** 4+.

**Status vocabulary** matches `AUDIT_REPORT.md` §2 (classes 1–7).

---

## Phase A — Integrity, correctness, safety valve

Ships first because nothing else is reliable while the working tree is one `git clean` from disaster.

### A1. Commit baseline and protect the security fixes — **S**
* **Priority:** **P0** · **Status:** 7 (fixes exist only on disk) · **Deps:** none
* **Business value:** prevents reintroduction of two fixed authorization defects
* **Frontend / Backend / DB / AI impact:** none
* **Security impact:** restores the P0 mentor-authz and officer-consent fixes to version control
* **Acceptance:** one commit (or a protected branch) containing both fixes plus docs; `git status`
  clean; tag `pre-audit-baseline`; `make test` green on the committed tree
* **Tests:** existing suites (they already cover both defects)

### A2. Documentation truth + ADR folder — **S**
* **Priority:** P0 · **Status:** 3 (design.md and adr/ absent; PLANNING stale) · **Deps:** A1
* **Value:** an agent or engineer reading the docs cannot work from false premises
* **Changes:** create `docs/design.md` pointing at the real token sources; create `docs/adr/` with
  ADR-001…010 moved from `ARCHITECTURE.md` §8 plus ADR-011…014 for the B1 decisions; refresh
  `PLANNING.md` Phase 3 status
* **Security:** none · **DB/AI:** none
* **Acceptance:** no `AGENTS.md` reference points at a missing file; every ADR has Date, Context,
  Decision, Consequences; `PLANNING.md` shows B1 as built behind a flag
* **Tests:** extend `tests/test_docs_integrity.py` to assert every `docs/…` path referenced by
  `AGENTS.md` exists

### A3. Flag integrity — **S**
* **Priority:** P1 · **Status:** 2 · **Deps:** A2
* **Value:** a kill switch that silently does nothing is worse than no kill switch
* **Backend:** derive the `feature_flags` dict from the declared booleans (single source); remove or
  wire `STUDY_ENABLED`
* **Acceptance:** `GET /config` exposes every flag in `FLAG_GROUPS`; a static test proves each flag
  is read by at least one route/service; `/config` and `settings.flag()` agree for all flags
* **Tests:** flag-matrix test (name × route × on/off)

### A4. Navigation parity — **S**
* **Priority:** P1 · **Status:** 2 · **Deps:** A3
* **Frontend:** extract `useNavItems()`; build sidebar, mobile nav **and** ⌘K palette from it
* **UI constraint:** no visual redesign; same components, same tokens
* **Acceptance:** every reachable student page is reachable from ⌘K; flag-off pages stay hidden
* **Tests:** Vitest over the item list for each role × flag combination

### A5. Move scoring off the request path — **M**
* **Priority:** P1 · **Status:** 3 · **Deps:** A1
* **Value:** a slow LLM must not hold a WebSocket open or time out a submission
* **Backend:** make the ARQ queue the default for scoring; keep a synchronous fallback for
  environments without Redis, chosen explicitly by config, not by silent exception
* **Acceptance:** interview finish returns `scoring_status=queued` and the client polls or receives
  the `scored` event; the sync path still works when Redis is absent and is **logged as such**
* **Tests:** queued-path test with a fake broker; existing scoring tests unchanged

---

## Phase B — The differentiator: a real technical and project interviewer

`AGENTS.md` §15 names this the signature feature. **B1 is built** (behind
`INTERVIEW_PLAN_ENABLED`); B2–B5 complete it.

### B1. Interview plan and dimension coverage — **M** ✅ *built behind flag*
* **Priority:** P1 · **Status:** 2 (works; needs substance probing from B3)
* **Delivered:** deterministic planner (`services/interview_planner.py`), four focuses, ordered
  sections with dimension/depth/slots/probe budget, `interviews.plan`, `questions.dimension`,
  WS `section` events, prompt `v3/interview_question.md`, reference points from
  `QuestionBank.reference_key_points`, web focus selector + plan preview + room chip
* **Acceptance met:** ≥4 dimensions per focus; no repeats; plan visible before start; flag-off
  behaviour unchanged
* **Known limit:** structure only. **The interviewer is still not substance-aware.**

### B2. Structured project evidence — **M**
* **Priority:** **P1 — next feature slice** · **Status:** 3 · **Deps:** B1
* **Value:** *"students can explain every important project on their resume"* (`AGENTS.md` §15).
  Today only the first project **name** reaches the prompt as a flat string.
* **Frontend:** `/dashboard/projects` — per-project card (problem, architecture, stack, DB, APIs,
  security, error handling, deployment, testing, performance, limitations, trade-offs, future work)
  built from resume claims with a **student confirmation step**; "explain this in an interview"
  shortcut; per-project readiness meter. Reuse `Card`, `Progress`, `EmptyState`, `Skeleton`.
* **Backend:** `services/project_evidence.py` — deterministic claim extraction from
  `resume.parsed_data`; `POST /projects/{id}/confirm`; `generate_question` receives a **fenced
  per-project block** and an `unverified_claims` list
* **DB:** new table `project_profiles` (resume_id, user_id, college_id, name, stack, architecture,
  claims JSON, source `resume|student`, confirmed_at) — **additive migration only**
* **AI:** prompt v3 project variant; claims passed as **candidate-stated**, never as fact
* **Security:** consent + tenant filters; project text is untrusted data, fenced like resume text
* **Fairness:** **ownership is never asserted**; the rubric criterion is `project_understanding`
* **Acceptance:** an interview covers **every** project with ≥1 claimed artefact; ≥1 claim is
  probed; **no question references a project not on the resume**
* **Tests:** extraction fixture tests; "project not on resume is never asked"; migration applies on
  empty + populated DB; authz auto-covered

### B3. Adaptive probing on answer substance — **M**
* **Priority:** P1 · **Status:** 2 (length gate only) · **Deps:** B1, B2
* **Value:** the single most visible intelligence upgrade — the interviewer *investigates*
* **Frontend:** small "why this follow-up" intent chip in the room. No redesign.
* **Backend:** replace the length gate with `services/probing.py`:
  * **classify** the answer — claim present / quantified / contradicted / off-topic / shallow /
    unsupported-technology
  * **choose a trigger** — metric credibility, trade-off, internal consistency, ownership,
    hypothetical scenario
  * **budget** — the section's `probe_budget` from the plan (already implemented)
  * **audit** — every decision recorded for review
* **DB:** new table `interview_probes` (turn_id, trigger, claim, probe_question, accepted)
* **AI:** `v3/interview_followup.md` with `trigger`, `claim`, `earlier_claims`; refusal rule kept
* **Security:** a probe **never changes a score** (`AGENTS.md` §14). Any hypothetical scenario is
  labelled `hypothetical: true` and disclosed to the student.
* **Acceptance:** a shallow but *long* answer still gets a substance probe; an unsupported metric
  gets a "how did you measure it" probe; technical and HR rounds can probe; budget respected;
  every probe persisted with its trigger
* **Tests:** classifier table tests; "follow-up never repeats"; budget exhaustion; scenario
  labelling; probe-does-not-score test

### B4. Per-question evaluation and "lost points" analytics — **M**
* **Priority:** P1 · **Status:** 5 (nothing exists) · **Deps:** B3
* **Value:** feedback grounded in actual responses, not one whole-interview number
* **Frontend:** feedback page gains a per-question accordion (question → your answer → rubric signal
  → what a strong answer contains) inside the existing split view; dashboard gains a per-criterion
  trend line
* **Backend:** a cheap per-answer scoring pass (1 sample, same rubric keys, **verbatim-quoted
  evidence**), stored separately; **never summed into `interview_scores.overall`**
* **DB:** new table `interview_question_scores`
* **AI:** `v3/question_eval.md`; model answers from `QuestionBank.ideal_answer`/`key_points` when
  grounded, otherwise explicitly labelled "guidance"
* **Security/fairness:** per-question scores are **coaching only** — excluded from readiness and
  from officer analytics. This must be an explicit test, not a comment.
* **Acceptance:** every answered question has an evaluation with ≥1 verbatim quote; readiness values
  are byte-identical to before the feature; officer aggregates unchanged
* **Tests:** readiness-invariance; quote-verbatim; aggregate-invariance

### B5. HR / behavioural depth — **S**
* **Priority:** P4 (after the P1 block) · **Status:** 2 · **Deps:** B1, B3
* **Frontend:** `/dashboard/hr` — competency list, STAR builder, answer library. Reuse `Card`, `Tabs`.
* **Backend:** competency taxonomy in the bank; STAR probing via B3
* **Acceptance:** an HR round covers ≥3 competencies with STAR probing; no duplicate "tell me about
  yourself"
* **Tests:** competency-coverage test; STAR-trigger test

---

## Phase C — Breadth of preparation

### C1. Coding and DSA platform v1 — **L**
* **Priority:** P2 · **Status:** 2 · **Deps:** A-phase
* **Frontend:** `/dashboard/coding` — topic tree, difficulty ladder, problem page (statement,
  editor, run, submit, hints), progress. Reuse `coding-playground.tsx`.
* **Backend:** `coding_topics` (parent/child), problem metadata (`tags`, `hint_ladder`, `editorial`),
  progressive hint endpoint, editorial gated until an accepted submit
* **DB:** additive tables/columns
* **AI:** deterministic hints first; any AI hint **labelled** and grounded in the problem statement
* **Security:** execution stays in Judge0; **blocked until Judge0 is verified in CI** (or a
  documented, repeatable local verification)
* **Acceptance:** 30+ curated problems across 6 topics; run/submit isolated; hidden tests never
  leaked; editorial gated
* **Tests:** Judge0 provider contract test (Docker-gated); leak tests

### C2. Core CS subjects and learning content — **M**
* **Priority:** P2 · **Status:** 3 · **Deps:** C1 (shared content model)
* **Frontend:** `/dashboard/learn/[subject]` for OS, DBMS, CN, OOP, DS, Algorithms — lesson + quiz
* **Acceptance:** each subject has ≥3 **reviewed** lessons and a 10-item quiz; content gate applies
* **Tests:** content-gate test; quiz grading test

### C3. Aptitude topic practice — **S**
* **Priority:** P3 · **Status:** 2 · **Deps:** none
* **Frontend:** topic drill inside `/dashboard/tests`
* **Backend:** per-item explanations returned **only after grading**
* **Acceptance:** explanations never leak pre-submission; timed assessment path unchanged
* **Tests:** pre-submission leak test

### C4. Company and JD-driven preparation — **M**
* **Priority:** P5 · **Status:** 6 · **Deps:** B1, B2
* **Frontend:** `/dashboard/companies` — company profiles, JD paste, skill/competency map
* **Backend:** `companies`, `job_descriptions`, `company_question_sets`; JD parser → skill map →
  **feeds interview creation** (closing the "JD only scores resumes" gap)
* **DB:** three additive tables
* **AI:** JD parsing reuses the resume-parse schema path; never invents company facts
* **Acceptance:** a JD-driven interview targets ≥3 skills the JD names and ≥1 skill the resume claims
* **Tests:** JD→skill extraction; "no invented company requirement" test

### C5. Complete placement simulation — **L**
* **Priority:** P6 · **Status:** 6 · **Deps:** B1, C1, C3, C4
* **Frontend:** `/dashboard/simulation` — one timed run, one report
* **Backend:** orchestrator chaining aptitude → coding → technical → HR (+ GD); `Interview.phase`
  finally used; single combined report clearly separating each stage's score
* **Security:** no cross-stage score leaking; fairness rules unchanged; per-stage disclaimers
* **Acceptance:** a simulation runs end to end and produces one report; each stage is individually
  inspectable
* **Tests:** orchestrator state-machine test; combined-report test

---

## Phase D — Analytics, administration, hardening

### D1. Admin console completion — **M**
* **Priority:** P1 · **Status:** 3 · **Deps:** A2
* **Frontend:** gate / settings / review-queues / anchors / calibration sets as **tabs** on the
  existing `/admin` page (no new route, no redesign)
* **Value:** unblocks the content pipeline — today admins **cannot approve questions from a browser**
* **Acceptance:** an admin can approve a question and see it leave the gate queue; anchors editable;
  settings toggles persist
* **Tests:** admin-route authz (auto-covered); approval-transition test

### D2. Officer analytics depth — **M**
* **Priority:** P1 · **Status:** 1 → 2 · **Deps:** B4
* **Frontend:** skill-gap drill-down by dimension, intervention tracking
* **Security:** aggregates only; suppression rules unchanged; **per-question coaching scores excluded**
* **Acceptance:** drill-down never reveals an individual student without consent-ledger opt-in
* **Tests:** suppression + differencing tests extended to the new dimensions

### D3. Roadmap fed by interview weaknesses — **S**
* **Priority:** P8 · **Status:** 2 · **Deps:** B4
* **Backend:** planner consumes scored rubric weaknesses instead of proficiency alone
* **Acceptance:** after an interview, the roadmap contains a task targeting the weakest criterion
* **Tests:** planner-input test; "weakest criterion produces a task" test

### D4. Security and CI hardening — **M**
* **Priority:** P0 (CI items) · **Status:** 2 · **Deps:** A1
* **CI:** add a **secret scan**, a **Playwright e2e job** and an **axe accessibility job**
* **Frontend:** MFA enrolment UI
* **Acceptance:** a deliberately committed fake key fails CI; the interview e2e runs on every PR;
  zero critical axe violations
* **Tests:** the CI jobs themselves are the test

---

## Phase E — Peer and mentor collaboration

### E1. Richer peer practice — **M**
* **Priority:** P7 · **Status:** 1 (cards) → 2 · **Deps:** B4
* **Scope:** optional spoken/simulated-peer room and richer peer feedback transcript
* **Constraint:** peer scores **never** feed readiness or college analytics (already enforced)

### E2. Live mentor sessions — **M**
* **Priority:** P7 · **Status:** 1 · **Deps:** D2
* **Scope:** slot booking, video link, post-session blind review (blindness already enforced)
* **Security:** no recording by default; no PII in logs

---

## Dependency graph

```
A1 (commit)  ──┬─► A2 (docs/ADR) ──► A3 (flags) ──► A4 (nav)
               ├─► A5 (scoring off request path)
               ├─► D4 (CI hardening)
               └─► D1 (admin UI)

B1 (plan, DONE) ──► B2 (project evidence) ──► B3 (adaptive probing) ──► B4 (per-question eval)
                                                   │                        │
                                                   ├─► B5 (HR depth)         ├─► D2 (officer depth)
                                                   │                         └─► D3 (roadmap)
                                                   └─► C4 (company/JD)

C1 (coding) ──► C2 (core CS)
C3 (aptitude) ─┐
C4 (company)  ─┴─► C5 (placement simulation)
```

**Critical path to the differentiator:** `B1 ✅ → B2 → B3 → B4`.

---

## Sequencing summary

| Order | Slice | Why here |
| --- | --- | --- |
| 1 | **A1** | One `git clean` away from losing two security fixes |
| 2 | **B2** | Highest-value feature work; the project-interview half of the differentiator |
| 3 | **B3** | Makes "adaptive" true rather than over-claimed |
| 4 | **B4** | Turns scores into actionable feedback |
| 5 | A2, A3, A4, A5, D1, D4 | Correctness and operations, in parallel where safe |
| 6 | C1 → C2, C3, C4, C5 | Breadth once depth is real |
| 7 | D2, D3, E1, E2 | Analytics and collaboration polish |

> A1 and B2 are deliberately interleaved: commit **first** (minutes of work, removes the
> highest-severity risk), then build the next feature.
