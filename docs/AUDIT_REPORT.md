# PlaceMate — Detailed Implementation Audit Report

> **Type:** repository audit. No new behaviour was specified here.
> **Date:** 2026-11-18 · **Branch:** `main` · **HEAD:** `171580f`
> **Authority:** `AGENTS.md`. This file records findings; it does not compete with it.
> **Companions:** [`ROADMAP.md`](ROADMAP.md) · [`RISKS.md`](RISKS.md) · [`FIRST_SLICE.md`](FIRST_SLICE.md)
> **Supersedes:** nothing. `docs/EVOLUTION_AUDIT.md` remains the long-form working note; this is
> the consolidated report.

---

## 0. Executive summary

PlaceMate is **substantially built and unusually well governed for its stage**. Authentication,
multi-tenancy, authorization, the interview lifecycle, scoring integrity, privacy and production
guards are real and covered by tests — not described and hoped for.

The gap is **not breadth of plumbing; it is depth of the signature feature.**

> The interview **lifecycle** is complete and well engineered.
> The interview **intellect** is thin.

A student today gets three questions per round retrieved from a reviewed bank. They do not get an
interviewer that notices an unsupported claim, asks why a metric is credible, or probes the
architecture of the project on their resume. `AGENTS.md` §15 names exactly that capability as the
differentiator, so closing it is the highest-value work available — ahead of new pages.

**Two immediate, non-negotiable items come before any feature work:**

1. **R1 — the P0 security fixes are uncommitted.** 57 modified + 13 untracked files, **0 commits and
   0 tags** since `171580f`. If this working tree is lost, the mentor-authorization fix and the
   officer-consent fix are lost with it.
2. **R2 — `CLAUDE.md` has drifted from `AGENTS.md`.** *(Status changed mid-audit — see §1.3.)*

---

## 1. Repository and governance state

### 1.1 Measured structure

| Measure | Value |
| --- | --- |
| Backend route modules | 16 — `account, admin, assessments, auth, config, dashboard, gd, integrity, interviews, officer, privacy, resumes, reviews, roadmap, tracks, voice` |
| SQLAlchemy model modules | 15 |
| Service modules | 29 (+ `interview_planner.py` added this cycle) |
| Alembic migrations | 3 — head `b1c4e7a90d21` |
| Frontend pages | 22 |
| Backend tests | 344 passing |
| Frontend tests | 21 passing (3 files) |

### 1.2 Governing documents

| Document | State |
| --- | --- |
| `AGENTS.md` | Current and authoritative. §15 = product vision, P0–P8, technical-interview requirements. |
| `CLAUDE.md` | **Was drifted** (9,304 B, §15 missing). **Now byte-identical** to `AGENTS.md` (13,913 B). |
| `README.md` | Accurate — verified at route/page level; claims match code. |
| `ARCHITECTURE.md` | Current for Phases 1–2. ADRs 001–010 are **inline in §8**. |
| `PLANNING.md` | Phase 2 relabelled correctly; **Phase 3 status is stale** — still says B1 is "pending approval". |
| `WORKING.md` | Current and accurate for Phases 1–2. |
| `SECURITY.md` / `SECURITY_CHECKLIST.md` | Present; Phase 2 review in `docs/security-review-phase2.md`. |
| `CHECKLIST.md` | Present. |
| `docs/PROJECT_MAP.md` | Current; updated when modules were added. |
| `docs/BACKLOG.md` | Current; A1/A4/B1 rows closed. |

### 1.3 Documents that do **not** exist (reported, not invented)

| Missing | Referenced by | Reality |
| --- | --- | --- |
| **`docs/design.md`** | `AGENTS.md` §8 — "Tokens live in `docs/design.md`" | Tokens live in `frontend/tailwind.config.ts` + `frontend/src/app/globals.css`. |
| **`docs/adr/`** | `AGENTS.md` §3 and §4.5 | No folder. ADRs are inline in `ARCHITECTURE.md` §8; **no ADR exists for the interview-plan decisions.** |

### 1.4 Working-tree state

* **57 modified, 13 untracked, 0 commits, 0 tags** since `171580f`.
* Holds: the P0 mentor-authz fix, the officer-consent read fix, all of slice B1, and a Bengali
  translation repair.
* **Risk:** this is the single most dangerous fact in the repository (§`RISKS.md` R1).

---

## 2. Implementation status — every major module

**Vocabulary:** **1** verified · **2** needs improvement · **3** partial · **4** mock/placeholder ·
**5** documented only · **6** missing · **7** broken/blocked.

> A module is only **1** if it works end to end **and** is covered by a test. Documentation does not
> earn a 1. Where something was described in a prompt but never written in code, it is a 5.

### 2.1 Platform, data, security

| Module | Class | Files / routes / tables | Tests | Evidence notes |
| --- | --- | --- |
| Auth, sessions, refresh rotation, scrypt | **1** | `routes/auth.py`, `core/security.py`, `models/auth.py` | `test_auth_tenancy.py` | Rotating refresh cookie; Origin checked on refresh/logout. |
| Multi-tenancy | **1** | `core/tenancy.py::TenantRepository`; `college_id` on every model | `security/test_route_authz.py`, `test_auth_tenancy.py` | Cross-tenant probe returns 404, not 403 — no existence leak. |
| RBAC (student/officer/admin/mentor/faculty) | **1** | `api/deps.py::require_roles` | `security/test_route_authz.py` | Route-by-route test covers new routes automatically. |
| Feature flags + kill switches | **2** | `core/config.py`, `core/flags.py`, `routes/config.py`, `lib/flags.ts` | — | **Two sources of truth**; `STUDY_ENABLED` is dangling (read by nothing). |
| Rate limiting, CORS, headers, PII-redacted logs, audit log | **1** | `core/ratelimit.py`, `main.py`, `core/logging.py`, `services/audit.py` | — | — |
| Privacy: consent ledger, export, deletion, retention | **1** | `routes/privacy.py`, `routes/account.py`, `services/consent.py`, `services/privacy.py`, `models/compliance.py` | — | Officer consent read **was broken**; fixed in working tree. |
| Production guards | **1** | `core/config.py::assert_production_safe`, `main.py`, `make production-check` | — | Refuses mock LLM, demo login, default secrets, wildcard CORS, debug. |
| Migrations | **1** | `alembic/versions/` 0001 → 0002 → `b1c4e7a90d21` | — | Forward-only respected. B1 migration **had a defect** (§3.1). |
| CI | **2** | `.github/workflows/ci.yml` | — | Lint/typecheck/test/build only. **No Playwright, no secret scan, no a11y job.** |
| Background jobs (ARQ) | **3** | `workers/worker.py` | — | Scoring runs **synchronously in the WS request path**; queue exists but is not the default. |
| Object storage | **1** | `services/storage.py` | — | ADR-009. |

### 2.2 Resume and career preparation

| Module | Class | Files | Notes |
| --- | --- | --- | --- |
| Upload validation (ext, MIME, magic bytes, size) | **1** | `services/resume_parser.py`, `routes/resumes.py`, `test_upload_analysis.py` | — |
| Text extraction PDF/DOCX + OCR hook | **2** | `services/resume_parser.py` | Tesseract binary not shipped; scanned PDFs degrade to `needs_review`. |
| Structured parse (Pydantic, retry, fallback) | **1** | `prompts/v1|v2/resume_parse.md`, `schemas/ai.py` | — |
| Resume score + diffs + evidence guard | **1** | `prompts/*/resume_analysis.md`, `services/safety.py` | Unsupported suggestions dropped and flagged. |
| **Resume Studio** (editor, versions, export) | **3** | `models/resume.py` (`version`, `parent_resume_id`) | Columns exist; **no edit/version UI, no PDF/DOCX export, no apply-suggestion-to-draft**. |
| JD-based tailoring | **2** | `ResumeAnalysis.job_description` | JD used **only** for resume scoring; **never drives an interview**. |

### 2.3 Interviews — the signature feature

| Module | Class | Files | Notes |
| --- | --- | --- | --- |
| Creation, state machine, 3 rounds | **1** | `routes/interviews.py`, `services/interview_service.py`, `models/enums.py::ROUND_ORDER` | — |
| WebSocket room, typing, hints, reconnect, idempotent answers | **1** | `routes/interviews.py` (WS), `test_interview_flow.py` | — |
| Question-bank grounding (pgvector, reviewed-only in prod) | **1** | `services/embeddings.py`, `_candidate_questions` | — |
| Contracted interview plan | **2 → 1 behind flag** | `services/interview_planner.py`, `interviews.plan` | B1: ordered sections with dimension, depth, slots, probe budget. **Flag off by default.** |
| **Adaptive follow-ups** | **2 (thin)** | `interview_service.submit_answer` | Was: `round == project and word_count < 150`, max 2. Now section-budgeted, but still **not substance-aware**. |
| Project deep-dive | **3** | `_pick_probe()`, `_project_names()`, `_project_evidence()` | First project only, as a flat string. **Not structured per-project evidence.** |
| Technical depth (architecture, DB/API, security, debugging, perf, scaling, system design) | **3** | prompt text + `questions.dimension` | B1 adds dimension **targeting**; supply still depends on bank coverage. |
| System design interview | **5** | mentioned in `AGENTS.md` §15 | No dedicated round; only a `system_design` focus section. |
| HR / behavioural | **2** | `Round.HR` | HR focus exists; no STAR probing, no competency coverage. |
| Company / JD-specific preparation | **6** | grep: no `company` module | `PlacementOutcome.company` is analytics-only. |
| Complete placement simulation | **6** | `Interview.phase` unused | No orchestrator, no single-run report. |
| Voice mode | **4** | `routes/voice.py`, `providers/stt|tts`, `voice-recorder.tsx` | Real adapters, **never run against a live project**. |

### 2.4 Scoring, evaluation, fairness

| Module | Class | Files | Notes |
| --- | --- | --- | --- |
| 3-sample median, schema validation, server-recomputed overall | **1** | `services/scoring.py`, `test_scoring.py` | — |
| Verbatim evidence guard, low-confidence, variance + second judge | **1** | `services/scoring.py`, `docs/rubric.md` | — |
| Rubric v2 (5 criteria), anchors, track weights | **1** | `services/defaults.py`, `models/rubric.py` | Anchors seeded; **no admin editor**. |
| **Per-question / per-turn evaluation** | **5** | — | Only a whole-interview score. No "which answer lost points". |
| Model-answer feedback | **6** | `QuestionBank.ideal_answer` exists | **Never surfaced to the student.** |
| Human (mentor) review, blind scoring, separate tables | **1** | `services/mentors.py`, `models/human.py`, `test_human_review_blind.py` | P0 authz defect fixed in working tree. |
| Peer rounds | **1** | `services/mentors.py`, `models/human.py` | `counts_toward_readiness=False` enforced. |
| Simulated peers in a spoken room | **6** | — | Question cards + structured feedback only. |

### 2.5 Learning and assessment

| Module | Class | Files | Notes |
| --- | --- | --- | --- |
| Aptitude assessments (timed, graded) | **1** | `routes/assessments.py`, `services/assessments.py` | Seeded items are demo content. |
| Coding / DSA | **2** | `providers/sandbox`, Judge0 profile, `coding-playground.tsx` | Execution correctly isolated. **4 problems, no topic tree, no editorial, Judge0 untested in CI.** |
| Core CS learning | **3** | `services/content.py` (12 links) | Resource list, not a study surface. No lessons/quizzes. |
| Group discussion | **1** | `routes/gd.py`, `prompts/v2/gd_*.md` | Same scoring pipeline. |
| Assessment integrity | **1** | `routes/integrity.py`, `services/integrity.py` | Correctly metadata-only. |
| Deterministic roadmap planner | **1** | `services/roadmap_planner.py`, `test_tracks_roadmap.py` | Content depth is seed data. |
| Roadmap fed by interview weaknesses | **2** | `services/roadmap.py` | Planner input is proficiency, **not** scored rubric weaknesses. |

### 2.6 Dashboards, analytics, administration

| Module | Class | Files | Notes |
| --- | --- | --- | --- |
| Student dashboard | **1** | `routes/dashboard.py`, `services/readiness.py`, `dashboard/page.tsx` | Readiness, radar, streak/XP, next best action. |
| Officer analytics | **1** | `routes/officer.py`, `services/aggregation.py`, `services/report.py` | `MIN_GROUP_SIZE`, suppression, differencing guard. |
| **Admin console** | **3** | `routes/admin.py` complete; `admin/page.tsx` covers ~4 of 10 capabilities | **No UI for content gate, settings, review queues, calibration sets, anchors.** Blocks the content pipeline a pilot needs. |
| Mentor console | **1** | `mentor/page.tsx`, `routes/reviews.py` | Onboarding, conduct, conflicts, blind review. |
| Student performance analytics | **2** | dashboard `history` | No per-criterion trend, no branch comparison. |

### 2.7 Frontend

| Area | Class | Notes |
| --- | --- | --- |
| 22 pages, all wired to a real route or a disabled/flag state | **1** | No dead pages. |
| Navigation (sidebar, mobile, ⌘K) | **2** | **Command palette reaches only 6 destinations** — roadmap, tracks, tests, GD, peer, sessions, mentor, privacy missing. |
| Theme / tokens | **1** | Violet→cyan, Plus Jakarta Sans / Space Grotesk, dark-first. **Preserved — not touched.** |
| i18n (en/hi/bn) | **2 → 1** | `bn.json` **was mojibake** (4,833 corrupted strings); repaired, guarded by a test. Duplicate files removed. |
| PWA, skeletons, empty states, reduced motion | **1** | — |
| Vision areas (Coding, Core CS, HR, Company, Simulation, Projects) | **6** | No pages, no nav. |

---

## 3. Defects found during this audit

These were found by running the code, not by reading it.

### 3.1 Confirmed defects

| # | Defect | Severity | Status |
| --- | --- | --- | --- |
| D1 | **B1 migration added `NOT NULL` columns with no `server_default`** — would fail on any database that already had rows | **High** | **Fixed** (defaults `'{}'`, `'general'`; verified on empty + populated schemas) |
| D2 | **`bn.json` was mojibake** — every Bengali screen rendered unreadable text (`à¦†à¦ªà¦¨à¦¾à¦°`) | **High** | **Fixed**; test added |
| D3 | Planned rounds still capped by the legacy 3/3/2 budget, silently dropping declared sections | Medium | **Fixed** |
| D4 | Mock interviewer repeated questions verbatim across sections | Medium | **Fixed** |
| D5 | WS emitted `section` only on round change — dimension changes inside a round invisible | Medium | **Fixed** |
| D6 | Probe budget not charged to the section that authorized it | Medium | **Fixed** |
| D7 | `CLAUDE.md` drifted from `AGENTS.md` (§15 missing) | Medium | **Fixed**; parity test added |
| D8 | Duplicate `phase2.*.json` files | Low | **Removed** (Bengali copy used to repair `bn.json` first) |

### 3.2 Defects still open

| # | Defect | Severity | Where |
| --- | --- | --- | --- |
| O1 | **Uncommitted P0 security fixes** | **High** | working tree |
| O2 | Admin UI cannot approve unreviewed questions / edit anchors | Medium | `/admin` |
| O3 | Two flag sources; `STUDY_ENABLED` does nothing | Medium | `core/config.py` |
| O4 | Command palette incomplete | Low | `command-palette.tsx` |
| O5 | Scoring runs synchronously in the WS path | Medium | `interview_service` |
| O6 | Judge0 + live STT/TTS untested in CI | Low | providers |
| O7 | `docs/design.md` absent; `docs/adr/` absent | Low | docs |
| O8 | `PLANNING.md` Phase 3 status stale | Low | docs |

---

## 4. Verification evidence

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `pytest -q` | **344 passed**, 10 warnings, 66 s |
| Backend lint | `ruff check .` / `ruff format --check .` | clean |
| Backend types | `mypy app` | clean, 104 files |
| Frontend types | `npm run typecheck` | clean |
| Frontend lint/format | `npm run lint` / `prettier --check` | clean (1 pre-existing warning) |
| Frontend tests | `npm run test -- --run` | **21 passed** (3 files) |
| Build | `npm run build` | succeeds, 22 routes |
| Migration (empty DB) | `alembic upgrade head` | succeeds; defaults correct |
| Migration (populated DB) | downgrade → seed rows → upgrade | succeeds |
| Playwright e2e | — | **not run this audit** |
| Secret scan | — | **not present in CI** |

---

## 5. Documentation-vs-implementation honesty check

Documentation that **overstates** reality — all corrected or logged:

1. ~~`PLANNING.md` "Phase 2 — backlog (not built here)"~~ — corrected earlier; Phase 3 status still stale.
2. **`AGENTS.md` §8 points at `docs/design.md`, which does not exist.** Still true.
3. ~~`SETUP.md` listed 14 flags of 19~~ — corrected; full list now documented.
4. **`AGENTS.md` §15 calls the technical interview the signature feature.** The lifecycle exists;
   the *intellect* does not. **Marketing copy must not claim "adaptive interviewing" until slice
   B3 lands.**

Everything else checked out: no page exists without a workflow, no claimed endpoint is absent.
