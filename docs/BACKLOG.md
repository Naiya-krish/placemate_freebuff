# Backlog

Ideas that are **not** in the current slice. Do not build from here without a prompt.

## Known gaps from the implementation (honest list)

| Item | Why it is not done | Effort |
| --- | --- | --- |
| Officer/admin **TOTP MFA enrolment UI** | Column, flag and production guard exist; the enrolment screen does not. P1 in the security review. | S |
| **Two-way consent display** for officers | Students can opt in/out; officers see a badge but there is no per-student reason or audit view for them. | S |
| **Question bank review workflow** | Content gate lists drafts and admins approve them one by one. A bulk review with diff, reviewer comments and a "reviewed by mentor X" stamp would help. | M |
| **Anchors editor** | Anchors are seeded and read from `rubric_anchors`, but there is no admin UI to write them. | S |
| **Real OCR** | `pytesseract` is wired; the Tesseract binary is not shipped. Scanned PDFs fall back to `needs_review`. | S |
| **Real voice adapters** | Google STT/TTS adapters are written but untested against a live project. | S |
| **Judge0 in CI** | Sandbox containment tests run against the mock; the Judge0 path needs its own integration test on a machine with Docker. | M |
| **Excel export** | CSV and PDF exist; Excel was not requested by any slice gate. | S |
| **In-app video for live sessions** | Deliberately out of scope: links only. | L |
| **Peer-round transcript** | Peers exchange question cards and structured feedback, not a recorded transcript. | M |

## Product vision gaps (2026-11-18 audit)

The authoritative status of every module (classes 1–7), the gap analysis against
`AGENTS.md` §15 and the prioritised slice plan are in
[`EVOLUTION_AUDIT.md`](EVOLUTION_AUDIT.md). Items **not** built today, recorded here so
they are not lost:

| Item | Detail | Slice |
| --- | --- | --- |
| ~~`CLAUDE.md` drift~~ | **Done** — now byte-identical; guarded by `tests/test_docs_integrity.py` | A1 |
| Pending P0 fixes uncommitted | Mentor authz + officer consent read live only in the working tree | A2 |
| Dangling `STUDY_ENABLED`; two flag sources | No route reads `STUDY_ENABLED` | A3 |
| ~~Duplicate `messages/phase2.{en,hi,bn}.json`~~ | **Done** — used to repair the mojibake `bn.json`, then removed | A4 |
| Command palette incomplete | No roadmap, tracks, tests, GD, peer, sessions, mentor, privacy | A5 |
| ~~Interview adaptivity is a word-count gate~~ | **B1 done** — plan, sections, per-section probe budget. Substance-based probing is still B3 | B1, B3 |
| ~~`reference_points` hard-coded~~ | **Done in B1** — now from `QuestionBank.reference_key_points` | B1 |
| Interview plan is client-mirrored for preview | Preview constants in `frontend/src/lib/interview-plan.ts` duplicate `FOCUS_SECTIONS`; pinned by a backend test, but a shared schema/spec export would be better | A3 |
| No structured project evidence | Only the first project name reaches the prompt | B2 |
| No per-question evaluation | Whole-interview score only | B4 |
| No company / JD-driven interview | JD used for resume scoring only | C4 |
| No placement simulation | `Interview.phase` exists but is unused | C5 |
| Admin UI missing for content gate, settings, queues, anchors | API exists, page does not | D1 |
| MFA enrolment UI | Already in this file, still open | D3 |

## Phase 3 (needs a college to ask for it)

- Billing and seats per college.
- Multi-college hierarchy (university → colleges → departments).
- Recruiter portal and public API.
- Institution SSO (SAML/OIDC) replacing the college code.
- Scheduled cohort assessments with proctoring partners.

## Engineering follow-ups

- Move resume parsing to the ARQ queue (API contract unchanged).
- Replace `Recharts` radar with a lighter SVG for the interview room bundle.
- Add `pgvector` HNSW tuning once the reviewed bank exceeds ~2,000 questions.
- Cache `GET /config` at the edge (it changes only on deploy).
- Add an accessibility regression run (axe) to CI for every new page.

## Product questions for the owner

- Should mentor review be flat-priced or credit-based for colleges?
- Should the roadmap be visible to officers in aggregate? (Currently gaps only.)
- Is a "practice mode" certificate of completion wanted? (No scores attached.)
