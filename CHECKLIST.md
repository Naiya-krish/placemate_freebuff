# Checklist

Tick only with evidence (a test name, a command, or a file path). Gate items are the
go/no-go list.

## Gate 1 — Phase 1 MVP

- [x] `docker compose up` starts web, api, worker, postgres (pgvector), redis, minio
      — `docker-compose.yml`, healthchecks, `make dev`
- [x] A student can sign up → upload a resume → finish an interview → see a score
      — `tests/test_interview_flow.py::test_full_three_round_interview_over_websocket`
- [x] An officer sees aggregate analytics only
      — `tests/phase2/test_launch_integrity.py::test_officer_overview_suppresses_small_branches`
- [x] All tests pass — `make test` (319 backend + frontend Vitest)
- [x] CI passes — `.github/workflows/ci.yml` (lint, type-check, tests, build, gitleaks, audits)
- [x] No secrets committed — `.gitignore`, `make secret-scan`

## Phase 1 — function

- [x] Auth, roles (student/officer/admin/mentor/faculty), tenant isolation
- [x] Consent ledger with per-purpose grant and revoke; immediate effect
- [x] Resume upload validation (type, magic bytes, size, empty, fake extension)
- [x] Structured parsing with fallback and `needs_review`
- [x] Resume score + accept/reject diffs where the guard blocks invented facts
- [x] Visible versioned rubric before the interview
- [x] Three-round text interview over WebSocket with resume grounding and follow-ups
- [x] Reconnect resumes at the current question; idempotent answer submission
- [x] Scoring: 3 samples, median, version stamps, verbatim evidence, variance flag
- [x] Scores never invented; `scoring_failed` + retry job instead
- [x] Student dashboard: readiness ring, radar, streak/XP/badges, history, next action
- [x] Officer dashboard: heatmap, funnel, weakest skills, PDF and CSV export
- [x] Admin: colleges, question bank, rubrics, usage, content gate
- [x] Cost: per-user, per-college and daily caps

## Phase 2 — depth

- [x] English, Hindi, Bengali with a key-parity test — `frontend/src/lib/i18n.test.ts`
- [x] Interview language separate from UI language
- [x] Config-driven tracks with rubric weight variants — `services/tracks.py`
- [x] Bridge resume builder guarded against invented facts
- [x] Branch tracks: ECE dual (VLSI/embedded), AI/DS deep-dive, core-to-IT
- [x] Roadmap planner is deterministic and works with the LLM off
- [x] Every learning resource has a source note; unknown links rejected
- [x] Resume-only skills shown as "claimed, unverified"
- [x] Mentors, verification, code of conduct, calibration
- [x] Blind review with separate human scores and a reveal step
- [x] Disagreement flag and admin queue
- [x] Peer rounds: same-college matching, AI question cards, practice-only scores
- [x] Live sessions: slots, time zones, credits, no-shows, reminders
- [x] Voice: STT/TTS interfaces, recorder, editable transcript, no audio retention
- [x] Aptitude tests with variants and shuffled options
- [x] Coding tests in a sandbox on an internal network; hidden cases not exposed
- [x] Assessment mode with disclosure consent and signal metadata
- [x] Integrity flags never change a score without a human decision
- [x] No clipboard contents, webcam or screen recordings stored
- [x] Accommodation setting disables signals that could cause false positives
- [x] Group discussion with AI moderator and participants
- [x] Fairness report and calibration report scripts
- [x] Data export, account deletion, retention jobs
- [x] DRAFT legal pages (Terms, Privacy, Grievance, Cookies, Integrity)

## Production launch

- [x] Scoring integrity (anchors, verbatim evidence, second judge, dispute)
- [x] Interview integrity and resilience (metadata, server timers, reconnect)
- [x] Aggregation safety (`MIN_GROUP_SIZE`, complementary and differencing)
- [x] Readiness v2 documented in `docs/readiness.md`
- [x] Analytics with pseudonymous ids and no-op fallback
- [x] Production guard (mock, demo, debug, secrets, CORS, http, memory limits, demo rows)
- [x] Content gate (`CONTENT_GATE_ENABLED`, `status=reviewed` only in production)
- [x] Calibration gate (`CALIBRATION_PASSED` banner)
- [x] 429/quota backoff and circuit breaker
- [x] Application-level hard daily spend cap
- [x] Prompt-injection suite: 15 resumes + 8 answers
- [x] Route-by-route authorisation test (171 checks)

## Owner's work (cannot be done in code)

- [ ] Google Cloud project, billing, budget alerts
- [ ] OAuth client with staging and production redirect URIs
- [ ] Domain, TLS, email sender with SPF/DKIM/DMARC
- [ ] Mentors write and review real questions, anchors and key points
- [ ] ≥50 blind-scored interviews, then the calibration report meets kappa
- [ ] Legal review of the DRAFT pages and the college integrity policy
- [ ] 5-student usability test
- [ ] Cloud deployment (staging, then production)
