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
| **Project claim extraction is keyword-deterministic** | It cannot detect a project described in prose the rules do not recognise; those artefacts stay `not stated` and the student fills them in. A model-assisted extractor is deliberately *not* used (ADR rationale in `services/project_evidence.py`). | M |
| **STAR detection is a heuristic** | The vocabulary was widened after the B5 live check caught ordinary wording it missed ("I split the work", "I traced it"), but a story that states its outcome in very unusual words can still be flagged as missing a Result. The library check is advisory for this reason; a false "missing Result" in a live round would ask a redundant follow-up. | S |
| **Only the `mixed` focus covers 3 HR competencies** | `project`, `technical` and `system_design` have two HR slots and spend the rest on technical depth. Raising them would either lengthen every interview or cut a technical section — a product decision, not an engineering one. | M |
| **The answer library is not offered during an HR round** | Stories are rehearsal material only; nothing wires an approved story into the interview, the room hint, or the feedback screen. `approved` exists and is persisted but is currently unused by any interview path. | M |
| **Alembic now uses `resolved_database_url`** | Fixed in B5 (it used the raw URL, so a relative SQLite path could migrate a different file than the API read). Whoever adds the next migration should keep it that way. | done |
| **Project profiles are per-resume** | A profile is tied to one resume; there is no merge across versions. Re-uploading a resume produces a fresh set of unconfirmed profiles. | S |
| **No "project deleted" tombstones** | A deleted profile is recreated (unconfirmed) on the next `GET /projects`. A dismissed-forever state needs a column. | S |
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
| Pending P0 fixes uncommitted | Mentor authz + officer consent read live only in the working tree | **A1 done** |
| Dangling `STUDY_ENABLED`; two flag sources | **A3 done** — single flag source; `STUDY_ENABLED` now gates the L6 pilot endpoints |
| ~~Duplicate `messages/phase2.{en,hi,bn}.json`~~ | **Done** — used to repair the mojibake `bn.json`, then removed | A4 |
| Command palette incomplete | **A4 done** — one `useNavItems()` list feeds sidebar, mobile bar and ⌘K |
| ~~Interview adaptivity is a word-count gate~~ | **B1 + B3 done** — plan, sections, per-section probe budget, and substance-based probing behind `INTERVIEW_PROBING_ENABLED` | B1, B3 ✅ |
| ~~`reference_points` hard-coded~~ | **Done in B1** — now from `QuestionBank.reference_key_points` | B1 |
| Scoring ran in the WebSocket request | **A5 done** — queued by default; sync is an explicit, logged fallback | A5 |
| `docs/design.md` / `docs/adr/` missing | **A2 done** — created, and `test_docs_integrity` fails on a referenced-but-missing path | A2 |
| Admin UI for content gate, settings, queues, anchors | API is correct and now flag-gated; the **page** is still missing | D1 |
| ARQ scoring never exercised against a real Redis | Queue path verified only by unit tests + unreachable-Redis path | D4 |
| Interview plan is client-mirrored for preview | Preview constants in `frontend/src/lib/interview-plan.ts` duplicate `FOCUS_SECTIONS`; pinned by a backend test (ADR-014), but a shared schema/spec export would be better | A3 |
| ~~No structured project evidence~~ | **B2 done** — `project_profiles`, confirmation, per-section targeting, `v3/project_probe` | B2 ✅ |
| Probe classification accuracy is unmeasured | No labelled answer set exists, so no accuracy figure can be claimed; `reconcile()` only blocks the worst false positives | B3 follow-up |
| Provider failure on the probe path untested end to end | Only the code path exists; every test runs on the mock provider, no real Gemini/Vertex call (needs a credential) | B3 follow-up |
| `PROBE_ANGLES` is a fixed list of eight facets | A long interview exhausts it and re-uses a facet behind a different opening rather than repeating verbatim | B3 follow-up |
| Probe rate not queryable in SQL | The decision lives in `interview_turns.assessment` JSON (ADR-019) with no index; a cohort-level "probe rate by dimension" report would need a table or view | B3 follow-up / Phase D |
| **Ungrounded project probe is labelled as fact, not hypothetical** | When a profile is confirmed but its claims are not yet stated, a project probe is returned `hypothetical: False` — the question reads as if evidence were quoted. Confirmed claims do not reach `InterviewFacts`, so `decide()`'s own no-evidence branch is unreachable. `AGENTS.md` §15 requires the label. Pinned by `test_known_gap_ungrounded_project_probe_is_labelled_as_fact` so it cannot widen silently | B4 (plumbing: carry confirmed claims into `InterviewFacts`) |
| Per-question coaching quality is unmeasured | Every test runs on the deterministic mock; no real model call was made, and no labelled set exists, so no accuracy figure is claimed | B4 follow-up |
| Per-question scores are not comparable across rubric versions | `interview_question_scores` stores `prompt_version` but not `rubric_version`, so a score from one rubric cannot be safely compared with another | B4 follow-up |
| The dashboard per-criterion trend line was in the B4 plan but not built | Per-question data now exists; the chart does not. Feedback page accordion shipped instead | D2 / B4 follow-up |
| Bank model-answers are rarely used | Interview turns are not attached to `QuestionBank` rows by default, so nearly every model answer is labelled "guidance" rather than "reviewed" | C1 / content work |
| No per-question evaluation | Whole-interview score only | B4 ✅ |
| ~~HR round is two generic questions with no coverage check~~ | **B5 done** — 8-competency taxonomy, a distinct competency per HR slot, STAR probing, `/dashboard/hr` library | B5 ✅ |
| `next_competency` is unused by the interview path | Coverage comes from the plan's section order; the helper is tested and kept for a future adaptive picker | B5 follow-up |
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
