# Project map

Where everything actually lives. Update this file whenever a module is added.

## Real folder layout

```
placemate/
├── AGENTS.md, CLAUDE.md            # permanent rules (identical copies)
├── README.md, REAL_USER_SETUP.md   # overview + how to wire real credentials
├── ARCHITECTURE.md, PLANNING.md, WORKING.md, SECURITY.md
├── CONTRIBUTING.md, CHANGELOG.md, LICENSE
├── CHECKLIST.md, SECURITY_CHECKLIST.md
├── Makefile, docker-compose.yml, .env.example, .gitattributes
├── .github/workflows/ci.yml
├── backend/
│   ├── alembic/versions/           # 0001 initial, 0002 phase2+launch
│   ├── app/
│   │   ├── main.py                 # app factory, production guard, middleware
│   │   ├── api/
│   │   │   ├── router.py           # mounts every router
│   │   │   ├── deps.py             # CurrentUser, DbSession, Repo, require_roles
│   │   │   └── routes/             # see table below
│   │   ├── core/                   # config, flags, security, tenancy, ratelimit, errors
│   │   ├── db/                     # base, session, portable column types
│   │   ├── models/                 # SQLAlchemy models (65 tables)
│   │   ├── providers/              # stt, tts, email, meeting, sandbox (+ mocks)
│   │   ├── prompts/                # manifest.json + v1/ + v2/ markdown
│   │   ├── schemas/                # Pydantic request/response + AI output schemas
│   │   ├── services/               # business logic (see table below)
│   │   └── workers/worker.py       # ARQ jobs and cron
│   └── tests/                      # pytest, all on SQLite + mocks
├── frontend/
│   ├── src/app/                    # App Router pages (see table below)
│   ├── src/components/             # shell, UI primitives, phase2 components
│   ├── src/lib/                    # api client, types, flags store, auth store
│   ├── src/messages/               # en.json, hi.json, bn.json
│   └── e2e/                        # Playwright
├── docs/                           # api, rubric, prompts, database, deployment, design, ...
└── scripts/                        # seeds, imports, fairness, calibration, cleanup
```

## Auth

| Concern | Location |
| --- | --- |
| Registration, login, refresh rotation | `backend/app/api/routes/auth.py` |
| Password hashing (scrypt), JWT, refresh tokens | `backend/app/core/security.py` |
| Role dependencies | `backend/app/api/deps.py::require_roles` |
| Tenant isolation | `backend/app/core/tenancy.py::TenantRepository` |
| Dev login | `auth.py::demo_login` (404 unless `DEMO_MODE`) |
| Google OAuth | `auth.py::google_login` / `google_callback` |

## Routes

| File | Area |
| --- | --- |
| `routes/config.py` | `GET /config` — public flags and limits |
| `routes/auth.py` | register, login, refresh, me, onboarding, preferences, consent, Google |
| `routes/privacy.py` | consent ledger, age gate, export, inventory, legal pages, feedback |
| `routes/resumes.py` | upload, parse, analyze, suggestion decisions, file download |
| `routes/interviews.py` | rubric, languages, create, complete, feedback, dispute, WebSocket |
| `routes/voice.py` | transcribe (in memory), delivery metrics, TTS |
| `routes/dashboard.py` | student dashboard, usage |
| `routes/officer.py` | aggregate overview, PDF, CSV, consent-gated drill-down, engagement |
| `routes/admin.py` | colleges, questions, rubrics, content gate, calibration sets, settings, queues |
| `routes/account.py` | account deletion |
| `routes/tracks.py` | tracks CRUD, selection, bridge resume |
| `routes/roadmap.py` | roles, plan generation, replan, task actions, officer gaps |
| `routes/reviews.py` | mentor onboarding, request/track review, blind review, reveal, peer, live, reports |
| `routes/assessments.py` | assessments, attempts, answers, submit, coding run, explain |
| `routes/integrity.py` | my signals, contest, accommodations, review queue, decisions, report |
| `routes/gd.py` | group discussion topics, start, turn, end |
| `routes/projects.py` | **B2** structured project evidence: list, sync, get, confirm/withdraw, delete (all gated by `PROJECT_INTERVIEW_ENABLED`) |
| `routes/hr.py` | **B5** the behavioural answer library: `GET /hr/competencies`, `GET|POST /hr/stories`, `PATCH|DELETE /hr/stories/{id}` (all gated by `HR_DEPTH_ENABLED`; students only; 404 when off) |

## Services

| File | Responsibility |
| --- | --- |
| `services/defaults.py` | rubric v1/v2/GD, role codes, track weight application |
| `services/scoring.py` | 3 samples, median, verbatim evidence, variance, second judge |
| `services/interview_service.py` | interview state machine, question generation, follow-ups, plan/section resolution |
| `services/interview_planner.py` | deterministic interview plan: focus → ordered sections (round, dimension, depth, slots, probe budget) |
| `services/project_evidence.py` | **B2** — deterministic project-claim extraction (13 artefacts), weak matches marked `inferred`, completeness/unverified summaries, newline-proof interviewer block |
| `services/competencies.py` | **B5** — the 8-competency HR taxonomy with reviewed prompts; the deterministic STAR detector (`detect_star`, `missing_star`, `star_trigger`); plan coverage helpers (`covered_competencies`, `next_competency`) and `is_opener`. Pure: no DB, no clock, no model |
| `services/resume_service.py`, `resume_parser.py` | upload validation, extraction, analysis guard |
| `services/llm/` | `client` (provider resolution, schema validation), `vertex`, `gemini`, `openai_compat`, `mock`, `resilience` |
| `services/safety.py` | fencing, injection detection, evidence guard |
| `services/cost.py` | token/cost ledger, per-user/per-college/daily caps |
| `services/consent.py` | consent ledger (ordered, revocable) |
| `services/audit.py` | append-only audit log with redaction |
| `services/privacy.py` | export, deletion, retention, legal pages |
| `services/aggregation.py` | small-group and complementary suppression, differencing guard |
| `services/readiness.py` | versioned componentised readiness formula |
| `services/analytics_events.py` | pseudonymous funnel events |
| `services/analytics.py` | officer aggregates (suppressed, consent-gated) |
| `services/integrity.py` | signal recording, levels, flags, student copy |
| `services/tracks.py` | track resolution, recommendation, serialisation |
| `services/roadmap.py`, `roadmap_planner.py` | proficiency estimation + deterministic planner |
| `services/probing.py` | **B3** — answer classification, reconciliation against deterministic facts, `decide()` (pure), deterministic probe repair, repetition guard, probe angles, thread plan. Writes `interview_turns.assessment|dimension` and `interviews.followup_depth|followup_plan` |
| `services/question_scoring.py` | **B4** — pairs answers with questions (`pair_answers`), grades one answer against the rubric with verbatim-quoted evidence (`evaluate_answer`), drops reused spans (`dedupe_evidence`), runs the whole pass without ever touching the score (`evaluate_interview`). Writes `interview_question_scores` |
| `services/mentors.py` | mentors, blind review, peer rounds, live sessions, safety |
| `services/assessments.py` | aptitude/coding attempts, grading, similarity, sandbox |
| `services/seeding.py`, `content.py` | seed content and content-gate report |

## Frontend pages

| Path | Purpose |
| --- | --- |
| `/` | landing |
| `/login`, `/signup`, `/onboarding`, `/auth/callback` | auth |
| `/dashboard` | student dashboard |
| `/dashboard/resume` | upload, score, diffs |
| `/dashboard/interviews` | list + start (language, mode) |
| `/dashboard/projects` | **B2** project evidence: confirm/edit claims per project, coverage, practise |
| `/dashboard/hr` | **B5** the behavioural answer library: competency list with coverage, STAR builder, the student's own saved stories (advisory STAR check) — needs `HR_DEPTH_ENABLED` |
| `/interview/[id]`, `/interview/[id]/feedback` | room (text or voice, integrity metadata, **B3** "why this follow-up" chip + hypothetical badge) and report |
| `/dashboard/roadmap`, `/dashboard/tracks` | roadmap and tracks + bridge builder |
| `/dashboard/reviews`, `/mentor` | human review request/reveal, mentor console |
| `/dashboard/peer`, `/dashboard/sessions` | peer rounds, live sessions |
| `/dashboard/tests`, `/dashboard/discussion` | aptitude/coding, group discussion |
| `/settings`, `/settings/privacy` | settings, consent ledger, export, legal |
| `/officer`, `/admin` | aggregate analytics, admin console |

Not implemented yet (planned in `EVOLUTION_AUDIT.md` §4, no pages exist):
`/dashboard/coding`, `/dashboard/learn/[subject]`,
`/dashboard/companies`, `/dashboard/simulation`.
(`/dashboard/projects` shipped in B2, `/dashboard/hr` in B5.)

## Interview prompts and components

| File | Responsibility |
| --- | --- |
| `prompts/v3/interview_question.md` | first question of a section, grounded in the plan and confirmed project evidence |
| `prompts/v3/project_probe.md` | **B2** — project question against stated claims only |
| `prompts/v3/answer_assessment.md` | **B3** — classify one answer into the closed vocabulary; judges the answer, never the candidate |
| `prompts/v3/interview_probe.md` | **B3** — write the *decided* probe; one question, never repeat, a hypothetical scenario must be labelled |
| `src/components/interview/probe-notice.tsx` | **B3** — renders `probe.reason` and the hypothetical badge; renders nothing when `probe` is absent |
| `prompts/v3/question_coaching.md` | **B4** — coach ONE answer: 1–4 rubric keys, each with its own verbatim quote, what was missed, and a stronger answer |
| `src/components/interview/question-coaching.tsx` | **B4** — per-question accordion on the feedback page: quote per criterion, "coaching only" badge, `bank` vs `guidance` label; renders nothing without data |
| `tests/test_question_scoring.py` | **B4** — 24 tests, including the value-level invariance of score, readiness and officer output |
| `tests/test_hr_depth.py` | **B5** — 35 tests: coverage, the STAR detector on real wording, STAR probes in a live round, behavioural (never technical) probe wording, the library's isolation and "never evidence" rule |

## Commands

```bash
make dev            # docker compose up --build (postgres, redis, minio, api, worker, web)
make dev-local      # api + web locally
make test           # pytest + vitest
make test-security  # route authz + injection + tenancy
make lint           # ruff, format check, mypy, eslint, prettier
make typecheck      # tsc --noEmit
make migrate        # alembic upgrade head
make seed           # demo data
make seed-phase2    # tracks, roadmap roles, tests, GD topics, mentor
make calibration    # docs/calibration-report.md
make fairness       # docs/fairness-report.md
make production-check

# Live end-to-end check against a running API (flags-off run skips Phase 2
# routes with a note; start the API with the *_ENABLED flags to exercise them)
python backend/smoke_check.py --base http://127.0.0.1:8011
```

## Tables (67)

`colleges`, `users` (roles: student, officer, admin, mentor, faculty),
`refresh_tokens`, `consents`, `consent_records`, `legal_documents`, `audit_logs`,
`dispute_requests`, `human_review_items`, `analytics_events`, `rubric_anchors`,
`readiness_snapshots`, `mentor_calibration_assignments`, `pilot_surveys`,
`content_reviews`, `question_flags`, `placement_outcomes`, `system_settings`,
`feedback_reports`, `resumes`, `resume_analyses`, `questions`, `rubric_versions`,
`interviews`, `interview_turns`, `interview_scores`, `usage_events`,
`tracks`, `track_question_sets`, `track_rubrics`, `track_resume_rules`,
`bridge_resume_drafts`, `role_profiles`, `skills`, `role_skills`,
`skill_prerequisites`, `skill_assessment_links`, `learning_resources`,
`roadmap_plans`, `roadmap_tasks`, `skill_proficiencies`, `roadmap_log`,
`mentor_profiles`, `conflict_declarations`, `mentor_calibration_sets`,
`mentor_calibration_results`, `review_requests`, `human_scores`, `mentor_ratings`,
`peer_rounds`, `mentor_slots`, `session_bookings`, `session_credits`,
`conduct_reports`, `blocked_pairs`, `assessments`, `assessment_batches`,
`aptitude_questions`, `coding_problems`, `test_cases`, `assessment_attempts`,
`code_submissions`, `integrity_signals`, `integrity_flags`, `similarity_checks`,
`gd_topics`, `gd_sessions`, `project_profiles` (B2), `interview_question_scores` (B4),
`answer_stories` (B5).

## Environment variables actually used

See `.env.example` (fully commented). Notable additions beyond the original demo:
`GEMINI_API_KEY`, `DAILY_SPEND_CAP_USD`, `PER_COLLEGE_MONTHLY_BUDGET`,
`MIN_GROUP_SIZE`, `CALIBRATION_PASSED`, `STT_PROVIDER`, `TTS_PROVIDER`,
`EMAIL_PROVIDER`, `MEETING_PROVIDER`, `JUDGE0_ENABLED`, `JUDGE0_URL`, and the 18
feature flags.
