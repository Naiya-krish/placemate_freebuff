# Changelog

All notable changes are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
semantic versioning once it leaves Phase 1.

## [Unreleased] — stabilization (Phase A of the audit roadmap)

No new features. Correctness, security and incomplete workflows only. Full detail in
[`docs/STABILIZATION_REPORT.md`](docs/STABILIZATION_REPORT.md).

### Security
- **`.env.example` held a real-looking `JWT_SECRET`.** Reset to a placeholder. The value never
  reached git history; the production guard rejects `replace-me`, so it is now correct.
- **`STUDY_ENABLED` gated nothing while the L6 pilot endpoints** (content gate, calibration sets,
  settings, review queues, demo data) **were open to any admin**. Now 404 via `require_study`.
- The working tree — including the P0 mentor-authz and officer-consent fixes — is committed and
  tagged `pre-audit-baseline`.

### Fixed
- `feature_flags` is derived from the declared booleans, so `/config` and `flag()` cannot disagree
  (a kill switch that lies). `CONTENT_GATE_ENABLED` and `JUDGE0_ENABLED` added — they were real
  switches invisible in `/config`.
- **Scoring ran inside the WebSocket request.** It is now queued by default (`SCORING_ASYNC_ENABLED`):
  the interview is marked `COMPLETED` before any model call, the socket closes, and the feedback page
  polls until the score lands. The synchronous path is an explicit, logged fallback.
- **The command palette reached 6 of 12 destinations.** `hooks/use-nav-items.ts` is now the single
  nav list for the sidebar, mobile bar and ⌘K.

### Docs
- **`docs/design.md`** created — the token document `AGENTS.md` §8 points at.
- **`docs/adr/`** created with ADR-011…017 for the B1 and Phase-A decisions.
- `PLANNING.md` no longer claims Phase 3 is unbuilt; `test_docs_integrity.py` now fails on any
  `docs/` path `AGENTS.md` references but that does not exist.

Behind `INTERVIEW_PLAN_ENABLED` (**off by default**). With the flag off, request
bodies, prompts and question selection are unchanged.

### Added — B1, declared interview plan and dimension coverage
- `services/interview_planner.py`: a deterministic plan of ordered **sections**
  (round, technical dimension, depth, question slots, probe budget). Dimension
  coverage is code, not a model call, so it is testable and cannot silently drop.
- Four focuses: `mixed`, `project`, `technical`, `system_design`. Every focus
  covers at least four dimensions; project sections are dropped when the resume
  has no projects.
- `interviews.plan` (JSON) persists the plan; `GET /interviews/{id}` returns both
  `plan` and a student-facing `plan_summary`; the WebSocket announces a `section`
  event whenever the question changes section.
- `questions.dimension` (indexed) lets a section require the dimension it
  assesses; legacy rows keep `"general"` with a deterministic backfill from
  `topic`.
- Prompt `v3/interview_question.md`; reference points come from the question
  bank's `reference_key_points` instead of the previous placeholder string.
- Web: focus selector and a plan preview in the new-interview dialog, and a
  current-dimension chip in the interview room header.

### Fixed
- **Migration could not run on a populated database.** `interviews.plan` and
  `questions.dimension` were `NOT NULL` with no `server_default`. Both now carry
  defaults (`'{}'`, `'general'`), verified on empty and populated schemas.
- **Declared sections were dropped.** A planned round was still capped by the
  legacy 3/3/2 budget, so a `technical` focus jumped from project to HR. A planned
  round now runs to the length its own sections declare.
- **Repeated questions in the mock interviewer.** A probe was gated on answer
  length only and could repeat verbatim; probes are now charged against the
  section's budget and de-duplicated against everything already asked.
- **Probe accounting.** A probe never consumed a slot but the answered question's
  slot was not advanced correctly, so a probed section could be asked twice.

### Fixed — translations
- `src/messages/bn.json` was **mojibake** (UTF-8 Bengali decoded as Latin-1), so
  every Bengali screen showed unreadable text. Repaired in place; a test now
  fails if mojibake reappears in any locale.

### Removed
- Duplicate untracked `src/messages/phase2.{en,hi,bn}.json` files (byte-identical
  to the inline `phase2` subtree; imported nowhere). The Bengali copy was used to
  repair `bn.json` before removal.

### Docs
- `CLAUDE.md` is byte-identical to `AGENTS.md` again (it had lost §15 Product
  Vision); `tests/test_docs_integrity.py` enforces it.

## [1.1.0] — 2026-11-08

Phase 1 integration (production launch L0-L7) and Phase 2 (2A-2H) are merged into
the working demo. Existing files, routes and table names are kept; every change is
additive. Feature flags default to off.

### Added — Phase 1 launch track
- **Scoring integrity**: rubric **v2** (`technical_correctness` 30,
  `project_understanding` 25, `problem_solving` 20, `communication` 15,
  `role_fit` 10) as a new version; v1 rows keep their version. Anchored examples
  per criterion. Every quoted evidence span must appear **verbatim** in the
  candidate's answer or it is dropped and the criterion is marked low confidence.
  Adaptive variance threshold, optional second judge, `scoring_failed` status
  (never an invented score) and a retry job.
- **Disputes**: `POST /interviews/{id}/dispute` creates a queue item and can open a
  mentor review when the human-mock flag is on.
- **Interview integrity** (`INTEGRITY_ENABLED`): tab-hidden and paste **metadata
  only**, per-turn and per-interview levels, an accommodation setting, a review
  queue and a student contest flow. Flags never change a score.
- **Aggregation safety**: `MIN_GROUP_SIZE` replaces every hard-coded threshold,
  complementary suppression and a differencing guard; CSV and PDF exports use the
  same rules.
- **Readiness v2**: versioned, componentised formula (`resume 0.25`, `interview
  0.55` with trend, `aptitude 0.12`, `coding 0.08`), low-confidence interviews
  excluded, formula version stored with each value.
- **Consent ledger** (DPDP): `consent_records` with purpose, version, grant and
  revoke times; per-purpose settings UI; immediate revocation; age gate with
  guardian consent for under-18 accounts.
- **Privacy**: data export, complete account deletion (rows, storage objects and
  pseudonymous analytics ids), retention job, audit log for sensitive reads, DRAFT
  legal pages.
- **Analytics** (`ANALYTICS_ENABLED`): pseudonymous funnel events with an
  allow-listed property set and a no-op fallback.
- **Production guards**: the API refuses to start in production with mock LLM,
  demo mode, debug, default/placeholder secrets, wildcard or localhost CORS,
  `http` public URL, in-memory rate limits, or seeded demo accounts.
- **Content gate and calibration**: every placeholder question/resource is listed
  with a reviewer action; production scoring rounds use `reviewed` questions only;
  `CALIBRATION_PASSED` controls the "being calibrated" banner.
- **LLM resilience**: 429/quota backoff honouring `Retry-After`, a circuit breaker,
  a hard daily spend cap plus per-user and per-college budgets.

### Added — Phase 2
- **2A i18n**: Bengali added; English/Hindi/Bengali message catalogues with a
  parity test that fails CI on a missing key or placeholder; interview language
  separate from UI language; Devanagari/Bengali font fallbacks; RTL-safe utilities.
- **2B tracks**: config-driven tracks (`swe`, `ece-vlsi`, `ece-embedded`, `ai-ds`,
  `core-to-it`) with question sets, rubric **weight variants** (structure never
  changes), project-probe modes and a bridge resume builder guarded by the same
  evidence check as tailoring.
- **2B2 roadmap**: deterministic pure-Python planner (topological skill graph,
  daily time budget, deadline back-planning, phases, dropped-task disclosure),
  proficiency with confidence where resume claims stay "claimed, unverified".
- **2C human mock interviews**: mentor roles, verification, code of conduct,
  calibration, AI triage, conflict-aware assignment with weekly caps, **blind**
  review (the mentor payload has no AI score), separate `human_scores`,
  disagreement flag, reveal and usefulness rating.
- **2D peer rounds and live sessions**: same-college matching, AI question cards,
  peer practice scores that never enter readiness, mentor slots, time-zone aware
  booking with double-booking protection, credits/no-shows, reports and blocks.
- **2E voice**: STT/TTS provider interfaces with mocks, in-browser recording,
  editable transcript with low-confidence words, **audio deleted immediately**,
  delivery metrics kept outside the content score, TTS with a text fallback.
- **2F assessments**: timed aptitude with parameterised variants and shuffled
  options; coding with a Judge0 sandbox on an internal network (mock by default,
  never executes user code in the API); hidden tests never returned.
- **2F2 assessment integrity**: practice vs assessment mode, server-side deadlines,
  disclosure consent, metadata-only signals, human decisions (never automatic),
  student contest, accommodations, aggregate reporting.
- **2G group discussion**: AI moderator and participants with stances, reviewed
  topic list, same scoring pipeline and visible rubric.
- **2H tooling**: `scripts/fairness_audit.py`, `scripts/calibration_report.py`
  (weighted kappa with bootstrap CIs, rank correlation, mentor-to-mentor
  agreement), `docs/security-review-phase1.md`.

### Changed
- Prompt registry resolves the newest version per task (`scoring:v2`, etc.).
- Mock provider handles every new task deterministically and emits real evidence
  spans so the verbatim check is exercised offline.
- `slowapi` limiter subclass restores the wrapped endpoint's real signature, so
  route dependencies are never mistaken for query fields.
- `GET /rubrics/active` accepts `track_slug` and `language`; the rubric structure
  is identical in every language.

### Fixed
- Admin list/read routes were missing the admin role dependency (found by the new
  route-enumeration test) — every one now requires `admin`.
- Consent ordering could tie within one second; decisions now carry an
  application timestamp and a monotonic sequence so a revoke always wins.
- Windows test teardown left the SQLite file locked (WAL/shm files are removed too).
- Background scoring never received the transcript; it now loads turns itself.
- Officer analytics read the college-visibility consent from the second-granular
  `created_at`, so a same-second grant was never seen; it now orders by the
  application timestamp/sequence and honours the `analytics_sharing` fallback.
- `mentor_view` fell open for an unassigned (queued) review because both the
  request's `mentor_id` and nobody matched; access now requires a real assignment.
- `smoke_check.py` now respects feature flags (skips flagged-off routes with a
  note instead of reporting a false 404), logs in as the officer for officer
  routes, and can be run with `make smoke [API_URL=...]`.
- Lint/typecheck pass cleanly: ruff/mypy (route narrowing in `admin.py`,
  `str | int` unions in `isinstance`), Prettier over 15 web files.

### Security
- New test suites: 171 route/method authorisation checks, 15 adversarial resumes
  and 8 adversarial answers, tenant isolation, consent revocation, voice retention,
  sandbox containment, production configuration guard.
- Mentor review access is owner-only (queued reviews are never readable by a
  mentor who was not assigned).

## [0.1.0] — 2026-11-03

### Added
- Phase 1 MVP: multi-tenant colleges with student, officer and admin roles.
- Email/password auth with scrypt, short-lived JWT access tokens, rotating refresh
  cookies, Google OAuth scaffold, and demo login gated by `DEMO_MODE`.
- Tenant-isolated data layer (`TenantRepository`) with cross-tenant 404 tests.
- Resume upload for PDF/DOCX (5 MB, MIME + magic-byte validation), text extraction,
  OCR fallback, structured parsing, parse warnings and `needs_review` state.
- Resume score with job-description tailoring, side-by-side accept/reject diffs,
  missing-evidence guidance, and an evidence guard that rejects invented experience.
- Prompt-injection detection and fenced untrusted content for resumes, JDs and
  transcripts.
- Three-round text interview (project deep-dive, technical, HR) over WebSocket with
  resume-grounded questions, pgvector retrieval, adaptive follow-ups, hints and XP.
- Visible versioned rubric; three-sample low-temperature scoring with Pydantic
  validation, medians, server-recomputed weighted total, variance review flag, and
  stored rubric/prompt/model versions.
- Split-view feedback with transcript, per-criterion notes and one-line improvements.
- Student bento dashboard: readiness ring, skill radar, streak/XP/level, badges,
  confetti, next-best-action, history and AI budget.
- Officer dashboard: KPIs, department heatmap, readiness funnel, weakest skills,
  cohort trend, batch comparison, consent-gated student rows and PDF export.
- Admin console: colleges, question bank CRUD, rubric versions/activation and usage.
- Per-call token/cost ledger, monthly summary and per-user budget enforcement.
- PWA manifest, service worker, offline page, icons and installable mobile layout.
- Dark-first design with light toggle, violet→cyan accent, command palette, English and
  Hindi UI, reduced-motion and keyboard support.
- Docker Compose with Postgres 16 + pgvector, Redis, MinIO, API, ARQ worker and web;
  Alembic migration; idempotent question and demo seeds.
- GitHub Actions CI for backend lint/types/tests, frontend lint/types/tests/build and
  Playwright E2E.
- 29 backend tests, Vitest unit tests and a full Playwright interview flow.

### Security
- Rate limits on auth, upload, analysis and interview; strict CORS; CSRF origin checks;
  security headers; parameterised queries; PII-redacted structured logs; self-service
  account deletion; DPDP-aligned retention documented in `SECURITY.md`.

### Known limitations
- Text interviews only; no audio is collected.
- Resume parsing and scoring run inline rather than in the ARQ queue.
- Google OAuth needs real credentials and a public callback to exercise.
