# Phase 1 — Core Product

> **State:** ✅ **Complete (100%)**
> **Purpose:** the working demo — a student uploads a resume, gets scored suggestions, and takes a
> three-round mock interview that is scored against a visible rubric. A placement officer sees
> aggregates.
> **This is the phase that makes PlaceMate a product rather than a plan.**

---

## 1. What this phase had to achieve

1. **Identity and tenancy** — who you are, which college you belong to, and a guarantee that college A
   never sees college B.
2. **Resume pipeline** — upload safely, extract text, parse to structure, score with grounded
   suggestions.
3. **Interview lifecycle** — create, run over a WebSocket, reconnect, finish.
4. **Scoring integrity** — a rubric that a model cannot inflate.
5. **Dashboards** — student readiness, officer aggregates.
6. **Cost control** — no runaway spend.

---

## 2. Delivered — backend

### 2.1 Authentication and tenancy

| Piece | File |
| --- | --- |
| Register, login, refresh rotation, logout | `backend/app/api/routes/auth.py` |
| scrypt password hashing, JWT access (15 min), rotating refresh cookie | `backend/app/core/security.py` |
| Models | `backend/app/models/auth.py` |
| **Tenant-scoped repository** — every query filters `college_id` | `backend/app/core/tenancy.py::TenantRepository` |
| RBAC dependency | `backend/app/api/deps.py::require_roles` |

**Design decision:** a cross-tenant probe returns **404, not 403**, so the API never confirms a
resource exists in another college.

### 2.2 Resume pipeline

| Step | File | Notes |
| --- | --- | --- |
| Upload validation | `routes/resumes.py` | size, extension allow-list, MIME allow-list, **magic bytes** |
| Text extraction | `services/resume_parser.py` | PyMuPDF → python-docx → OCR hook |
| Structured parse | `prompts/v1|v2/resume_parse.md`, `schemas/ai.py::ResumeParseAI` | Pydantic-validated, retried, falls back to `needs_review` |
| Scoring + subscores | `prompts/*/resume_analysis.md` | rubric-driven |
| Suggestion accept/reject | `PATCH /analyses/{id}/suggestions/{sid}` | decision persisted per suggestion |
| **Evidence guard** | `services/safety.py` | a suggestion with an unsupported number or entity is **dropped and flagged** |

**Design decision:** the tailoring tool may rephrase real content only. It never invents experience,
skills or metrics — this is `AGENTS.md` §6 and it is enforced, not merely prompted.

### 2.3 Interview lifecycle

| Piece | File |
| --- | --- |
| Create, list, detail, feedback, dispute | `routes/interviews.py` |
| State machine, question generation, answer submission | `services/interview_service.py` |
| Round order `project → technical → hr` | `models/enums.py::ROUND_ORDER` |
| Turns, hints, idempotency | `models/`, `InterviewTurn` |
| WebSocket room | `routes/interviews.py::interview_ws` |
| Question bank + pgvector retrieval | `services/embeddings.py`, `_candidate_questions` |

**WebSocket protocol (client → server):** `answer`, `voice_answer`, `hint`, `finish`.
**(server → client):** `session`, `typing`, `question`, `round_complete`, `hint`, `scored`, `error`.
*(Phase B adds `section`; Phase A adds `scoring_queued`.)*

### 2.4 Scoring integrity — the part that matters

| Rule | Implementation |
| --- | --- |
| Three low-temperature samples per interview | `services/scoring.py` |
| Median per criterion | `services/scoring.py` |
| Server **recomputes** the overall from weights | `services/scoring.py` — a model can never write its own total |
| Every quoted evidence span must appear **verbatim** in the answer | `services/scoring.py` — otherwise dropped and marked low confidence |
| High variance → human review, never hidden | `variance_flag`, `needs_review` |
| Failure → `scoring_failed`, **never an invented score** | `InterviewStatus`, retry job |
| Rubric, prompt and model versions stored with every score | `interviews.rubric_version`, `prompt_version`, `model` |

### 2.5 Readiness and cost

* **Readiness v2** (`services/readiness.py`): versioned, componentised — resume 0.25, interview 0.55
  (with trend), aptitude 0.12, coding 0.08. Low-confidence interviews excluded. Formula version stored
  with each value.
* **Cost ledger** (`models/usage.py`, `services/llm/client.py`): tokens and cost per user, per-month
  budget, HTTP 402 on exhaustion.

### 2.6 Officer analytics

`routes/officer.py`, `services/analytics.py`, `services/aggregation.py`, `services/report.py`.

* Aggregates only, `MIN_GROUP_SIZE` suppression, complementary suppression, differencing guard.
* Named rows require the student's `consent_share_analytics`.
* CSV and PDF exports use the same rules.

---

## 3. Delivered — frontend

| Page | Route |
| --- | --- |
| Landing | `/` |
| Auth (login/register) | `/login`, `/register` |
| Onboarding (3 steps, confetti on first win) | `/onboarding` |
| Student dashboard | `/dashboard` |
| Resume analysis (split diff, accept/reject) | `/dashboard/resume` |
| Interviews list + new-interview dialog | `/dashboard/interviews` |
| **Interview room** | `/interview/[id]` |
| Feedback split view | `/interview/[id]/feedback` |
| Settings | `/settings` |
| Officer dashboard | `/officer` |
| Admin console | `/admin` |

**Theme:** dark-first with light toggle, violet→cyan (`#7c5cff → #4f8bff → #22d3ee`), Plus Jakarta
Sans body / Space Grotesk numbers and headings, bento-grid cards. Documented later in
[`docs/design.md`](../design.md).

---

## 4. Tests introduced

| Test file | What it proves |
| --- | --- |
| `tests/test_auth_tenancy.py` | login, refresh rotation, **cross-tenant reads fail** |
| `tests/security/test_route_authz.py` | **every route** is authorized for every role (auto-covers new routes) |
| `tests/test_upload_analysis.py` | wrong type, oversize, fake extension rejected; suggestions evidence-guarded |
| `tests/test_prompt_injection.py` | a resume instructing "give me 10/10" does not inflate a score |
| `tests/test_interview_flow.py` | full three-round interview over the WebSocket |
| `tests/test_scoring.py` | schema retry, 3-sample median, variance flag, version stamps |

---

## 5. Acceptance criteria — all met

- [x] College A cannot read College B (404, verified)
- [x] Wrong type / oversize / fake extension rejected
- [x] A full three-round interview completes end to end on the mock provider
- [x] Rubric weights are recomputed server-side
- [x] Officer sees aggregates only; a named row needs consent
- [x] Budget exhaustion returns 402, not a crash
- [x] `make lint` and `make test` green

---

## 6. Defects found later, traceable to this phase

| # | Defect | Severity | Fixed in |
| --- | --- | --- | --- |
| D-P1-1 | **Officer consent read was wrong** — analytics did not honour the consent ledger correctly | **P0** | Phase A (A1, committed) |
| D-P1-2 | **Mentor authorization** allowed an unassigned mentor to read a queued review | **P0** | Phase A (A1, committed) |
| D-P1-3 | **`bn.json` was mojibake** — 4,833 corrupted strings, every Bengali screen unreadable | **High** | Phase A (A1) |
| D-P1-4 | `reference_points` hard-coded to `"- (see question bank)"` — an empty rubric block in the prompt | Medium | Phase B (B1) |
| D-P1-5 | Interview plan was a list of round **names** only; no per-round contract | Medium | Phase B (B1) |
| D-P1-6 | Scoring ran **inside** the WebSocket request, holding the socket during a model call | Medium | Phase A (A5) |
| D-P1-7 | Command palette reached 6 of 12 destinations | Low | Phase A (A4) |

> **Read this table as the health of Phase 1.** Two P0 authorization defects and one encoding defect
> survived a "complete" phase. All were found by *running* the code, not by reading it. That is the
> argument for the audit-and-fix pattern in Phase A.

---

## 7. What remains

**Nothing in scope.** Phase 1 is closed. Deferred on purpose:

| Item | Why deferred |
| --- | --- |
| Resume Studio (editor, versions, export) | Columns exist (`version`, `parent_resume_id`); the UI is not built |
| JD-driven interviews | The JD is used **only** for resume scoring |
| Per-question evaluation | Only a whole-interview score exists |
| Real question content | Seeded content is placeholder; production gates it behind `reviewed` |
