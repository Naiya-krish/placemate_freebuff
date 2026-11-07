# PlaceMate: Production Launch Track (demo to real users)

Use this after the integration audit and fix batches in `INTEGRATION_GUIDE.md` (tag `phase1-reconciled`). It takes the committed demo to a website that real students at a pilot college can use safely.

It keeps what was good in the pasted launch prompt and fixes its problems: stages were too large for one session, a few steps were out of order, and some gaps were missing (see "What this version adds" at the end).

## Recommended order

| Step | Stage | Purpose |
|---|---|---|
| 1 | L0 Reality audit and two quick fixes | Find every demo shortcut; fix contradictions |
| 2 | L1 Scoring integrity | Scores that are grounded, verifiable and disputable |
| 3 | L2 Interview integrity and resilience | Paste/tab signals, server timers, reconnect |
| 4 | L3 Aggregation safety, readiness, analytics, parsing | Privacy of cohort data; defined readiness; real resumes |
| 5 | L4 Privacy, consent and legal | DPDP-aligned consent, export, deletion, legal pages |
| 6 | L5 Production guards and staging | Safe config; staging on Google Cloud; support path |
| 7 | L6 Content, calibration tooling | Reviewed content; blind mentor rating; study fields |
| 8 | **ALPHA (human work)** | 15-20 consenting volunteers on staging; collect interviews for calibration |
| 9 | L7A-L7D Reliability, observability, security, accessibility | Hardening on real usage |
| 10 | L8 Production deploy and private beta | Invite-only launch |

Why alpha sits between L6 and L7: you need real interviews to calibrate the scores, but real students must only touch the system after consent (L4), guards (L5) and review tooling (L6) exist. Run the alpha on **staging**, with the "scores are being calibrated" banner on.

Phase 2 slices (voice, tracks, human mock interviews, tests, GD) come **after** beta feedback. The roadmap engine (2B2) is the best first one. Phase 3 (billing, hierarchy, recruiters, public API) waits until a college asks for it.

## Paste before every stage

```
Read AGENTS.md, docs/PROJECT_MAP.md and docs/PHASE1_GAP_REPORT.md. The research paper (latest version) is the source of truth for scoring, integrity, privacy and pilot design.

Rules for this stage:
1. Existing working code wins. The demo is committed and tagged. Do not rewrite it. Every change is additive: new Alembic migrations only, new columns nullable or defaulted, new behaviour behind a feature flag (off by default until its tests pass).
2. Orient first: run tests, lint and type checks and report results. Fix failures before starting.
3. Keep Vertex AI (Gemini) as the default LLM provider with the same SDK, auth method and environment variable names. Keep the mock provider for tests and demos. If you need a real credential, project ID, or an API enabled in Google Cloud, STOP and tell me exactly what to create. Never invent or print keys.
4. Resume text and student answers are UNTRUSTED data: delimit them, never let them change instructions, validate model output with Pydantic.
5. Every fix needs a test or a measurable before/after number. Never weaken an existing control.
6. Small decisions: choose the simplest option and record an ADR in docs/adr/. Big decisions (privacy, pricing, product behaviour) or two failed fix attempts: STOP and ask.
7. Scores are practice guidance, not hiring decisions. Show that wherever a score appears.
8. Do this stage only. Do not start the next stage. End with the end-of-slice report (changed, commands run and results, assumptions, gaps, "You verify", next stage).
```

---

## L0: Reality audit and quick fixes

### L0a: Read-only audit

```
This is stage L0a: a READ-ONLY audit. Do not change code. Create only docs/LAUNCH_GAP_TABLE.md and docs/REAL_MODE_REPORT.md.

1. Demo shortcuts: find every place where demo behaviour is baked in: mock provider as default, dev login, seeded demo users, hardcoded keys or URLs, localhost origins, debug flags, instant fake responses, placeholder questions, placeholder skills or resources, sample data served to users.
2. Real-mode walkthrough with Playwright as a brand-new user, using real-mode config (LLM_PROVIDER set to Vertex AI). If credentials are missing, STOP and tell me what to provide. Do not print secrets. Cover: sign up, consent, upload (10 MB file, .exe renamed to .pdf, empty file, scanned image-only PDF, a resume with Hindi or Bengali text, a two-column resume), score, interview, report, dashboard; a second student in another browser (isolation); dropped connection mid-interview; budget limit reached; slow LLM responses (loading states); mobile viewport. Report what happens, with logs from the api and worker.
3. Compare the code with stages L1 to L8 of docs/05_PRODUCTION_LAUNCH.md (I will paste the stage list). For every requirement mark Exists, Partial or Missing, with evidence.
4. List risks you can see in how Vertex AI is called: timeouts, retries, 429 handling, model name pinning, regions.

Finish with a prioritised list: P0 (security, data loss, broken core flow), P1, P2.
```

### L0b: Two quick fixes

```
This is stage L0b. Two fixes, with tests.

1. Rename the rubric criterion "Project ownership" to "Project understanding" (a text answer cannot prove who built a project). Add rubric version 2 as a new migration: technical correctness 30, project understanding 25, problem solving 20, communication 15, role fit and professionalism 10. Existing scores keep their old rubric version. Update seed data, UI labels, docs/rubric.md and tests.
2. Add one config value MIN_GROUP_SIZE (default 10). Replace every hard-coded small-group threshold (dashboards, exports, any analytics). Test that nothing below the threshold is shown.
```

**You verify:** read both reports; check that real-mode failures match what you saw by hand.

---

## L1: Scoring integrity

```
Stage L1: scoring integrity. Works behind new flags where behaviour changes.

1. Questions: add reference_key_points (JSON), status (draft | reviewed | flagged), reviewed_by, reviewed_at. Add a "flag this question" action for students; flagged questions leave rotation until reviewed. Scoring-critical technical rounds will use reviewed questions only (enforced in stage L6).
2. Anchors: rubric anchored example answers per criterion and level (versioned data; may be empty until mentors write them). The scoring prompt now includes rubric version, question, answer, anchors and reference key points, so the judge is not grading from memory.
3. Pipeline: structured JSON (score and quoted evidence per criterion), Pydantic validation, bounded retry, then status scoring_failed (never invent a score; show "scoring delayed" and queue a retry). Three samples at low temperature, median per criterion, store rubric version, prompt version, model id and ALL samples, variance flag to needs_review.
4. Evidence check: every quoted evidence snippet must appear verbatim in the student's answer (deterministic check). Snippets that fail are dropped and the criterion is marked low confidence. Feedback must not state facts that are not in the resume or transcript.
5. Optional second-model cross-check (SECOND_JUDGE_SAMPLE_RATE, default 0); disagreement sets needs_review. Student "dispute this score" button that creates a DisputeRequest in a review queue (design the table so slice 2C can extend it).
6. Show the score disclaimer everywhere a score appears, plus a "scores are being calibrated" banner controlled by CALIBRATION_PASSED (default false).

Tests: schema, retry then scoring_failed, median, variance flag, evidence-verbatim check, flagged question leaves rotation, dispute creates a queue item, disclaimer and banner shown, injection answers do not change scoring.
```

---

## L2: Interview integrity and resilience

```
Stage L2: interview integrity and resilience. Flag: INTEGRITY_ENABLED (separate from the later assessment mode in slice 2F2; both must share the same signal tables).

1. Signals, METADATA ONLY, sent over the WebSocket per answer: tab-hidden count and seconds, paste or drop count and length, characters typed versus final length, time to first keystroke, composing time. Never store clipboard contents, keystroke contents, webcam or screen capture.
2. Derived integrity_flags per answer and integrity_level per interview (clean | review | low_confidence). Flags NEVER change a score. They label confidence, notify the student neutrally, route to review, and exclude low-confidence interviews from calibration, pilot analysis and (configurable) cohort aggregates. Higher tolerance on mobile. An accommodation setting disables chosen signals. The consent screen discloses all monitoring in plain words.
3. Server-side per-question time limit that continues even if the client is closed.
4. The interviewer must ask at least one probing follow-up per round that refers to the student's own earlier answer or a resume detail. The scorer evaluates consistency across follow-ups under Project understanding.
5. Resilience: persisted server-side interview state, reconnect resumes at the current question, idempotent answer submission (idempotency keys). Test a dropped connection and recovery.

Tests: flags fire but scores are unchanged; low-confidence exclusion from exports and calibration data; no content stored (inspect the database); accommodation disables signals; server timer cannot be bypassed from the client; reconnect and duplicate submission handled.
```

---

## L3: Aggregation safety, readiness, analytics, parsing

```
Stage L3.

1. Aggregation safety: suppress cells below MIN_GROUP_SIZE in the data layer, plus complementary suppression and blocking of differencing attacks (overlapping filters that reveal one student). Apply to dashboards, PDF and Excel exports and any API.
2. Readiness definition: docs/readiness.md with a versioned formula built from separate, labelled components (resume, interview content scores, trend; later aptitude and coding), a configurable "ready" threshold and bands. The ring, next-best-action and the onboarded-to-ready funnel use only this. Store the formula version with each value.
3. Engagement analytics behind ANALYTICS_ENABLED with a no-op fallback: onboarded, resume_uploaded, resume_scored, interview_started, interview_completed, interview_abandoned, score_viewed, score_disputed, streak_extended. Pseudonymous IDs only; never send names, emails, resume text or answers. Metric: percent of onboarded students with 3 or more interviews.
4. Resume parsing robustness: scanned PDFs with OCR, Hindi and Bengali text, two-column layouts, tables, long resumes. Show the student what was parsed and let them correct it before scoring.

Tests: suppression and differencing on fixtures; readiness formula and versioning; analytics events contain no personal data; parsing fixtures for each case.
```

---

## L4: Privacy, consent and legal (DPDP-aligned)

```
Stage L4. Legal text must be marked DRAFT for legal review.

1. Age check at onboarding. Under 18 requires recorded guardian consent or is blocked (configurable). Mark "legal confirmation required".
2. ConsentRecord with purpose, version, granted_at and revoked_at. Separate consents: service, college visibility (opt-in, default off), research use (optional), integrity-monitoring disclosure, analytics. Revocation takes effect immediately everywhere.
3. Endpoints and tests: data export; delete account and all data (scores, resumes, files, embeddings, analytics identifiers); automatic retention jobs; audit log of personal-data access; document the backup-retention policy.
4. In-app pages: Terms, Privacy Policy, grievance contact, cookie notice (DRAFT).
5. Docs: DATA_INVENTORY.md (what, why, where, retention, including every third party: Google Cloud, analytics, error tracking, email provider), PRIVACY.md, DATA_RETENTION.md. Record the data fiduciary and processor decision and the provider data terms as "to be confirmed with the institution". Record an ADR for an India region for Vertex AI, storage and the database; check that the chosen Gemini model is available in that region, and if not, document the cross-border processing for legal review.
6. PlacementOutcome opt-in table (shortlisted, offered, company, date). Scrub personal data from logs, error tracking and analytics (tests).

Tests: consent revocation effect, export contents, deletion completeness, retention job, no PII in logs.
```

---

## L5: Production guards and staging

```
Stage L5. If something requires my Google Cloud account, STOP and list exactly what I must create.

1. Production config guard: the app refuses to start in production with LLM_PROVIDER=mock, dev login enabled, demo seed data present, default or empty secrets, wildcard CORS, or debug mode. One test per case.
2. Staging on Google Cloud (record an ADR for the simplest managed setup): container hosting, managed Postgres with pgvector, managed Redis, object storage, Secret Manager, workload identity (no key files), least-privilege service accounts, private networking where possible, no public buckets, custom domain and TLS. Staging mirrors production.
3. CI/CD: build, test, scan, deploy to staging automatically; production only after manual approval; backward-compatible migration steps; rollback procedure. CI authenticates with workload identity federation, not JSON keys.
4. Transactional email with SPF and DKIM (mock in development).
5. Support path: help contact, in-app feedback and report buttons, admin moderation view.
6. Kill-switch flags for LLM scoring, uploads, integrity and signup. Production seed loads only rubric, reviewed questions and roles, never demo users.
7. Required two-factor or equivalent strong login for admin and officer accounts in production.
```

**You do:** create the project, billing with a budget alert, OAuth client, domain, email sender.

---

## L6: Content gate, calibration and pilot tooling (flag: STUDY_ENABLED)

```
Stage L6. Reuse the HumanScore design from slice 2C if it already exists; if not, create it so 2C can extend it. Do not build two parallel systems.

1. Content gate: a report listing every placeholder question, skill or resource. In production mode, scoring-critical rounds are served only from reviewed content. Admin review queue with reviewer and date. Humans write the real content; do not invent it.
2. Mentor rating screen, BLIND to the AI score, study arm and time point, with at least 2 mentors per item. Reports: mentor-to-mentor agreement (the ceiling), AI versus mentor consensus weighted kappa and rank correlation with bootstrap 95% confidence intervals, per criterion. A frozen, versioned held-out calibration set separate from the tuning set. Target weighted kappa 0.6 per criterion (configurable).
3. Pilot fields: study_arm, interview_phase (baseline | practice | final), question_set A or B (counterbalanced), proctored flag, survey module, and a pseudonymised research export for research-consented users only with small-cell suppression.
4. Fairness checks for text scoring: length-bias coefficient; matched-register test set (formal English, Hinglish, regional phrasing of equal-quality answers); gaps by branch; mixed-language answers must not be penalised under technical criteria. Report in docs/fairness-report.md.
5. Calibration gate: the banner is removed only when an admin sets CALIBRATION_PASSED after the report meets the threshold. Calibration runs on demand or on a schedule, not on every PR with paid calls.

Tests: blinding, research export excludes non-consenting users, kappa and confidence intervals on a known fixture, production content gate.
```

## ALPHA (human work, no prompt)

1. Recruit 15-20 consenting volunteer students. Run them on **staging** with the banner on.
2. Collect at least 50 interviews. Have 2 or more trained mentors score each one blind. Estimate the mentor effort first (roughly 50 interviews x 2 mentors x 15 minutes is about 25 hours).
3. Write the real question bank, anchors and reference key points with mentors.
4. Run the calibration report. If kappa is below target, revise rubric wording and prompts, then re-test on the held-out set.
5. Write your assessment-integrity policy with the college (what counts as a violation, the appeal path).

---

## L7: Hardening (four short stages)

### L7A: Reliability, LLM outage and cost

```
Stage L7A.

1. Load tests (k6 or Locust) for login, upload, WebSocket interviews (concurrent sessions), scoring queue, dashboards. docs/SLO.md with targets sized for expected placement-season peaks and measured results. Fix hotspots with evidence: indexes (EXPLAIN), pooling, caching, queue backpressure, timeouts, retries.
2. Vertex AI protection: handle 429 and quota errors with backoff, circuit breakers, graceful degradation ("scoring delayed", never a fake score). Pin the model version; add a note and a check for model deprecation dates.
3. Cost control: per-user and per-college budgets, an application-level HARD daily spend cap that stops calls (do not rely on Google budget alerts alone; they notify but do not stop spending), anomaly alert, cost-per-student report.
```

### L7B: Observability, backups, runbooks

```
Stage L7B.

1. OpenTelemetry tracing, correlation IDs, structured PII-redacted logs, error tracking with personal-data scrubbing, metrics and alerts (error rate, queue lag, cost spike, scoring failures, integrity-flag spikes), a public status page.
2. Automated Postgres backups, a TESTED restore drill with recorded timings, storage lifecycle rules.
3. Write docs/RUNBOOK.md, docs/DISASTER_RECOVERY.md and INCIDENT_RESPONSE.md (severity levels, a named contact, response times, breach notification steps).
```

### L7C: Security review

```
Stage L7C. Use SECURITY_CHECKLIST.md.

1. Walk the whole checklist and OWASP ASVS Level 2; record Pass, Fail or Not applicable with evidence in docs/security-review-launch.md. Fix every P0 Fail.
2. CI: secret scan, dependency scan, SAST, container scan; fail on high severity.
3. Route-by-route authN and authZ test, tenant isolation tests, upload, SSRF, CSRF, security headers, rate limits, session handling.
4. Expanded prompt-injection suite (hidden text, markup, jailbreaks) proving scoring and tailoring are unaffected. Add output-safety checks so the AI never gives students abusive or harmful content, and never gives legal, medical or financial advice.
```

### L7D: Accessibility and cross-browser

```
Stage L7D.

WCAG AA audit with fixes, keyboard and screen-reader checks (including the interview room and the integrity consent screen), cross-browser and low-bandwidth mobile checks, error boundaries, offline and empty states, Hindi and Bengali font rendering.
```

---

## L8: Production deploy and private beta

```
Stage L8.

1. Create the production environment identical to staging. Run the restore drill and a final load test there; record results.
2. Write docs/LAUNCH_CHECKLIST.md and docs/RELEASE_PROCESS.md. Write docs/BETA_CONFIG.md using the flag table below.
3. Invite-only signup with a capped number of students and one officer account.
4. Run a fresh-clone and production-staging walkthrough with Playwright as a brand-new user: sign up, consent, upload, score, interview, report, dispute, dashboard, export, delete account. Report every failure.
5. Final report: open P0 and P1 items, SLO results, restore-drill result, security and privacy checklist status.
```

### Flags for the private beta

| ON | OFF |
|---|---|
| Text interview, resume pipeline, dashboards, integrity signals, analytics, study fields, mentor rating (mentor accounts only), kill-switch controls | Voice, group discussion, coding and aptitude tests, billing, recruiter access, public API, tracks (until reviewed), human live sessions |

## Definition of done

A real student can sign in with Google, consent, upload a resume, get a score and honest tailoring diffs, complete a resume-grounded text interview with integrity labelling, see a rubric-scored report with the disclaimer, dispute a score, export or delete their data. An officer sees suppressed, aggregate-only analytics. No placeholder content is used in scoring rounds, no mock provider or demo data runs in production, backups are restore-tested, SLOs are met, there are no open P0 or P1 items, no secrets are committed, and all tests and CI pass.

## Things only you can do

- **Content:** mentors write and review the real question bank, anchors and key points.
- **Calibration:** at least 50 blind-scored interviews; keep the "being calibrated" banner until kappa meets the target.
- **Legal and institutional:** college approval, data-fiduciary decision, guardian-consent wording, integrity policy, review of all DRAFT legal pages.
- **Accounts:** Google Cloud project with a billing budget, OAuth client, domain, email sender.
- **People:** alpha volunteers, beta students and one officer.

## What this version adds beyond the pasted launch prompt

| Addition | Why |
|---|---|
| Stages split into small prompts (6 items or fewer) | Large stages get half-finished or skip items |
| L0 reality audit including the "break it on purpose" tests and demo-shortcut hunt | Finds what the demo hides before changing code |
| Alpha step and reordered staging before calibration | Calibration needs real interviews, and real students need consent and guards first |
| Evidence-must-be-verbatim check | Stops invented quotes in feedback |
| Resume parsing robustness (scanned, Hindi, Bengali, two-column) | Real resumes are messy |
| Vertex AI 429 handling, model pinning and deprecation check, application-level hard spend cap | Google budget alerts do not stop spend |
| Third-party processors in the data inventory; PII scrubbing for analytics and error tracking | Common privacy leak |
| Strong login for admin and officer accounts | They see cohort data |
| Output-safety checks for the AI | Real students will see the output |
| One shared HumanScore design with slice 2C | Avoids building mentor rating twice |
| Shared signal tables between L2 and slice 2F2 | Avoids two integrity systems |
| Workload identity for CI and runtime, least-privilege service accounts | No key files |
