# Phase C — Breadth of preparation

> **State:** ⚪ **Not started (0/5 slices)**
> **Purpose:** a placement is not only an interview. It is aptitude tests, coding rounds, core CS
> fundamentals, company-specific rounds, and finally a full simulation.
> **Priority:** P2–P6 — **after** the interview differentiator (Phase B). Breadth without depth is a
> question bank with more tabs.

---

## 1. What already exists (don't rebuild it)

| Building block | Where | Reuse for |
| --- | --- | --- |
| Isolated code execution | `providers/sandbox`, Judge0 profile | C1 |
| Coding playground component | `components/phase2/coding-playground.tsx` | C1 |
| Timed assessment + grading | `routes/assessments.py`, `services/assessments.py` | C3 |
| Learning resources on roadmap skills | `services/content.py`, `models/roadmap.py::LearningResource` | C2 |
| JD parsing (resume path) | `prompts/*/resume_parse.md` | C4 |
| Interview orchestrator primitives | `interviews`, rounds, sections (B1) | C5 |
| Content gate + `reviewed` status | `routes/admin.py` | all of C |

**The rule for this phase:** extend these, do not create parallel systems.

---

## 2. C1 — Coding and DSA platform v1 — ⚪

> **Priority:** P2 · **Status:** class 2 (4 seeded problems, no topic tree) · **Complexity:** L
> **Deps:** Phase A ✅ · **BLOCKED until Judge0 is verified**

### 2.1 The blocker, stated plainly

Execution is **correctly** isolated — code never runs in the API process (`AGENTS.md` §5). But the
Judge0 path has **never run in CI**. Building a 30-problem platform on unverified execution is how a
product ships broken code to students.

**First step is a provider contract test**, Docker-gated, proving run + submit round-trip and that a
hidden test is never returned to the client.

### 2.2 Scope

| Layer | Change |
| --- | --- |
| **Frontend** | `/dashboard/coding` — topic tree, difficulty ladder, progress ring |
| | `/dashboard/coding/[problemId]` — statement, editor, run, submit, hints |
| **Backend** | `coding_topics` (parent/child), problem metadata: `tags`, `hint_ladder`, `editorial`, `hidden_tests` |
| | progressive hint endpoint; editorial **gated until an accepted submit** |
| **DB** | additive tables/columns |
| **AI** | hints deterministic-first; any AI hint **labelled** and grounded in the problem statement |
| **Security** | execution stays in Judge0; **hidden tests must never leak** |

### 2.3 Acceptance

- [ ] 30+ curated problems across 6 DSA topics
- [ ] Run and submit isolated from the API process
- [ ] Hidden tests never returned in any response
- [ ] Editorial invisible before an accepted submit (test)
- [ ] Judge0 contract test green in CI

### 2.4 Tests

Judge0 provider contract (Docker-gated) · hidden-test leak test · editorial gate test · authz
auto-covered.

---

## 3. C2 — Core CS subjects and learning content — ⚪

> **Priority:** P2 · **Status:** class 3 (12 resource links, no lessons) · **Complexity:** M
> **Deps:** C1 (shared content model)

| Layer | Change |
| --- | --- |
| **Frontend** | `/dashboard/learn/[subject]` for **OS, DBMS, CN, OOP, DS, Algorithms** — lesson + quiz |
| **Backend** | content tables: subject → topic → lesson → quiz; reuse `LearningResource` |
| **Rule** | the content gate applies — nothing unreviewed reaches a student |

**Acceptance:** each subject has ≥ 3 **reviewed** lessons and a 10-item quiz.

**Tests:** content-gate test · quiz grading test.

> **This is a content task more than an engineering task.** The schema is small; the writing is not.

---

## 4. C3 — Aptitude topic practice — ⚪

> **Priority:** P3 · **Status:** class 2 (timed batches, no topic drill) · **Complexity:** S
> **Deps:** none

| Layer | Change |
| --- | --- |
| **Frontend** | topic drill inside `/dashboard/tests` |
| **Backend** | per-item explanations returned **only after grading**; topic-level analytics |

**Acceptance:** explanations never leak before submission; the timed assessment path is unchanged.

**Tests:** pre-submission leak test.

---

## 5. C4 — Company and JD-driven preparation — ⚪

> **Priority:** P5 · **Status:** class **6 (missing)** · **Complexity:** M
> **Deps:** B1 ✅, B2

### 5.1 The gap it closes

Today a job description is used for **resume scoring only**. It **never drives an interview**. A
student preparing for a specific company gets a generic interview.

### 5.2 Scope

| Layer | Change |
| --- | --- |
| **Frontend** | `/dashboard/companies` — company profiles, JD paste, skill/competency map |
| **Backend** | `companies`, `job_descriptions`, `company_question_sets`; JD parser → skill map → **feeds interview creation** |
| **DB** | three additive tables |
| **AI** | JD parsing reuses the resume-parse schema path; **never invents company facts** |
| **Security** | JD text is untrusted data — fenced like resume text |

**Acceptance:** a JD-driven interview targets ≥ 3 skills the JD names **and** ≥ 1 skill the resume
claims.

**Tests:** JD→skill extraction · "no invented company requirement" · tenant isolation.

---

## 6. C5 — Complete placement simulation — ⚪

> **Priority:** P6 · **Status:** class **6 (missing)** — `Interview.phase` exists but is unused
> **Complexity:** L · **Deps:** B1, C1, C3, C4

### 6.1 Scope

An orchestrator chaining **aptitude → coding → technical → HR (+ GD)** into one timed run with one
combined report, where each stage remains individually inspectable.

| Layer | Change |
| --- | --- |
| **Frontend** | `/dashboard/simulation` — one timed run, one report |
| **Backend** | orchestrator state machine; `Interview.phase` finally used (`baseline`/`practice`/`final`); combined report clearly separating each stage's score |
| **Security/fairness** | no cross-stage score leaking; fairness rules unchanged; per-stage disclaimers |

**Acceptance:** a simulation completes end to end and produces one report; each stage is inspectable.

**Tests:** orchestrator state-machine · combined-report test · per-stage fairness test.

---

## 7. Phase C scoreboard

| Slice | State | Class | Blocker |
| --- | --- | --- | --- |
| C1 Coding/DSA | ⚪ | 2 | **Judge0 unverified** |
| C2 Core CS | ⚪ | 3 | Content authorship |
| C3 Aptitude practice | ⚪ | 2 | — |
| C4 Company/JD | ⚪ | 6 | B2 |
| C5 Simulation | ⚪ | 6 | C1, C3, C4 |

**Phase C is 0% complete (0 of 5).**

---

## 8. Recommended order inside this phase

1. **C3** first — small (S), no dependencies, improves an existing workflow immediately.
2. **C1** — only after the Judge0 contract test is green.
3. **C2** — after C1's content model exists.
4. **C4** — after B2, because JD targeting needs project evidence to be useful.
5. **C5** last — it depends on C1, C3 and C4.

---

## 9. What this phase must not do

* **Not** add an in-process code sandbox "just for local testing".
* **Not** bypass the content gate to make a demo look full.
* **Not** invent company requirements or question sets — that is fabricated content.
* **Not** start before Phase B's B3 lands, unless the owner explicitly re-prioritises.
