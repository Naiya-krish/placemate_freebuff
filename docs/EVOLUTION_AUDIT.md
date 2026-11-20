# PlaceMate — evolution audit and roadmap

> **Task type:** repository audit and planning only. No product code was changed.
> **Date:** 2026-11-18 · **Baseline commit:** `171580f` (with uncommitted working-tree changes, see §1.3)
> **Authority:** `AGENTS.md` (the engineering authority). This file records findings; it does not
> replace or compete with `AGENTS.md`, `ARCHITECTURE.md`, `PLANNING.md`, `WORKING.md`, `SECURITY.md`.

---

## 0. How to read this document

| Section | What it answers |
| --- | --- |
| §1 Documents and repository state | Which governing documents exist, which are stale, what the working tree looks like |
| §2 Implementation status report | Every major module classified 1–7, with files, routes, tables and tests |
| §3 Product and architecture gap analysis | What the full PlaceMate vision needs that the code does not do yet |
| §4 Prioritised, dependency-aware roadmap | Slices with priority, value, changes, DB/AI/security impact, acceptance criteria, tests |
| §5 Frontend guidance | What must be added, and what must not be touched |
| §6 Risks | Bugs, security and product risks found during the audit |
| §7 Recommended first slice | The single next slice and why it is first |

**Status vocabulary (from the task brief):**

1. **Fully implemented and verified** — works end to end, covered by tests, no known defect.
2. **Implemented but requiring improvement** — works, but has a real, located weakness.
3. **Partially implemented** — some layers exist, the workflow is incomplete.
4. **Mocked or placeholder data** — runs only against mocks/seed data.
5. **Documented but not implemented** — described in docs/prompts with no code.
6. **Missing** — no code and no doc, or only a nav stub.
7. **Broken or blocked** — fails, or cannot be finished without a decision/credential.

---

## 1. Governing documents and repository state

### 1.1 Documents read

| Document | State |
| --- | --- |
| `AGENTS.md` (266 lines) | **Current and authoritative.** §15 holds the product vision, priorities P0–P8 and the technical-interview requirements. |
| `CLAUDE.md` (127 lines) | **DRIFTED — not identical to `AGENTS.md`.** Same text as `AGENTS.md` §1–§14 but §15 (Product Vision, 140 lines) is missing. `AGENTS.md` is the source of truth, so nothing is lost, but AGENTS §"Keep AGENTS.md and CLAUDE.md identical" is violated. Must be fixed by copying `AGENTS.md` to `CLAUDE.md` (a documentation-only change, no behaviour). |
| `README.md` | Current. Claims Phase 2 complete behind flags; verified accurate at route/page level (§2). |
| `ARCHITECTURE.md` | Current for Phase 1 + Phase 2; ADR-001 … ADR-010 inline (no `docs/adr/` folder exists). |
| `PLANNING.md` | **Stale.** Phase 1 marked done, "Phase 2 — backlog (not built here)" is out of date (Phase 2 *is* built), no Phase 3 plan for the product vision. |
| `WORKING.md` | Current and accurate for Phases 1–2 (verified against code). |
| `SECURITY.md`, `SECURITY_CHECKLIST.md` | Present; Phase 2 review in `docs/security-review-phase2.md`. |
| `CHECKLIST.md` | Present. |
| `docs/PROJECT_MAP.md` | Current (routes, services, 65 tables, pages). Understates what is *not* built (§2). |
| `docs/BACKLOG.md` | Current gap list, but predates the product-vision requirements (§15 of `AGENTS.md`). |
| `docs/api.md`, `database.md`, `deployment.md`, `prompts.md`, `rubric.md`, `readiness.md`, `DATA_INVENTORY.md` | Present. `rubric.md` is accurate (v2, 5 criteria). |
| `docs/design.md` (referenced by `AGENTS.md` §8 "Tokens live in `docs/design.md`") | **MISSING.** Tokens actually live in `frontend/tailwind.config.ts` and `frontend/src/app/globals.css`. |
| `docs/adr/` (referenced by `AGENTS.md` §4.5 and §3) | **MISSING as a folder**; ADRs are inline in `ARCHITECTURE.md` §8. |
| `SETUP.md`, `CHANGES.md` (untracked) | Present at repo root, uncommitted. |
| `placemate-launch-pack/*` (14 files, `AGENTS.md` modified/untracked) | A separate launch-prompt pack that duplicates instruction documents. Per the task rules ("do not create competing engineering instruction documents") it is **not** treated as authority and must not be extended. |

### 1.2 Baseline check results (this audit, Python 3.12.10, Node 24.21)

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `cd backend; $env:PYTHONPATH="."; ..\.venv\Scripts\python.exe -m pytest -q` | **319 passed**, 10 warnings, 35.2 s |
| Frontend types | `cd frontend; npm run typecheck` | **exit 0** (clean) |
| Frontend unit tests | `npm run test -- --run` | **11 passed** (2 files) |
| Lint / mypy / format | not re-run in this audit | *Unverified here.* `CHANGES.md` reports them green in the previous pass; re-run `make lint` before the next slice. |

### 1.3 Working-tree state (`git status`)

32 modified + 10 untracked paths; **no commits since `171580f`**. Materially:

* Backend source modified: `services/mentors.py` (P0 authz fix — unassigned mentor), `services/analytics.py` (consent read fix), `core/tenancy.py`, `routes/admin.py` (typing), two lint fixes.
* `AGENTS.md` rewritten (now has §15); `CLAUDE.md` edited (drifted).
* Frontend: Prettier-only reflows in 13 files.
* New: `backend/smoke_check.py`, `SETUP.md`, `CHANGES.md`, `frontend/src/messages/phase2.{en,hi,bn}.json`.

**Risk:** the P0 security fix and the consent fix exist only in the working tree. If this tree is lost, the two real defects return. **Recommendation:** commit (or stash to a branch) before the next slice starts.

---

## 2. Implementation status report

Legend: **1** verified · **2** needs improvement · **3** partial · **4** mocked/placeholder · **5** documented only · **6** missing · **7** broken/blocked.

### 2.1 Platform, data and security

| Module | Status | Evidence (files / routes / tables / tests) | Notes |
| --- | --- | --- | --- |
| Auth, sessions, refresh rotation, scrypt | **1** | `routes/auth.py`, `core/security.py`, `models/auth.py`, `tests/test_auth_tenancy.py` | Rotating refresh cookie, Origin check on refresh/logout. |
| Multi-tenancy | **1** | `core/tenancy.py::TenantRepository`, every model's `college_id`, `tests/security/test_route_authz.py` (enumerates all routes), `tests/test_auth_tenancy.py` | Cross-tenant probes return 404. |
| RBAC (student / officer / admin / mentor / faculty) | **1** | `api/deps.py::require_roles`, `tests/security/test_route_authz.py` | Route-by-route test is automatic for new routes. |
| Feature flags + kill switches | **2** | `core/config.py` (`feature_flags` dict + explicit booleans), `core/flags.py`, `routes/config.py`, `frontend/src/lib/flags.ts` | Two sources of truth for flags (`feature_flags` dict and per-flag booleans) reconciled only in `_defaults`; `STUDY_ENABLED` exists in flags/config but **no route, service or page uses it** (dangling flag). Worth a test that every flag in `FLAG_GROUPS` is referenced somewhere. |
| Rate limiting, CORS, headers, PII-redacted logs, audit log | **1** | `core/ratelimit.py`, `main.py`, `core/logging.py`, `services/audit.py` | — |
| Privacy: consent ledger, export, deletion, retention, legal pages | **1** | `routes/privacy.py`, `routes/account.py`, `services/consent.py`, `services/privacy.py`, `models/compliance.py` | Officer consent read was **broken** and is fixed in the working tree (`services/analytics.py`). |
| Production guards (`assert_production_safe`) | **1** | `core/config.py`, `main.py`, `make production-check` | Refuses mock provider, demo login, default secrets, wildcard CORS, debug. |
| Migrations | **1** | `backend/alembic/versions/` (0001 initial, 0002 phase2+launch) → head `616424cdc5cd` | Forward-only rule respected. |
| CI | **2** | `.github/workflows/ci.yml` | Backend lint/mypy/test + frontend lint/typecheck/test/build. **No** Playwright run, **no** secret scan, **no** axe/a11y job in CI. |
| Background jobs (ARQ) | **3** | `workers/worker.py`, cron for token revocation + abandoned interviews + scoring retry | Scoring runs synchronously in the WebSocket request path; the queue path exists but is not the default. |
| Object storage (S3 / local) | **1** | `services/storage.py`, ADR-009 | — |

### 2.2 Resume and career preparation

| Module | Status | Evidence | Notes |
| --- | --- | --- | --- |
| Upload validation (ext, MIME, magic bytes, size) | **1** | `services/resume_parser.py`, `routes/resumes.py`, `tests/test_upload_analysis.py` | — |
| Text extraction PDF/DOCX + OCR hook | **2** | `services/resume_parser.py` | Tesseract binary not shipped; scanned PDFs degrade to `needs_review` (already in `docs/BACKLOG.md`). |
| Structured parse (Pydantic, retry, fallback) | **1** | `prompts/v1|v2/resume_parse.md`, `schemas/ai.py::ResumeParseAI`, `services/llm/client.py` | — |
| Resume score + subscores + accept/reject diffs + evidence guard | **1** | `prompts/*/resume_analysis.md`, `services/safety.py`, `routes/resumes.py` (`PATCH /analyses/{id}/suggestions/{sid}`), `tests/test_upload_analysis.py` | Injection flags stored; model never writes the file. |
| Resume Studio (structured editor, multiple versions, export) | **3** | `models/resume.py` (`version`, `parent_resume_id`, `parsed_edited`), `routes/tracks.py` (bridge resume) | Columns exist for versions but there is **no edit/version UI**, no export (PDF/DOCX), no "apply suggestion to draft" flow. `AGENTS.md` lists "Resume Studio" as a required student area. |
| JD-based tailoring | **2** | `ResumeAnalysis.job_description`, analysis prompt | JD is used **only** for resume scoring. It is never used to drive an interview (see §3.2). |

### 2.3 Interviews (the signature feature)

| Module | Status | Evidence | Notes |
| --- | --- | --- | --- |
| Interview creation, state machine, 3 rounds | **1** | `routes/interviews.py::create`, `services/interview_service.py`, `models/enums.py::ROUND_ORDER` | `project` → `technical` → `hr`, 3/3/2 questions. |
| WebSocket room, typing indicator, hint (XP), reconnect replay, idempotent answers | **1** | `routes/interviews.py` (WS), `interview_service.submit_answer`, `tests/test_interview_flow.py` | — |
| Question bank grounding (pgvector, reviewed-only in production) | **1** | `services/embeddings.py`, `services/interview_service.py::_candidate_questions`, `models/question.py` | Bank rows carry `ideal_answer`, `key_points`, `reference_key_points`, `track_slugs`, `language`. |
| Contracted interview plan | **2** | `Interview.round_plan` (JSON), `phase`, `question_set` | `round_plan` is a list of round names only — there is no per-round contract (topic, depth, expected artefacts). `phase`/`question_set` exist but nothing consumes them for different interview types. |
| **Adaptive follow-ups** | **2 (thin)** | `interview_service.submit_answer`: `wants_followup = round == project and followups_asked < 2 and not last_question.is_followup and word_count < 150` | Follow-ups are gated on **round and answer length only**, capped at 2, and never triggered in technical/HR rounds. Answer *quality*, claimed technologies, or answer–question relevance are not considered. This is far below "adaptive AI interviewer that investigates unsupported claims". |
| Project deep-dive | **3** | `_pick_probe()`, `prompts/v2/interview_question.md`, `_project_names()` | Only the **first** project name is passed to the probe helper; project bullets/tech/architecture are not passed as structured context for probing. No coverage across the student's projects. |
| Technical depth (architecture, trade-offs, DB/API design, auth, debugging, performance, scalability, system design) | **3** | prompt text only | No question-bank taxonomy for these dimensions (`QuestionBank.topic` is free text like `technical`), no coverage planner, no rubric-side dimension for them. Depth depends entirely on retrieval luck. |
| System design interview | **5** | mentioned in `AGENTS.md` §15 and `content.py` resource list | No round, no bank content, no evaluation. |
| HR / behavioural | **2** | `Round.HR`, `interview_question.md` | 2 generic questions; no STAR probing, no competency coverage. |
| Company / JD-specific preparation | **6** | grep: no `company`, no JD→interview path | `PlacementOutcome.company` exists (analytics only). No company profiles, no JD parsing for interviews, no company question sets. |
| Complete placement simulation | **6** | `Interview.phase` (`practice`) unused | No orchestrator that chains aptitude → coding → technical → HR → GD and produces one report. |
| Voice mode | **4** | `routes/voice.py`, `providers/stt|tts`, `frontend/src/components/phase2/voice-recorder.tsx` | Real Google adapters exist but are untested against a live project; audio is never retained (by design). |

### 2.4 Scoring, evaluation and fairness

| Module | Status | Evidence | Notes |
| --- | --- | --- | --- |
| 3-sample median, schema validation, server-recomputed overall | **1** | `services/scoring.py`, `prompts/*/scoring.md`, `tests/test_scoring.py` | — |
| Verbatim evidence guard, low-confidence marking, variance/second judge | **1** | `services/scoring.py`, `docs/rubric.md` | — |
| Rubric v2 (5 criteria), anchors, track weight variants | **1** | `services/defaults.py`, `models/rubric.py`, `models/compliance.py::RubricAnchor`, `docs/rubric.md` | Anchors are seeded but have no admin editor (`docs/BACKLOG.md`). |
| Per-question / per-turn evaluation and analytics | **5** | — | Only a whole-interview score exists. No per-question score, no "which answer lost points", no dimension trend, no time-per-question analysis beyond `answer_seconds`. |
| Model answer feedback ("how a strong answer sounds") | **6** | `QuestionBank.ideal_answer` / `key_points` exist | Never surfaced to the student. |
| Human (mentor) review, blind scoring, separate tables | **1** | `services/mentors.py`, `models/human.py`, `tests/phase2/test_human_review_blind.py` | P0 authz defect (queued review readable) fixed in working tree. |
| Peer rounds (practice only, never readiness) | **1** | `services/mentors.py`, `routes/reviews.py`, `models/human.py` | `counts_toward_readiness=False` enforced. |
| Simulated peers in a live-call style room | **6** | — | Peers exchange question cards + structured feedback, not a spoken exchange (documented out of scope). |
| Placement simulation (multi-stage) | **6** | — | See above. |

### 2.5 Learning, practice and assessment

| Module | Status | Evidence | Notes |
| --- | --- | --- | --- |
| Aptitude assessments (timed, graded, batch) | **1** | `routes/assessments.py`, `services/assessments.py`, `models/assessment.py`, `tests/phase2/test_assessments_voice_gd.py` | Seeded items are demo data; real question content is a content task. |
| Coding practice / DSA | **2** | `routes/assessments.py` (coding run), `providers/sandbox`, Judge0 profile, `components/phase2/coding-playground.tsx` | Execution is correctly isolated (never in the API process). **But**: only 4 seeded problems, no DSA topic tree, no per-topic progression, no editorial/explanation for failures beyond `explain_answer`, Judge0 path untested in CI. No "DSA platform" as the vision requires. |
| Core CS learning resources | **3** | `services/content.py` (12 resources), `models/roadmap.py::LearningResource` | A resource list attached to roadmap skills, not a study surface; no lessons, no quizzes. |
| Group discussion | **1** | `routes/gd.py`, `prompts/v2/gd_*.md`, `models/` GD tables | AI moderator + participants; same scoring pipeline. |
| Assessments integrity (practice vs assessment, metadata-only signals) | **1** | `routes/integrity.py`, `services/integrity.py`, `models/` integrity tables | Correctly never captures clipboard/keystrokes/webcam. |
| Deterministic roadmap planner | **1** | `services/roadmap_planner.py`, `services/roadmap.py`, `models/roadmap.py`, `tests/phase2/test_tracks_roadmap.py` | Skill graph, prerequisites, time budget, deadline back-planning. Content depth is seed data. |
| Branch tracks + bridge resume | **1** | `services/tracks.py`, `routes/tracks.py`, `prompts/v2/bridge_resume.md` | — |
| Roadmap reflecting interview weaknesses | **2** | `services/roadmap.py` | Planner input is proficiency + profile, **not** the scored rubric weaknesses from interviews; the feedback screen's "improve weakest criterion" is a copy line, not a roadmap task. |

### 2.6 Dashboards and analytics

| Module | Status | Evidence | Notes |
| --- | --- | --- | --- |
| Student dashboard (readiness, radar, streak/XP/badges, next best action, history, budget) | **1** | `routes/dashboard.py`, `services/dashboard.py`, `services/readiness.py`, `frontend/src/app/dashboard/page.tsx` | One round trip; tested. |
| Officer analytics (aggregates, suppression, consent-gated rows, PDF, CSV) | **1** | `routes/officer.py`, `services/analytics.py`, `services/aggregation.py`, `services/report.py` | Consent bug fixed in working tree; `MIN_GROUP_SIZE` suppression + differencing guard. |
| Admin console (colleges, questions, rubrics, content gate, settings, queues, calibration sets) | **3** | `routes/admin.py` has **all** of it; `frontend/src/app/admin/page.tsx` calls only `overview`, `colleges`, `questions`, `rubrics` (+create/delete/activate) | **Content gate, settings, review queues, calibration sets, demo-data check have no UI.** Admins cannot approve unreviewed questions or edit anchors from the browser. This blocks the content pipeline the launch needs. |
| Mentor console | **1** | `frontend/src/app/mentor/page.tsx`, `routes/reviews.py` | Onboarding, conduct, calibration, conflicts, queue, blind review. |
| Student performance analytics (history, trends, per-criterion trend) | **2** | dashboard `history`, `readiness.ts` | No trend chart per criterion over time, no "compare to your branch (aggregate)", no export of own data beyond the privacy export. |
| Placement officer content administration (company/JD targeting, content approval) | **3** | see admin above | Question CRUD exists; no company/JD targeting fields, no bulk review. |

### 2.7 Frontend

| Area | Status | Evidence | Notes |
| --- | --- | --- | --- |
| Pages present (23 routes) | **1** | `frontend/src/app/**` — landing, auth, onboarding, dashboard, resume, interviews, room, feedback, roadmap, tracks, reviews, peer, sessions, tests, discussion, settings, privacy, officer, admin, mentor | Every page is wired to a real route or shows a disabled/flag state. |
| Navigation (sidebar, mobile bottom nav, command palette) | **2** | `components/app-shell.tsx`, `components/command-palette.tsx` | Sidebar/mobile nav are flag-aware. **Command palette is not** — it links only dashboard/resume/interviews/settings/officer/admin, so roadmap, tracks, tests, GD, peer, sessions, mentor, privacy are unreachable from ⌘K. |
| Theme / tokens | **1** | `tailwind.config.ts`, `globals.css`, ADR-010, violet→cyan `#7C5CFF → #22D3EE`, Plus Jakarta Sans / Space Grotesk, dark-first + light toggle | Preserve exactly. |
| i18n (en/hi/bn) | **2** | `messages/{en,hi,bn}.json` with `phase2` inline, `lib/i18n.test.ts` (parity, no empties, matching placeholders) | The three untracked `messages/phase2.*.json` files are **byte-identical duplicates** of the inline `phase2` key and are imported nowhere — dead files that will drift. Remove them or wire them, not both. |
| PWA, skeletons, empty states, reduced motion | **1** | `pwa-register.tsx`, `ui/skeleton.tsx`, `ui/empty-state.tsx`, orb respects `prefers-reduced-motion` | — |
| New vision areas | **6** | — | No pages or nav for Coding/DSA, Technical subjects, Core CS, HR prep hub, Company preparation, Placement simulation, Project interview centre. |

### 2.8 Documentation vs implementation honesty check

Verified that docs do **not** claim things the code lacks — with these exceptions:

1. `PLANNING.md` §3 still says "Phase 2 — backlog (not built here)" (Phase 2 is built).
2. `AGENTS.md` §8 points to `docs/design.md`, which does not exist.
3. `SETUP.md` §8 lists 14 flags as "every Phase 2 feature"; there are **20** in config (`I18N_ENABLED`, `STUDY_ENABLED`, `CONTENT_GATE_ENABLED`, `OCR_FALLBACK_ENABLED`, `SIGNUP_ENABLED`, `JUDGE0_ENABLED` are not in that list).
4. `README.md` line 23 ("Admin — question bank CRUD, rubric versions and activation") is true, but content-gate/settings UI is not claimed anywhere — good.

---

## 3. Product and architecture gap analysis

### 3.1 Vision → implementation matrix

| Vision area (`AGENTS.md` §15) | Priority | Have today | Missing to reach the vision |
| --- | --- | --- | --- |
| Overview & placement readiness | P0 | Student dashboard, readiness v2 | Link readiness components to *actionable* next steps per weakness |
| Resume Studio | P1 | Upload, score, diffs, accept/reject | Structured editor, versions UI, apply-edit draft, export, JD library |
| Advanced technical interviews | **P1** | 3-round text interview, bank grounding, thin follow-ups | Interview plan/contracts, dimension coverage, **adaptive probing on substance**, per-question evaluation, model answers |
| Project-based interviews | **P1** | First-project name + generic probe | Structured project context (architecture, stack, DB, APIs, security, deployment, tests, limits, trade-offs), multi-project coverage, claim verification, "never assume ownership" |
| Adaptive AI interviewer | **P1** | Length-gated follow-up in project round only | Answer-classification (claim / unsupported / wrong / shallow), contradiction detection, depth escalation, hypothesis-labeled scenarios |
| Interview evaluation & analytics | P1 | Whole-interview rubric score, variance, evidence | Per-question scoring, dimension breakdown, trend, "lost points here", strong-answer comparison |
| DSA & coding platform | P2 | Coding attempts in a sandbox, 4 problems | Topic tree, difficulty ladder, progressive hints, editorials, run/submit UX, Judge0 verified in CI |
| Core CS learning | P2 | 12 resource links | Subject pages (OS, DBMS, CN, OOP, DS, Algo), notes, quizzes tied to roadmap skills |
| Aptitude preparation | P3 | Timed aptitude tests, batches | Topic practice, explanations per question, drill mode |
| HR & behavioural | P4 | 2 HR questions | Competency bank, STAR probing, answer library, company values |
| Company & JD preparation | P5 | JD used only for resume | Company profiles, JD parser → skill/competency map → targeted interview, company question sets |
| Placement simulation | P6 | none | Orchestrator: aptitude → coding → technical → HR (+GD) in one timed run, one report |
| Personalised roadmap | P8 | Deterministic planner (seed content) | Feed scored weaknesses automatically, re-plan after each interview, content that is real |
| Peer & mentor interviews | P7 | Peer rounds (cards), mentor blind review, live slots | Simulated-peer room (optional), richer peer feedback transcript |
| Officer dashboard | P1 | Aggregates, suppression, PDF/CSV | Skill-gap drill-down by dimension, intervention tracking, content approval |
| Administration | P1 | Full API | UI for content gate, settings, queues, anchors, company/JD content, bulk review |
| Security, privacy, production | **P0** | Strong Phase 1–2 posture | MFA enrolment UI, CI secret scan + a11y + e2e, dead-flag test |

### 3.2 The differentiator, examined

`AGENTS.md` §15 names **"realistic, adaptive, project-based technical interviews"** as the signature
feature. Measured against the wording of that section, today's implementation:

| Requirement (verbatim intent) | Today |
| --- | --- |
| Conceptual questions | Yes — bank rows retrieved by role/topic |
| Project architecture / stack / DB / API design / auth / security / debugging / performance / scalability / real-world scenarios / system design / practical implementation | **Only if** the retrieved bank row happens to cover it; `QuestionBank.topic` is a coarse string and `reference_points` is hard-coded to `"- (see question bank)"` in `interview_service.generate_question` |
| Adaptive follow-ups | Length-gated, project round only, max 2, no claim analysis |
| Investigate unsupported claims | Not implemented in interviews (the evidence guard exists for **resume suggestions** only) |
| Grounded in reviewed bank + verified resume evidence | Bank grounding yes; project **evidence** is a flat string of project names |
| Scenarios factually validated or marked hypothetical | No scenario mechanism at all |
| Evaluate technical accuracy, conceptual understanding, practical reasoning, problem-solving, communication | Rubric v2 has technical correctness, project understanding, problem solving, communication, role fit — good, but only one **whole-interview** number per criterion |

**Conclusion:** the interview *lifecycle* is complete and well engineered; the interview *intellect*
is thin. The highest-value, highest-differentiation work is the interview content/adaptivity layer,
not more pages.

### 3.3 Data-model gaps (additive only)

| Need | Change | Why additive is enough |
| --- | --- | --- |
| Structured project evidence | New table `project_profiles` (resume_id, name, stack, architecture summary, claims[], verified_at, source: resume/student) | Do not mutate `resumes.parsed_data` |
| Interview plan contracts | New column `interviews.plan` (JSON: rounds → topics → depth → artefact) with default `{}` | `round_plan` stays for backwards compatibility |
| Per-question evaluation | New table `interview_question_scores` (interview_id, turn_id, criterion scores, evidence, confidence) | Keeps `interview_scores` (the whole-interview rubric) untouched, preserving fairness rules |
| Probe decisions | New table `interview_probes` (turn_id, trigger, claim, probe_question, accepted) | Auditable "why this follow-up" |
| Company/JD targeting | New tables `companies`, `job_descriptions`, `company_question_sets` (question_ids, jd_skills) | Interview creation reads them behind a flag |
| Dimension taxonomy | New `question_dimensions` join or `questions.dimension` string + index | Migration only, nullable/default |

**Fairness constraints that constrain all of the above:** per-question scores must **not** feed
readiness or college analytics directly; only the whole-interview rubric score may. Peer and human
scores stay in `human_scores`. Anything the AI asserts about a project must carry
`source`/`confidence` and must never be shown as a fact about the student.

---

## 4. Prioritised, dependency-aware roadmap

Ordering rule applied: **P0 defects and security first, then the interview differentiator, then
breadth (DSA → CS → aptitude → HR → company → simulation), then analytics polish.** Every slice is
independently shippable behind a flag and leaves `make test` green.

Complexity: **S** ≤ 1 session, **M** 2–3, **L** 4+.

### Phase A — Integrity and correctness (do before any feature)

#### A1. `CLAUDE.md` parity and documentation truth  — *S*
* **Priority:** P0 (rule compliance) · **Value:** stops an agent working from stale rules
* **Status:** 7 (drifted) · **Deps:** none
* **Frontend/Backend/DB/AI/Security impact:** none
* **Acceptance:** `AGENTS.md` and `CLAUDE.md` are byte-identical after CRLF normalisation; `docs/design.md` exists and points at the real tokens; `SETUP.md` flag list matches `FLAG_GROUPS`; `PLANNING.md` no longer says Phase 2 is unbuilt.
* **Tests:** a pytest that asserts the two files are equal (cheap, prevents recurrence).

#### A2. Commit and protect the working tree  — *S*
* **Priority:** P0 · **Status:** 7 (uncommitted security fix) · **Deps:** none
* **Acceptance:** one commit containing the mentor authz fix + analytics consent fix + docs; `git status` clean; tag `pre-audit-baseline`.

#### A3. Flag integrity and dead-flag test  — *S*
* **Priority:** P1 · **Status:** 2 · **Deps:** A1
* **Backend:** single source for flags (derive the dict from declared booleans or vice-versa); remove or wire `STUDY_ENABLED`.
* **Tests:** every name in `FLAG_GROUPS` appears in `GET /config`; every flag is read by at least one route/service (static check); `/config` and `settings.flag()` agree for all 20.
* **Security:** no behaviour change; a flag that silently does nothing is a false sense of a kill switch.

#### A4. Remove the duplicate `messages/phase2.*.json` and make i18n drift-proof  — *S*
* **Priority:** P1 · **Status:** 2 · **Deps:** none
* **Frontend:** delete the three untracked files (they are byte-identical to inline `phase2`), extend `i18n.test.ts` to assert the `phase2` subtree has key parity across en/hi/bn.
* **Acceptance:** `npm run test` green; no unused message files.

#### A5. Command palette parity  — *S*
* **Priority:** P1 · **Status:** 2 · **Deps:** A3 (needs flags)
* **Frontend:** build palette items from the same flag-aware list as `app-shell.tsx` (extract a `useNavItems()` hook); add roadmap, tracks, tests, discussion, peer, sessions, mentor, privacy.
* **Tests:** Vitest on the derived item list for each role × flag combination.
* **UI:** no visual change beyond new entries; same styling.

### Phase B — The differentiator: a real technical and project interviewer

#### B1. Interview plan and dimension coverage  — *M*
* **Priority:** **P1 (first feature slice, see §7)** · **Status:** 3 (only round names)
* **Value:** turns "3 random bank questions" into a designed interview; foundation for everything else in Phase B
* **Frontend:** interview creation dialog gains a *focus* (Project deep-dive / Technical / System design / Mixed) and a plan preview card; room header shows the current section and its goal.
* **Backend:** `services/interview_planner.py` (deterministic, rubric-aware): plan = ordered sections, each with `dimension`, `target_depth`, `question_slots`, `probe_budget`; persisted in `interviews.plan`; `generate_question` reads the current section instead of the flat `ROUND_TOPICS`.
* **DB:** additive column `interviews.plan` (JSON, default `{}`); `questions.dimension` (String(40), indexed, default `"general"`) + backfill.
* **AI:** new prompt version `v3/interview_question.md` taking `section_goal`, `dimension`, `depth`, and fenced **structured project evidence**; reference points come from `QuestionBank.reference_key_points`, not the hard-coded `"- (see question bank)"`.
* **Security:** prompts stay in `app/prompts/`; untrusted blocks unchanged; reviewed-only bank filter unchanged.
* **Acceptance:** a SWE interview plan covers ≥ 4 of the §15 dimensions across rounds; no question is asked twice; a plan is visible to the student **before** starting and is stored on the interview; with the flag off, behaviour is byte-identical to today.
* **Tests:** planner unit tests (deterministic, coverage, budget); route test asserting `plan` is persisted and returned; migration applies on empty DB and preserves existing rows; authz test auto-covers new routes.

#### B2. Structured project evidence and project interviews  — *M*
* **Priority:** P1 · **Status:** 3 · **Deps:** B1
* **Value:** "students can explain every important project on their resume"
* **Frontend:** `/dashboard/projects` — per-project card (stack, architecture, DB, APIs, security, error handling, deployment, testing, performance, limitations, trade-offs, future work) built from confirmed resume claims; "explain this in an interview" shortcut; readiness meter per project.
* **Backend:** `services/project_evidence.py` extracts per-project claims from `parsed_data` (deterministic), a student confirmation step, table `project_profiles`; `generate_question` gets `project_block` (fenced, per-project) and `unverified_claims`.
* **DB:** new table `project_profiles` (+ migration), FK to `resumes` and `users`, `college_id`.
* **AI:** prompt v3 project variant; **ownership is never asserted** — the prompt receives claims as *candidate-stated* and the rubric criterion is `project_understanding`.
* **Security:** consent + tenant filters; project text is untrusted data.
* **Acceptance:** an interview covers **every** project with ≥ 1 claimed artefact, at least one claim is probed, and no question references a project not on the resume.
* **Tests:** extraction fixture tests; "project not in resume is never asked" test; migration test.

#### B3. Adaptive probing on answer substance  — *M*
* **Priority:** P1 · **Status:** 2 (length gate only) · **Deps:** B1, B2
* **Value:** the AI interviewer "investigates unsupported claims" — the single most visible intelligence upgrade
* **Frontend:** a small "why this follow-up" affordance in the room (intent chip), optional; no redesign.
* **Backend:** replace the `word_count < 150` gate with `services/probing.py`:
  * classify the answer (claim present / quantified / contradicted / off-topic / shallow / unsupported tech),
  * choose a probe trigger (metric, trade-off, consistency, ownership, scenario),
  * probe budget per section from the plan (not a fixed 2 per interview),
  * record every decision in `interview_probes` for audit.
  * Any hypothetical scenario must be labelled `hypothetical: true` and be disclosed to the student.
* **DB:** new table `interview_probes` (+ migration).
* **AI:** `v3/interview_followup.md` with `trigger`, `claim`, `earlier_claims`; refusal rule kept (no invented facts).
* **Security:** probe actions never change a score directly (AGENTS §14).
* **Acceptance:** a shallow project answer gets a substance probe even when it is long; an answer with an unsupported metric gets a "how did you measure it" probe; technical and HR rounds can probe too; probe count respects the plan budget; every probe is persisted with its trigger.
* **Tests:** classifier table tests; "follow-up never repeats a question"; budget exhaustion test; scenario labelling test.

#### B4. Per-question evaluation and "lost points" analytics  — *M*
* **Priority:** P1 · **Status:** 5 · **Deps:** B3
* **Value:** feedback "grounded in actual responses", not just a whole-interview number
* **Frontend:** feedback page gains a per-question accordion (question → your answer → rubric signal → what a strong answer contains) inside the existing split view; dashboard gains a per-criterion trend.
* **Backend:** new scoring pass per answered question (cheap tier, 1 sample, same rubric keys, evidence-quoted), stored in `interview_question_scores`; **never** summed into `interview_scores.overall`.
* **DB:** new table (+ migration).
* **AI:** `v3/question_eval.md`; model answers come from `QuestionBank.ideal_answer`/`key_points` when grounded, otherwise marked "guidance".
* **Security/fairness:** per-question scores are coaching only, excluded from readiness and officer analytics (explicit test).
* **Acceptance:** every answered question has an evaluation with ≥ 1 verbatim quote; readiness value is unchanged by this feature; officer aggregates unchanged.
* **Tests:** readiness-invariance test; quote-verbatim test; UI contract test.

#### B5. HR/behavioural depth  — *S*
* **Priority:** P4 (after the P1 blocks) · **Status:** 2 · **Deps:** B1
* **Frontend:** HR prep hub page (competencies, STAR builder) under the existing theme.
* **Backend:** competency taxonomy in the bank (`dimension="hr"`, `competency` field or key_points), STAR probing via B3.
* **Acceptance:** an HR round covers ≥ 3 competencies with STAR probing; no generic "tell me about yourself" duplication.

### Phase C — Breadth of preparation

#### C1. Coding & DSA platform v1  — *L*
* **Priority:** P2 · **Status:** 2 · **Deps:** A-phase only
* **Frontend:** `/dashboard/coding` — topic tree, difficulty ladder, problem page (statement, editor, run, submit, hints), progress; reuse `coding-playground.tsx`.
* **Backend:** `coding_topics` (parent/child), problem metadata (`tags`, `hint_ladder`, `editorial`), progressive hint endpoint, editorial visibility rules (never before an accepted submit).
* **DB:** additive columns/tables.
* **AI:** hint generation must be deterministic-first; any AI hint labelled and grounded in the problem statement.
* **Security:** execution stays in Judge0 only; **blocked on** Judge0 integration tested in CI (or a documented local-only verification).
* **Acceptance:** 30+ curated problems across 6 DSA topics; run/submit isolated; hidden tests never leaked; editorial gated.
* **Tests:** provider contract test for Judge0 (Docker-gated); leak tests; authz auto-covered.

#### C2. Core CS subjects and learning content  — *M*
* **Priority:** P2 · **Status:** 3 · **Deps:** C1 (shared content model)
* **Frontend:** `/dashboard/learn/[subject]` pages for OS, DBMS, CN, OOP, DS, Algorithms; lesson + quiz.
* **Backend:** content tables (subject → topic → lesson → quiz), reuse the roadmap `LearningResource`.
* **Acceptance:** each subject has ≥ 3 reviewed lessons and a 10-item quiz; content gate applies.

#### C3. Aptitude topic practice  — *S*
* **Priority:** P3 · **Status:** 2 · **Deps:** none
* **Frontend:** topic drill inside `/dashboard/tests`.
* **Backend:** per-item explanations returned after grading (not before); topic-level analytics.
* **Acceptance:** explanations only post-submission; timed assessment path unchanged.

#### C4. Company and JD preparation  — *M*
* **Priority:** P5 · **Status:** 6 · **Deps:** B1 (plan), C1 optional
* **Frontend:** `/dashboard/companies` — company list, JD paste → parsed requirements → targeted interview launch; admin UI to curate company sets.
* **Backend:** JD parser (`v3/jd_parse.md` → Pydantic), `companies`, `job_descriptions`, `company_question_sets`; interview plan built from the parsed JD (`focus` = company).
* **Security:** JD is untrusted data; no company claim is invented (unknown company → generic).
* **Acceptance:** a pasted JD produces a plan tagged with the JD id; questions map to JD skills; admin can review the set.

#### C5. Placement simulation  — *L*
* **Priority:** P6 · **Status:** 6 · **Deps:** C1, C3, B4, C4 (optional)
* **Frontend:** `/dashboard/simulation` — a single timed run with stages and one combined report; reuses existing rooms.
* **Backend:** `simulation_runs` (stage plan, status, references), orchestrator service; `Interview.phase="simulation"` finally used.
* **Fairness:** the combined report shows AI, human and peer scores separately; readiness uses only AI rubric scores.
* **Acceptance:** a full simulation completes on mocks end to end; abandoning mid-run leaves no invented score.

### Phase D — Analytics, administration and hardening

#### D1. Admin UI for content gate, settings, queues, anchors, bulk review  — *M*
* **Priority:** P1 (blocks real content) · **Status:** 3 · **Deps:** A3
* **Frontend:** extend `/admin` with tabs using existing primitives: Content gate (list, diff, approve/retire, bulk), Settings (`system_settings` key/values), Review queues (disputes, integrity, scoring failures), Rubric anchors editor.
* **Backend:** no new endpoints needed for most; add bulk-review endpoint and settings validation.
* **Acceptance:** an admin can approve an unreviewed question and see it used in a production-mode interview, without touching the DB.
* **Tests:** bulk review authz + audit rows; "production refuses unreviewed content" regression test.

#### D2. Officer drill-down by dimension and intervention tracking  — *M*
* **Priority:** P8 · **Status:** 2 · **Deps:** B4
* **Frontend:** officer dashboard new panel (same heatmap component, dimension axis) and an intervention list.
* **Backend:** aggregate by `dimension` from B4/B1, suppression rules unchanged.
* **Acceptance:** every new cell respects `MIN_GROUP_SIZE` and the differencing guard.

#### D3. MFA enrolment UI and production guard evidence  — *S*
* **Priority:** P1 · **Status:** 5 (`docs/BACKLOG.md` P1) · **Deps:** none
* **Acceptance:** admin/officer can enrol TOTP; production guard refuses staff without MFA when `REQUIRE_ADMIN_MFA_IN_PRODUCTION`.

#### D4. CI hardening (secret scan, Playwright, axe)  — *S*
* **Priority:** P1 · **Status:** 2 · **Deps:** none
* **Acceptance:** CI runs gitleaks, the Playwright interview flow, and axe on dashboard/room/officer.

#### D5. Roadmap fed by interview weaknesses  — *S*
* **Priority:** P8 · **Status:** 2 · **Deps:** B4
* **Acceptance:** after an interview, the weakest criterion produces concrete roadmap tasks in the existing planner, visible in `/dashboard/roadmap`.

---

## 5. Frontend guidance

**Preserve (no redesign):** dark-first theme with light toggle; violet→cyan gradient
(`brand-gradient`, `#7C5CFF → #22D3EE`); bento-grid dashboard cards; Plus Jakarta Sans body /
Space Grotesk headings and numbers; existing radii, spacing scale, shadows; shadcn-style primitives
in `components/ui`; Framer Motion orb and confetti with `prefers-reduced-motion`; mobile bottom nav;
en/hi/bn messaging.

**Add only what a workflow needs (no dead pages):**

| New route | Why it must exist | Reuses |
| --- | --- | --- |
| `/dashboard/projects` | Project cards + claim confirmation (B2) | `Card`, `Progress`, `EmptyState`, `Skeleton` |
| `/dashboard/coding` (+ `/dashboard/coding/[problemId]`) | DSA practice (C1) | `coding-playground.tsx`, `Tabs`, `Badge` |
| `/dashboard/learn/[subject]` | Core CS (C2) | `Card`, `Tabs`, quiz from `tests` page patterns |
| `/dashboard/companies` | JD/company targeting (C4) | `Input`, `Dialog`, `Badge` |
| `/dashboard/simulation` | Placement run (C5) | Existing room components |
| `/dashboard/hr` | HR hub (B5) | `Card`, `Tabs` |
| Admin: gate / settings / queues / anchors **tabs** (no new route) | D1 | Existing `/admin` |

**Navigation:** extend `app-shell.tsx` **via a shared `useNavItems()` hook** so the sidebar, mobile
nav and command palette stay in sync (this also fixes A5). Group student items into *Overview*,
*Prepare* (Resume Studio, Roadmap, Tracks, Learn, Aptitude, Coding), *Interview Center* (Mock
interviews, Projects, HR, Simulation, Reviews, Peer, Sessions), *Profile*. Every new item keeps its
flag gate and default-off behaviour.

**Do not:** change typography, colours outside tokens, replace Recharts, add a UI kit, or convert
pages to a new layout system.

---

## 6. Risks found during the audit

| # | Severity | Risk | Where | Mitigation |
| --- | --- | --- | --- | --- |
| R1 | **High** | P0 mentor-authorization fix and consent fix are **uncommitted**; a lost working tree reintroduces them | working tree | Slice A2 (commit + tag) |
| R2 | **High** | `CLAUDE.md` disagrees with `AGENTS.md`; an agent reading only `CLAUDE.md` loses the product vision and priorities | `CLAUDE.md` | Slice A1 + parity test |
| R3 | Medium | Interview adaptivity is a word-count gate, so "adaptive interviewer" over-claims in product copy | `interview_service.submit_answer` | Slices B1–B3; until then, keep copy factual |
| R4 | Medium | `reference_points` hard-coded to `"- (see question bank)"` — the prompt's rubric key-point block is empty in practice | `interview_service.generate_question` | Slice B1 |
| R5 | Medium | Admins cannot approve unreviewed questions in the UI; production content gate could stall a pilot | `/admin` page missing endpoints | Slice D1 |
| R6 | Medium | Two flag sources (`feature_flags` dict vs per-flag booleans); `STUDY_ENABLED` is dangling | `core/config.py` | Slice A3 |
| R7 | Low | Three duplicate `phase2.*.json` files will drift from the inline `phase2` messages | `frontend/src/messages` | Slice A4 |
| R8 | Low | Command palette misses most student tools | `command-palette.tsx` | Slice A5 |
| R9 | Low | `docs/design.md` referenced but absent; `PLANNING.md` states Phase 2 is not built | docs | Slice A1 |
| R10 | Low | Judge0 path untested in CI; voice adapters untested live | providers | C1 / `docs/BACKLOG.md` |

---

## 7. Recommended first implementation slice

### **B1 — Interview plan and technical-dimension coverage** (Phase B, first)

**Why this one, first:**

1. **It is the differentiator, with the lowest risk.** `AGENTS.md` names advanced technical and
   project interviews as **P1** immediately behind P0. B1 addresses the concrete gap found in §3.2
   (dimension coverage, empty reference points) using the existing state machine, bank, prompts and
   scoring pipeline — no new external dependency, no credential, no fairness change.
2. **It is the dependency for the rest of the differentiator.** B2 (project evidence), B3
   (adaptive probing), B4 (per-question evaluation), B5 (HR depth) and C4 (company/JD) all need a
   plan with sections and budgets. Building them first would mean rewriting them after.
3. **It is purely additive.** One nullable JSON column, one defaulted string column and a
   backfill; behind a new flag (`INTERVIEW_PLAN_ENABLED`, default **off**); with the flag off,
   behaviour is identical to today (the existing 319 tests must pass unchanged).
4. **It makes the product honest.** Today the interviewer can reach "technical depth" only by luck.
   After B1, every SWE interview plan demonstrably covers ≥ 4 of the vision's dimensions, and the
   student sees the plan before starting — which is also what makes the acceptance criteria testable.
5. **It fixes two found defects on the way** (R3 partially, R4 fully) and gives B3/B4 their
   audit surface.

**Slice scope (preview, not started):**

* `backend/app/services/interview_planner.py` (deterministic planner, unit-tested).
* Migration: `interviews.plan` (JSON, default `{}`), `questions.dimension` (indexed, default
  `"general"`) + backfill from `topic`.
* `backend/app/prompts/v3/interview_question.md` + manifest entry; reference points from
  `reference_key_points`.
* `generate_question` reads the current section (topic, dimension, depth) instead of `ROUND_TOPICS`.
* Flag `INTERVIEW_PLAN_ENABLED` (off by default), `/config` exposure, nav-free (no new page).
* Frontend: focus selector + plan preview card in the existing `/dashboard/interviews` dialog and a
  section chip in the existing room header (tokens only).
* Tests: planner determinism/coverage/budget; persistence; flag-off parity; migration on empty DB;
  "no repeated question"; existing suite green.

**Explicitly out of scope for B1:** probing logic (B3), project evidence table (B2), per-question
scoring (B4), any UI redesign.

---

## 8. What this audit did **not** do

* No product code, schema, prompt or flag was changed.
* Lint, mypy, Prettier and Playwright were **not** re-run (only pytest, `tsc`, Vitest); `CHANGES.md`
  reports them green in the previous pass and they must be re-verified before the first slice ends.
* No credentials were requested and no external provider was called.
* Nothing was committed.
