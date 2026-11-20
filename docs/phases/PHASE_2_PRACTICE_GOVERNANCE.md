# Phase 2 — Practice, Governance and Integrity

> **State:** ✅ **Complete (100%) — every feature behind a flag that defaults off**
> **Purpose:** turn a mock-interview demo into a preparation *platform*: branch tracks, a roadmap,
> aptitude and coding assessments, group discussion, human mentor review, peer practice, voice, and
> the governance that makes any of it safe to run in a college.
> **Sub-slices:** 2A → 2H (eight).

---

## 1. What this phase had to achieve

| Requirement | Why |
| --- | --- |
| Branch tracks + bridge resume | A mechanical student and a CS student need different questions |
| Deterministic roadmap | "What do I do next?" is the most common student question |
| Aptitude and coding assessments | Placements test these, not only interviews |
| Group discussion | Part of a real placement process |
| Human mentor review, **blind** | An AI-only score is not credible without a human check |
| Peer practice | Rehearsal without an AI |
| Voice | Interviews are spoken |
| Integrity signals | Assessment mode needs *some* signal — bounded by policy |
| Consent ledger, export, deletion | DPDP compliance; a college will ask |

---

## 2. Sub-slice 2A — Branch tracks

* `services/tracks.py`, `routes/tracks.py`, `prompts/v2/bridge_resume.md`.
* A track carries: branches, target roles, round plan, rubric weight variant, question set,
  project probe mode, resume rules.
* **Bridge resume**: a non-CS student's resume is re-framed for a target track — rephrase only, never
  invent (same `services/safety.py` guard as Phase 1).
* **Flag:** `TRACKS_ENABLED`.

## 3. Sub-slice 2B — Roadmap

* `services/roadmap_planner.py` (deterministic), `services/roadmap.py`, `models/roadmap.py`.
* Skill graph with prerequisites, time budget, deadline back-planning.
* **Flag:** `ROADMAP_ENABLED`.
* **Known limitation:** the planner's input is *proficiency + profile*, **not** the scored rubric
  weaknesses from interviews. The feedback screen's "improve your weakest criterion" is a copy line,
  not a roadmap task. → tracked for Phase D (D3).

## 4. Sub-slice 2C — Human mentor review (blind)

* `services/mentors.py`, `routes/reviews.py`, `models/human.py`.
* Onboarding, conduct agreement, calibration, conflict-of-interest, queue, **blind review** — the
  mentor scores **before** the AI score is revealed.
* Human and AI scores live in **separate fields** (`HumanScore` vs `interviews.rubric_scores`).
* **Peer scores never feed readiness or college analytics** — `counts_toward_readiness=False`,
  enforced and tested.
* **Flags:** `HUMAN_MOCK_ENABLED`, `MENTOR_REVIEW_ENABLED`.
* **P0 defect found later:** an *unassigned* mentor could read a queued review. Fixed in Phase A.

## 5. Sub-slice 2D — Peer practice

* Question cards exchanged plus structured feedback, **not** a spoken exchange (documented as out of
  scope for Phase 2).
* **Flag:** `PEER_ROUNDS_ENABLED`.

## 6. Sub-slice 2E — Live sessions

* Slot booking and mentor sessions.
* **Flag:** `LIVE_SESSIONS_ENABLED`.

## 7. Sub-slice 2F — Assessments

| Feature | Files |
| --- | --- |
| Timed aptitude assessments, grading, batch | `routes/assessments.py`, `services/assessments.py`, `models/assessment.py` |
| Coding practice (isolated execution) | `providers/sandbox` + Judge0 profile, `components/phase2/coding-playground.tsx` |
| Group discussion with an AI moderator | `routes/gd.py`, `prompts/v2/gd_*.md` |

* **Flags:** `APTITUDE_ENABLED`, `CODING_TESTS_ENABLED`, `GD_ENABLED`, `ASSESSMENT_MODE_ENABLED`.
* **Critical design rule honoured:** code executes **only** in Judge0, never in the API process
  (`AGENTS.md` §5).
* **Known limitation:** 4 seeded problems, no topic tree, no editorial, **Judge0 never verified in
  CI**. → Phase C (C1), risk R12.

## 8. Sub-slice 2G — Voice

* `routes/voice.py`, `providers/stt`, `providers/tts`, `components/phase2/voice-recorder.tsx`.
* Google Cloud adapters exist behind `STTProvider`/`TTSProvider`; the mock works end to end.
* **Audio is deleted immediately after transcription** — only the transcript is kept
  (`AGENTS.md` §5).
* **Flag:** `VOICE_ENABLED`.
* **Status: class 4 (mock/untested live).** The real adapters have never run against a live project.

## 9. Sub-slice 2H — Integrity and governance

### Integrity signals

`routes/integrity.py`, `services/integrity.py`, `models/` integrity tables.

* **Metadata only.** Tab-hidden counts, paste **lengths**, focus changes.
* **Never**: clipboard contents, keystrokes, webcam, screen capture (`AGENTS.md` §14).
* Flags never change a score.
* Per-turn and per-interview levels; an accommodation setting; a review queue; a student contest flow.
* **Flags:** `INTEGRITY_ENABLED`, `INTEGRITY_SIGNALS_ENABLED`.

### Consent, privacy, retention

| Feature | File |
| --- | --- |
| Consent ledger (DPDP): purpose, version, grant/revoke times | `models/compliance.py`, `services/consent.py` |
| Data export | `routes/privacy.py` |
| Complete account deletion (rows, storage objects, pseudonymous analytics ids) | `routes/account.py`, `services/privacy.py` |
| Retention job | ARQ worker cron |
| Age gate with guardian consent under 18 | `services/consent.py` |
| DRAFT legal pages | `frontend/src/app/legal` |

**P0 defect found later:** the officer analytics consent read did not honour the ledger correctly.
Fixed in Phase A.

### Analytics, content gate, calibration

* `ANALYTICS_ENABLED`: pseudonymous funnel events, allow-listed properties, no-op fallback. **No PII.**
* **Content gate:** every placeholder question/resource is listed with a reviewer action; production
  scoring uses `reviewed` questions only.
* **Calibration:** `CALIBRATION_PASSED` controls the "being calibrated" banner.
* **Flag:** `STUDY_ENABLED` — *declared for these pilot tools.* **Discovery in Phase A: it gated
  nothing, and the endpoints were open to any admin.** Fixed in A3.

### Internationalisation

* `messages/{en,hi,bn}.json`, `lib/i18n.test.ts` (key parity, no empties, matching placeholders).
* **Flag:** `I18N_ENABLED`.
* **Defect found later:** `bn.json` was **mojibake** — correct Bengali had been decoded as Latin-1.
  Fixed in Phase A (A1).

---

## 10. Tests introduced

| Test file | Proves |
| --- | --- |
| `tests/phase2/test_human_review_blind.py` | a mentor cannot see the AI score before submitting; **peer scores stay out of readiness** |
| `tests/phase2/test_assessments_voice_gd.py` | timed grading, voice transcript path, GD scoring |
| `tests/phase2/test_launch_integrity.py` | integrity levels, contest flow, production content gate |
| `tests/phase2/test_tracks_roadmap.py` | tracks, bridge resume, deterministic planner |
| `tests/security/injection/test_injection_suite.py` | injection across every untrusted surface |

---

## 11. Acceptance criteria — all met

- [x] Every Phase 2 feature sits behind a flag, **off by default**
- [x] A flag-off route returns 404, not 403 (no existence leak)
- [x] Peer scores cannot feed readiness — asserted
- [x] Human and AI scores are stored separately and blindness is enforced
- [x] Integrity signals are metadata only — asserted
- [x] Code executes only in Judge0
- [x] Consent ledger revocation takes effect immediately
- [x] Account deletion removes rows, objects and analytics ids

---

## 12. Defects found later, traceable to this phase

| # | Defect | Severity | Fixed in |
| --- | --- | --- | --- |
| D-P2-1 | Mentor authz: unassigned mentor could read a queued review | **P0** | Phase A (A1) |
| D-P2-2 | Officer consent read did not honour the ledger | **P0** | Phase A (A1) |
| D-P2-3 | `STUDY_ENABLED` gated **nothing**; L6 pilot endpoints open to any admin | **High** | Phase A (A3) |
| D-P2-4 | Two flag sources (`feature_flags` dict vs booleans) could disagree | Medium | Phase A (A3) |
| D-P2-5 | Duplicate `phase2.{en,hi,bn}.json` files | Low | Phase A (A1) |
| D-P2-6 | `STUDY_ENABLED` appeared in `SETUP.md` but not in what operators could find | Low | Phase A |

---

## 13. What remains

Phase 2 is **complete in scope**, but several parts are complete *only against mocks*:

| Item | State | Where it goes next |
| --- | --- | --- |
| Judge0 execution | Unverified in CI | Phase C (C1) / D4 |
| Live Google STT/TTS | Never run live | Needs a credential → **stop-and-ask** |
| Coding practice depth | 4 problems, no topic tree, no editorial | Phase C (C1) |
| Core CS content | 12 links, no lessons or quizzes | Phase C (C2) |
| Roadmap fed by interview weaknesses | Input is proficiency only | Phase D (D3) |
| Content gate **UI** | API complete, no admin page | Phase D (D1) |
| Calibration sets, anchors editor | API only | Phase D (D1) |
| Peer room | Cards, not a spoken exchange | Phase E (E1) |
| Live sessions | Booking exists; verification pending | Phase E (E2) |
