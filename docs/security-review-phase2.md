# Phase 2 security review (Gate 2)

Covers `SECURITY_CHECKLIST.md` sections 8, 9 and the human-interview items, checked
against the real code.

## 8. Human mock interviews, mentors and peer rounds

| Item | Status | Evidence |
| --- | --- | --- |
| Mentors score blind; the AI score is not in the review payload | Pass | `mentors.mentor_view` returns no score fields; `tests/phase2/test_human_review_blind.py::test_mentor_payload_has_no_ai_score` |
| Human and AI scores are stored separately | Pass | `human_scores` table; the interview row score is unchanged (test asserts equality) |
| Assignment respects conflicts and weekly caps | Pass | `mentors.conflicts`, `weekly_load`; conflict test asserts queueing instead of assignment |
| Review access is time-limited | Pass | `ReviewRequest.expires_at`, `_assert_accessible` returns 410 |
| Unassigned mentors are denied | Pass | `_assert_accessible` rejects a `None` owner (a queued review used to fall open); test `test_unassigned_mentor_cannot_open_review` returns 403 |
| Consent is required before sharing a transcript | Pass | `request_review` raises `consent_required`; test covers it |
| Every mentor view is audited | Pass | `audit.log(action="mentor.view_transcript")` with redacted meta |
| Peer scores never enter readiness or analytics | Pass | `counts_toward_readiness=False`; readiness never reads human scores; test |
| Peers from different colleges cannot match | Pass | `_same_college`; test asserts 404 |
| Blocked users cannot book or match | Pass | `_blocked` checked in invite, pool and booking |
| A report reaches a moderation queue | Pass | `conduct_reports` + `GET /reports/mine` |
| No recording by default | Pass | `recording_consent` defaults false; the booking route rejects it as unsupported |

## 9. Voice and assessments

| Item | Status | Evidence |
| --- | --- | --- |
| Raw audio deleted immediately | Pass | `voice.transcribe` holds bytes in memory only; test asserts the audio directory is unchanged |
| Voice requires consent | Pass | `consent.require(db, user, "voice_processing")`; test |
| Delivery metrics never affect the content score | Pass | computed in `voice.delivery_metrics`, scored=False; scoring reads the transcript only |
| Upload size and duration limits | Pass | 8 MB and 300 s in the transcribe route |
| User code never runs in the API process | Pass | `providers/sandbox.py` only calls Judge0; the mock executes nothing |
| Sandbox has no network and has limits | Pass | compose sets `ENABLE_NETWORK=false`, CPU/wall/memory/process limits, internal network |
| Hidden test cases are never returned | Pass | grading filters `hidden`; test asserts no hidden expected output appears |
| Rate limits on code runs | Pass | `@limiter.limit(settings.rate_limit_code_run)` |
| Server-side deadlines | Pass | `attempt.deadline_at` checked on every answer |
| Integrity signals are metadata only | Pass | `ALLOWED_SIGNALS`/`CLIENT_SIGNALS` allow-lists; tests inspect stored rows |
| Flags never change a score | Pass | `integrity` has no scoring import; test asserts the score is identical |
| Reviewer decides; nothing automatic | Pass | `POST /integrity/flags/{id}/decide` writes a decision and `score_changed: false` |
| Students can read and contest their signals | Pass | `GET /integrity/interviews/{id}`, `POST .../contest` |
| Accommodations disable signals | Pass | `record_signals` skips disabled types; test |
| Assessment mode needs disclosure consent | Pass | `ensure_consent_for_assessment`; test asserts 409 then success |
| Practice mode records no signals | Pass | test asserts zero signal rows |

## 2A-2B: i18n, tracks and roadmap

| Item | Status | Evidence |
| --- | --- | --- |
| Missing translation key fails CI | Pass | `frontend/src/lib/i18n.test.ts` compares all three catalogues and placeholders |
| Scoring schema identical across languages | Pass | the schema is language-independent; `GET /rubrics/active` returns identical criteria |
| Students cannot edit tracks | Pass | `tracks.create_track` requires admin/faculty; route test |
| Bridge resume cannot invent facts | Pass | same `check_suggestion_evidence` guard; blocked claims become gaps |
| Roadmap works with the LLM off | Pass | planner is pure Python; test with `kill_switch_llm` |
| Planner rejects unknown resource links | Pass | resources come from `learning_resources` only |
| Officer skill gaps are suppressed | Pass | `officer_gap_view` returns nothing below `MIN_GROUP_SIZE` |

## Cross-cutting

| Item | Status | Evidence |
| --- | --- | --- |
| Every new route is authorised | Pass | the route-enumeration test grew to cover all Phase 2 routes |
| New tables carry `college_id` and cascade | Pass | `TenantMixin`; migration has the foreign keys |
| No secrets in new configuration | Pass | all new variables are non-secret or documented as secrets in `.env.example` |
| No PII in audit or analytics | Pass | allow-lists in `audit._scrub` and `analytics_events.SAFE_PROP_KEYS` |

## Open findings

| ID | Severity | Finding | Plan |
| --- | --- | --- | --- |
| P1-1 | P1 | Officer/admin TOTP MFA enrolment not built | Build in L5 before a staff account sees cohort data |
| P1-2 | P1 | Judge0 path untested in CI (mock only) | Add a Docker-enabled integration job |
| P2-1 | P2 | Google STT/TTS adapters untested against a live project | Verify during the owner's setup step |
| P2-2 | P2 | Question pool is placeholder content | Mentors must review before assessment mode is on |

No P0 finding remains open. Sandbox containment, blind review, peer-score exclusion and
audio non-retention are each backed by a test.
