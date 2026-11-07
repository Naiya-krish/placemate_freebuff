# Phase 2: Depth

**Prerequisite:** Gate 1 passed. Ideally the pilot has started on Phase 1 and you have mentor-rated interviews. Phase 2 features are driven by what the pilot shows students need, so you may skip or reorder slices.

Slice order (risk and value ordered):

| Slice | Feature | Why here |
|---|---|---|
| 2A | Feature flags and regional languages (i18n) | Cheap, unlocks later slices |
| 2B | Branch tracks (ECE, AI/DS, core-to-IT) | Mostly configuration, high value |
| 2B2 | Domain roadmap engine (see `02_ADDENDUM_ROADMAP_AND_INTEGRITY.md`) | Trains students for a specific domain job |
| 2C | Human mock interviews, part 1: mentors, blind review | Gives trust and calibration data |
| 2D | Human mock interviews, part 2: peer rounds and live sessions | Builds on 2C |
| 2E | Voice interviews | Highest risk, so later |
| 2F | Aptitude and coding tests | Needs sandbox |
| 2F2 | Assessment integrity (see `02_ADDENDUM_ROADMAP_AND_INTEGRITY.md`) | Stops copy-and-paste cheating in college-run tests |
| 2G | Group-discussion practice | Lower priority |
| 2H | Fairness audit, calibration integration and Phase 2 gate | Closes the phase |

Feature flags added in Phase 2 (all off by default): `I18N_ENABLED`, `TRACKS_ENABLED`, `HUMAN_MOCK_ENABLED`, `MENTOR_REVIEW_ENABLED`, `PEER_ROUNDS_ENABLED`, `LIVE_SESSIONS_ENABLED`, `VOICE_ENABLED`, `APTITUDE_ENABLED`, `CODING_TESTS_ENABLED`, `GD_ENABLED`.

---

## Slice 2A: Orientation, flags and regional languages

```
Read AGENTS.md. This is slice 2A of Phase 2. Phase 1 is complete.

STEP 0 (no coding yet): read README, ARCHITECTURE, PLANNING, WORKING, SECURITY and docs/*. Run the full test suite and report. If anything fails, fix it first. Summarise the current architecture in 10 lines. Add the Phase 2 task checklist (slices 2A to 2H) to PLANNING.md. Add all Phase 2 feature flags to config and .env.example, all false.

Then build I18N_ENABLED:
1. next-intl UI i18n with English, Hindi and Bengali. All UI strings in JSON message files; adding a language must be a JSON-only change. No hardcoded strings in components.
2. Language selector in settings and onboarding; stored per user.
3. Interview language selector: question language and answer language. The rubric, scoring scale and schema stay identical across languages. Feedback is generated in the student's language. Use versioned prompt files with a language parameter.
4. Right-to-left safe layout utilities (for future languages), correct fonts for Devanagari and Bengali scripts.

Tests: language switching; missing-key detection test that fails CI when a key exists in English but not in another language; scoring schema stability across languages on the mock provider; no hardcoded user-facing strings in components (lint rule or test).

Finish with the end-of-slice report.
```

**You verify:** switch the UI to Hindi and Bengali on desktop and phone; take a mock interview in Hindi; `make test`.

---

## Slice 2B: Branch tracks

```
Read AGENTS.md. This is slice 2B: branch tracks. Orient first (tests green, short summary). Works behind TRACKS_ENABLED.

Build config-driven tracks, not hard-coded branches:
1. Tables and migrations: Track, TrackQuestionSet, TrackRubric, TrackResumeRule. Admin UI to create and edit tracks, question sets (CSV import), rubric weight variants and resume rules.
2. Track recommendation at onboarding from branch and target role; the student can override.
3. ECE / EE / EEE: dual-track toggle (VLSI or embedded vs software rounds) with separate question sets.
4. AI / DS: project deep-dive mode that probes data cleaning, leakage, baselines, metrics and deployment, plus maths, statistics and ML-theory questions from the bank. Seed placeholder questions only; mentors will review real ones.
5. Mechanical / Civil / Chemical: IT-pivot roadmap (aptitude, basic SQL and Python) and a **Bridge Resume Builder** that rephrases REAL core work in transferable terms. It must never invent skills, tools or metrics. Unsupported claims are flagged as gaps with a suggestion of what real evidence to gather.
6. The rubric structure stays the same across tracks; only weights and question sets may vary, and the variant is visible to the student.

Tests: track config drives the interview (switching track changes the question set); the bridge resume guard (a test that fails if any generated claim is not traceable to the source resume); track recommendation rules; admin CRUD permissions (students cannot edit tracks).

Finish with the end-of-slice report.
```

**You verify:** create each track, run a short interview in each; try the bridge builder on a mechanical project resume and check nothing is invented.

---

## Slice 2C: Human mock interviews, part 1 (mentors and blind review)

```
Read AGENTS.md. This is slice 2C: human mock interviews, part 1. Orient first. Works behind HUMAN_MOCK_ENABLED and MENTOR_REVIEW_ENABLED.

Context: PlaceMate is a hybrid. AI gives volume; humans add trust and ground-truth ratings. AI triage decides where scarce mentor time goes. Human and AI scores are stored separately and mentors score BLIND.

Build:
1. Roles and models (migrations): Mentor role (faculty, senior, alumnus) with verification status tied to the college; MentorProfile (languages, branches, weekly cap); ReviewRequest (interview, reason: flagged | milestone | requested, status, assigned mentor); HumanScore (use the Phase 1 table: source, rater, blind flag, rubric version, per-criterion scores, comments); ConflictDeclaration; MentorCalibrationSet and MentorCalibrationResult; MentorRating (student rates mentor feedback usefulness); AuditLog entries for every mentor view.
2. Mentor onboarding: accept the code of conduct and confidentiality terms (stored with version and timestamp); complete a short calibration exercise on 5 pre-scored sample interviews; admin approves the mentor.
3. AI triage (configurable thresholds in admin settings): create a ReviewRequest when an answer is flagged for high variance or disputed, when a student reaches a milestone (for example every 5th interview), or when the student asks. All other interviews stay AI-only.
4. Assignment: random among eligible mentors matching language and branch, respecting weekly caps and declared conflicts (same close contact, same project team, self). If no mentor is available, queue and show the student an honest wait estimate; offer a transcript review in English as fallback.
5. Mentor review screen: shows the resume (only what the student agreed to share) and the transcript, **never the AI score**. The mentor fills the same rubric per criterion plus comments. Access link is time-limited and expires after submission or after a set period.
6. Reveal step: after the human submits, show the student both scores side by side with reasons. If the gap exceeds a configurable threshold, mark the interview "AI and human disagree" and add it to an admin queue to review the rubric and prompts.
7. Student UI: "Request mentor review", status tracking, and a rating of how useful the feedback was. Human scores appear as "Mentor-reviewed" and never overwrite the AI score.
8. Admin dashboard: mentor load, queue wait time, per-mentor agreement with calibration and with other mentors on double-scored samples, disagreement rate. Support double-scoring of a configurable sample of reviews by a second mentor.
9. Safety: a report button on every human interaction, admin review queue, audit log, and the ability to suspend a mentor.
10. Privacy: consent for sharing resume and transcript with a mentor is captured per request; mentors see the minimum; export for calibration is anonymised.

Tests: mentor cannot see the AI score before submitting (API and UI); human and AI scores are stored in separate fields and never merged; conflict rules block assignment; weekly cap respected; time-limited link expires; unauthorised users cannot open a review; consent required before sharing; audit log written on every view; triage rules create requests only in the three cases; per-mentor agreement calculation correct on fixtures; reveal flags the disagreement threshold.

Finish with the end-of-slice report.
```

**You verify:** create a mentor, assign a review, confirm the AI score is hidden until submission, check the audit log, trigger a disagreement.

---

## Slice 2D: Human mock interviews, part 2 (peer rounds and live sessions)

```
Read AGENTS.md. This is slice 2D: peer rounds and live mentor sessions. Orient first. Works behind PEER_ROUNDS_ENABLED and LIVE_SESSIONS_ENABLED. Slice 2C must already pass.

Build:
1. Peer rounds: a student invites a classmate (same college only) or joins a matching pool. The AI generates **question cards** from the partner's resume and chosen track. The interviewer follows a guided rubric sheet. Both students give each other feedback in a structured form. Peer scores are **practice only**: never part of readiness scores or officer analytics (enforced in the data layer and tested).
2. Live mentor sessions: mentors publish availability slots. Students see slots in their own time zone and book one. The booking creates a meeting link through a MeetingLinkProvider interface (mock + a simple "paste an external link" implementation; no in-app video yet). Automatic reminders by email or notification (mock providers), one-click reschedule, cancellation rules.
3. Credits and no-shows: each student gets a limited number of live-session credits per period (configurable). A no-show uses a credit and records a strike after a configurable threshold; a mentor no-show gives the student a free rebooking with priority. Backup-mentor queue for cancellations.
4. During or after the session the mentor fills the same rubric (blind with respect to the AI score where the session was linked to an AI interview). Optional session notes. Recording is off by default and allowed only with explicit per-session consent from the student; the platform never stores recordings in this slice.
5. Side-by-side reveal for live sessions, same disagreement logic as 2C.
6. Safety and conduct: verified college-affiliated mentors only, platform-generated links, report and block buttons for both sides, admin moderation queue, code-of-conduct acceptance before the first booking.
7. Matching: language and branch preferences; avoid repeat pairings in peer rounds within a period.
8. Admin: capacity planning view (slots versus demand), no-show rate, completion rate, report rate.

Tests: peer scores never appear in readiness or officer endpoints; peers from different colleges cannot match; booking and time-zone conversion; credits and no-show logic; double-booking prevented (race condition test); reminders scheduled; consent required for any recording flag; reports reach the moderation queue; blocked users cannot book each other.

Finish with the end-of-slice report.
```

**You verify:** book a mock slot, run a peer round between two seeded students, trigger a no-show, file a report.

---

## Slice 2E: Voice interviews

```
Read AGENTS.md. This is slice 2E: voice interviews. Orient first. Works behind VOICE_ENABLED.

Build:
1. Provider interfaces with mocks: STTProvider and TTSProvider (real Google or Whisper adapters behind flags).
2. Browser recording with MediaRecorder; chunked upload over the existing WebSocket with size and duration limits. Microphone permission handling with clear messages and an automatic fall back to text mode.
3. Interview room: animated orb or waveform, push-to-talk and auto-detect modes, live transcript the student can **edit before submitting**, low-confidence words highlighted so they can fix them.
4. PRIVACY: delete raw audio immediately after transcription; keep the transcript only. A test must prove no audio file remains in storage or on disk.
5. FAIRNESS: the **content score uses the transcript only**. Delivery metrics (pace, filler words, pauses) are computed separately and shown as non-scored coaching tips. Never lower the content score for accent or ASR errors.
6. TTS for the interviewer's questions with a mute toggle and a transcript always visible for accessibility.
7. Cost control: per-user minute budgets for STT and TTS.

Tests: mock voice pipeline end to end; no-audio-retention; content score identical for the same transcript regardless of delivery metrics; upload limits; permission-denied fallback; Playwright flow for one voice interview using a fake audio device.

Finish with the end-of-slice report.
```

**You verify:** run a voice interview on your phone; edit a mis-heard word; check the storage folder is empty of audio.

---

## Slice 2F: Aptitude and coding tests

```
Read AGENTS.md. This is slice 2F: aptitude and coding tests. Orient first. Works behind APTITUDE_ENABLED and CODING_TESTS_ENABLED.

Build:
1. Aptitude: timed multiple-choice engine with sections, negative marking option, question-bank CSV import with validation, per-topic analytics, review mode with explanations.
2. Coding: a sandbox using self-hosted Judge0 (or an equivalent) in docker-compose on its own network. **No network access from the sandbox, unprivileged user, CPU, memory, process-count, output and time limits.** User code NEVER runs in the API process. Languages: Python, Java, C++.
3. Problem bank with test cases (hidden and visible), a code editor in the UI, run and submit, clear verdicts (accepted, wrong answer, time limit, compile error).
4. Anti-abuse: rate limits on runs, size limits on code, a queue with backpressure.
5. Results feed the readiness score as separate, clearly labelled components with their own weights visible to students.

Tests: sandbox limit tests (infinite loop, fork bomb, memory hog, file read outside the sandbox, network call) all contained; wrong and correct submissions graded; hidden test cases not exposed through any API response; CSV import edge cases; timing and negative marking maths.

Finish with the end-of-slice report.
```

**You verify:** submit an infinite loop and a network call from the editor and confirm both are safely stopped.

---

## Slice 2G: Group-discussion practice

```
Read AGENTS.md. This is slice 2G: group-discussion (GD) practice, text first. Orient first. Works behind GD_ENABLED.

Build:
1. An AI moderator and 2 to 3 simulated participants with different stances discuss a topic from a reviewed topic list. The student joins by typing; turn-taking rules; time limit.
2. Rubric (visible beforehand): participation, structure, listening and relevance, balance of views, conclusion. Same scoring pipeline principles: structured output, schema validation, 3 samples, median, versions stored.
3. Feedback report with transcript highlights.
4. Optional mixed GD later with real peers (leave interfaces ready; do not build now).
5. Guardrails: topics avoid hate, harassment and live political campaigning; simulated participants never produce abusive content; untrusted student text is delimited.

Tests: topic list moderation; scoring schema; injection attempts in the student's messages; turn-taking and time limit logic.

Finish with the end-of-slice report.
```

---

## Slice 2H: Fairness audit, calibration and Phase 2 gate

```
Read AGENTS.md, CHECKLIST.md and SECURITY_CHECKLIST.md. This is slice 2H: no new features.

Do:
1. Build scripts/fairness_audit.py: takes labelled test transcripts or audio across accents, languages and branches; reports score gaps and word-error rate per group; writes docs/fairness-report.md. Use synthetic or consented test data only.
2. Build scripts/calibration_report.py: compares AI scores to **blind human scores** from HumanScore and reports weighted kappa, rank correlation, per-criterion bias, and mentor-to-mentor agreement. Works on anonymised exports.
3. Walk SECURITY_CHECKLIST.md sections 8, 9 and the human-interview items; record Pass, Fail or Not applicable with evidence in docs/security-review-phase2.md. Fix every P0 Fail.
4. Update README, ARCHITECTURE (new diagrams), WORKING, SECURITY (sandbox, audio, human-session threats), CHANGELOG and CHECKLIST.md.
5. Run the whole test suite and a fresh-clone start.

Report honestly any gate item that is not met.
```

**Gate 2:** a student can complete a voice interview in a chosen language and track; content score is separate from delivery tips; human reviews are blind and separate from AI scores; peer scores never enter analytics; the sandbox contains hostile code; the fairness report exists; all tests and CI pass.
