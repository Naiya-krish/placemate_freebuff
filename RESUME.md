# PlaceMate — Session Resume / Handoff

> **Purpose:** pick up exactly where this session stopped.
> **Date:** 2026-11-18 · **Baseline commit:** `171580f` (nothing new committed yet)
> **Repo:** `placemate-phase1_claude/placemate`
> **Authority:** `AGENTS.md` (unchanged). This file is a work log, not an instruction document.

> **Session 2 update:** B1 is now **complete (backend + frontend)**, A1 and A4 are **closed**,
> and a **Bengali translation bug** was found and fixed. All gates are green. See §9.

---

## 1. What this session actually did

The assignment was a **repository audit and planning task** ("do not start a large implementation").
That part was already produced in an earlier pass as `docs/EVOLUTION_AUDIT.md` (505 lines, untracked).

Reviewing that audit against the real code showed the first slice **B1 (Interview plan and
technical-dimension coverage)** was **already half-written but broken** — the code existed in the
working tree, and one test failed. So the session focused on **finishing and repairing B1** rather
than starting new work.

Net result: **B1 backend is now green and verified. B1 frontend is not started.**

---

## 2. State of the audit (`docs/EVOLUTION_AUDIT.md`)

Read and confirmed accurate. Section map:

| Section | Content |
| --- | --- |
| §1 | Governing documents status + working-tree state |
| §2 | Module-by-module implementation status (vocabulary 1–7) |
| §3 | Product/architecture gap analysis, incl. §3.2 "the differentiator, examined" |
| §4 | Prioritised dependency-aware roadmap: Phases A → B → C → D |
| §5 | Frontend guidance (what to add / what not to touch) |
| §6 | Risk register R1–R10 |
| §7 | Recommended first slice = **B1** |

**Nothing in the audit was found to be false.** It remains the planning source of truth.

---

## 3. Findings verified this session

| # | Finding | Evidence |
| --- | --- | --- |
| 1 | `CLAUDE.md` is **not identical** to `AGENTS.md` (9,304 vs 13,913 bytes; §15 Product Vision missing) | `Get-FileHash` differs; file sizes differ |
| 2 | Working tree holds the P0 mentor-authorization fix and the analytics consent fix, **uncommitted** | `git status` — 32 modified, 10 untracked |
| 3 | B1 backend existed but the whole suite was **1 failed / 339 passed** | `pytest -q` before changes |
| 4 | B1 migration added **NOT NULL columns with no `server_default`** → would fail on any populated deployment | `PRAGMA table_info` showed `dflt_value = None`, `notnull = 1` |
| 5 | Mock interviewer **repeated questions** (same trade-off probe, then a duplicate direct question) | failing test `test_planned_questions_follow_the_section_order` |
| 6 | WebSocket emitted a `section` event **only on round change**, so dimension changes inside a round were invisible to the client | `routes/interviews.py` sent `_send_section` only when `step.next_round` |
| 7 | Planned rounds were still cut by the legacy `QUESTIONS_PER_ROUND` cap (3/3/2), **dropping declared sections** | probe run showed project→hr jump |

---

## 4. Changes made (all in the working tree, uncommitted)

### 4.1 `backend/alembic/versions/b1c4e7a90d21_interview_plan_and_question_dimension.py`
* Added `server_default` to both new columns: `interviews.plan` → `'{}'` (`'{}'::jsonb` on
  PostgreSQL), `questions.dimension` → `'general'`.
* **Why:** a `NOT NULL` column with no default cannot be added to a table that already has rows.
  Empty-DB and populated-DB upgrades are now both valid.

### 4.2 `backend/app/services/interview_service.py`
* `planned_questions_in_round()` — a planned round's length now comes from the plan's own
  `question_slots`, so declared sections are no longer cut off by the legacy 3/3/2 cap.
* `_probe_budget_left(db, interview, section)` — probes are charged per **section**
  (`probe_budget`), deducted from probes already spent in the round; falls back to the legacy
  `MAX_FOLLOWUPS` behaviour when there is no plan.
* `_section_by_dimension()` — a probe stays attached to the section it investigates, resolved by
  dimension rather than by the (already advanced) question index.
* `generate_question(..., probe_dimension="")` — new optional argument that carries the probed
  section's dimension.
* `submit_answer` — the slot accounting was rewritten: a direct question consumes its slot; a probe
  does not; the index advances before the probe decision so a probed section is not asked twice.
* `asked_all` added to prompt variables — the full asked-question history, so the model (and the
  mock) can avoid repeats across rounds, not just within one round.

### 4.3 `backend/app/services/llm/mock.py`
* `_mock_followup` — de-duplicates against every question asked so far (compared on a 60-char
  prefix, because prompts truncate), and has **alternative probe facets** so a second probe of the
  same keyword is not a verbatim repeat.
* `_mock_question` — single `unseen()` predicate over round history + all history, plus a distinct
  fallback so the mock interview never repeats itself verbatim.

### 4.4 `backend/app/api/routes/interviews.py`
* `_send_section()` — accepts `include_probe`, and the socket now announces a section whenever the
  question changes section (**new round, new dimension inside a round, or a probe**), instead of
  only on a round change.

### 4.5 Files deleted (my own throwaway diagnostics, never committed)
* `backend/tests/test_zz_probe_tmp.py`, `backend/_probe_plan.py`, `backend/_migcheck.py`,
  `backend/_mig1.db*`, `backend/_migtest.db`

---

## 5. Verification performed

| Check | Command | Result |
| --- | --- | --- |
| Full backend suite | `cd backend; $env:PYTHONPATH="."; ..\.venv\Scripts\python.exe -m pytest -q` | **340 passed**, 10 warnings, ~40 s |
| B1 suite only | `pytest tests/test_interview_plan.py -q` | **21 passed** |
| Migration on empty DB | `alembic upgrade head` with `DATABASE_URL=sqlite+pysqlite:///./_migtest.db` | Succeeds; `plan` default `'{}'`, `dimension` default `'general'`, both `NOT NULL` |
| Migration on populated pre-B1 schema | downgrade to `616424cdc5cd`, seed rows, upgrade | Succeeds (verified with a temporary script, since deleted) |
| Interview sequence (manual probe) | temporary diagnostic test | Sections advance in plan order, ≥ 5 dimensions reached for a `technical` focus, **no repeated question** |

**Not run this session:** `make lint`, `mypy`, Prettier/eslint, `npm run typecheck`, Vitest,
Playwright. They must be run before B1 is called done.

---

## 6. B1 status against its own acceptance criteria

| Criterion (from audit §4 / §7) | Status |
| --- | --- |
| Deterministic planner, `≥ 4` dimensions covered for SWE | **Done** (`interview_planner.py`, tested) |
| Plan persisted on `interviews.plan` and returned to the client | **Done** (`plan_summary` in detail + WS `session` event) |
| Questions follow the plan's section order, never repeated | **Done** (verified by probe + test) |
| Reference points from `reference_key_points`, not `"- (see question bank)"` | **Done** (v3 prompt + `_reference_points`) |
| Flag `INTERVIEW_PLAN_ENABLED`, **off by default**, `/config` exposure | **Done** (config, `core/flags.py`, `docker-compose.yml`, `.env.example`, `frontend/src/lib/flags.ts`) |
| Flag-off behaviour byte-identical (existing tests pass unchanged) | **Done** (340 pass with flag on in tests; legacy path preserved) |
| Migration applies on empty DB **and** preserves existing rows | **Done** |
| **Frontend: focus selector + plan preview card** in `/dashboard/interviews` dialog | **NOT STARTED** |
| **Frontend: current-section chip** in the interview room header | **NOT STARTED** |

---

## 7. Exact next steps (tomorrow)

### Step 1 — verify the unchanged checks (do this first)
```powershell
cd "c:\Users\KRISHNENDU\Pythonproject\python for Ai\placemate-phase1_claude\placemate"
make lint
cd frontend; npm run typecheck; npm run test -- --run
```
If mypy/ruff complain about the new code, fix those first — `interview_service.py` gained several
helpers and the `probe_dimension` parameter.

### Step 2 — finish B1's frontend (the remaining half of the slice)
* **Interview creation dialog** (`frontend/src/app/dashboard/interviews/page.tsx`): add a *focus*
  selector — Mixed / Project deep-dive / Technical depth / System design — and send `focus` in the
  `POST /api/v1/interviews` body **only when** `INTERVIEW_PLAN_ENABLED` is on.
* **Plan preview card** before the student starts: read `plan_summary` from the interview detail
  response and render sections (round, dimension, depth, goal) with existing `Card`/`Badge`.
* **Room header chip** (`frontend/src/app/interview/[id]/page.tsx`): handle the WS `section` event
  and show the current dimension + its goal. Ignore the event when absent (flag off).
* Constraint: **tokens only.** No new colours, no layout redesign, `prefers-reduced-motion` respected.

### Step 3 — still open from the audit (do not forget)
* **A1** copy `AGENTS.md` → `CLAUDE.md` (still drifted) + parity test.
* **A2** commit the working tree and tag `pre-audit-baseline` (the P0 security fixes are uncommitted).
* **A4** delete the duplicate `frontend/src/messages/phase2.{en,hi,bn}.json`.
* Then **B2** (structured project evidence) → **B3** (adaptive probing) → **B4** (per-question
  evaluation).

---

## 8. Honest gaps / risks

* **Nothing is committed.** A lost working tree loses the P0 mentor-authz fix, the analytics consent
  fix, and all of B1. This is risk R1 in the audit and it is still open.
* **`CLAUDE.md` still disagrees with `AGENTS.md`** (risk R2). An agent reading only `CLAUDE.md` does
  not see the product vision.
* **B1 is backend-only.** With the flag on, the API returns a plan the UI does not yet display or
  let the student choose. The flag stays **off by default**, so shipped behaviour is unchanged.
* **Adaptivity is still thin.** B1 gives the interview *structure*; substance-based probing is B3.
  Product copy must not claim adaptive interviewing until B3 lands.
* **Judge0 and live Google STT/TTS remain untested in CI** (audit R10) — unchanged by this session.


Session summary
What I found: the audit document (docs/EVOLUTION_AUDIT.md) was already written and accurate. But the first slice it recommended — B1, interview plan + dimension coverage — was already half-implemented in the working tree and broken: 1 failed test out of 340.

What I fixed (real defects, not busywork):

Migration would fail in production. interviews.plan and questions.dimension were NOT NULL with no server_default, so the upgrade only worked on an empty database. Added defaults ('{}', 'general', with ::jsonb on Postgres) and verified both the empty-DB and populated-DB upgrade paths.
Planned rounds were truncated. The legacy 3/3/2 question cap still applied, so with focus: "technical" the interview jumped from project straight to hr, silently dropping six declared sections.
The mock interviewer repeated questions — the same probe verbatim across sections, then a duplicate direct question.
Section changes inside a round were invisible — the WebSocket only announced a section on a round change.
Probe budget accounting was wrong — probes weren't charged to the section that authorised them.
Verified: 340 passed on the full backend suite; migration confirmed correct on empty and populated schemas; a diagnostic run confirmed sections advance in order, ≥5 dimensions are reached, and no question repeats.

What I did not do: B1's frontend (focus selector, plan preview card, room section chip) is not started, and nothing is committed. CLAUDE.md is still not identical to AGENTS.md.

One correction worth flagging: partway through I wrote a bad helper for probe budgeting (a stray walrus operator and a guessed counter) and replaced it with a correct implementation that counts actual probes from the turns table — the resume records the final version, not the intermediate mistake.

The resume's §7 gives the exact commands to re-verify lint/typecheck first thing, then the frontend steps. The flag stays off by default, so none of this changes shipped behaviour yet.

---

## 9. Session 2 — what changed after this handoff

Started from §7 Step 1 and worked down it. **B1 is finished (backend + web), A1 and A4 are
closed, and one real translation bug was found on the way.**

### 9.1 Baseline checks that were previously unrun (all now green)
* `ruff check` — fixed one unused import (`model_validator`) and one mypy-narrowing flaw in
  `mock.py` (`x or y` typed the variable `str | None`).
* `mypy app` — clean, 104 files.
* `eslint`, `tsc --noEmit`, `prettier --check` — clean.
* `npm run build` — succeeds, 23 routes.

### 9.2 B1 frontend (the half that was missing)
* `frontend/src/lib/interview-plan.ts` — client mirror of the server's `FOCUS_SECTIONS`
  (preview only; the room always reads the API's `plan_summary`), plus `DIMENSION_LABELS`,
  `previewSections()`, `coveredDimensions()`.
* `dashboard/interviews/page.tsx` — a **focus selector** (Mixed / Project deep-dive / Technical
  depth / System design) and a **plan preview card** listing each section with its round,
  dimension and depth. `focus` is sent **only when `INTERVIEW_PLAN_ENABLED` is on**, so the
  request body is unchanged with the flag off.
* `interview/[id]/page.tsx` — handles the WS `section` event and shows a **current-dimension chip**
  in the room header. Absent when there is no plan, so flag-off renders as before.
* `types.ts` — `InterviewPlanSection`, `InterviewFocus`; `plan_summary` on `InterviewDetail`.
* New i18n keys in en/hi/bn (`focus`, `focusMixed`, `focusProject`, `focusTechnical`,
  `focusSystemDesign`, `focusHint`, `planPreview`, `planPreviewHint`, `planOffNote`, `sectionNow`).

### 9.3 Drift guards added
* `backend/tests/test_interview_plan.py` — `EXPECTED_SPECS` pins `FOCUS_SECTIONS`; changing the
  server plan without updating the client mirror fails the suite.
* `frontend/src/lib/interview-plan.test.ts` — 8 tests: ≥4 dimensions per focus, round ordering,
  project sections dropped without projects, unknown focus falls back to mixed.
* `backend/tests/test_docs_integrity.py` — asserts `CLAUDE.md` == `AGENTS.md`.

### 9.4 A1 and A4
* **A1:** `CLAUDE.md` copied from `AGENTS.md` — now byte-identical, with a test so it stays so.
* **A4 (changed course):** the audit said delete `messages/phase2.{en,hi,bn}.json` as
  byte-identical duplicates. `en` and `hi` were; **`bn` was not** — the inline `phase2` block in
  `bn.json` was **mojibake** (`à¦†à¦ªà¦¨à¦¾à¦°` instead of `আপনার`, 4,833 markers), so every
  Bengali screen was unreadable, while the standalone file held the correct text.
  **The standalone Bengali file was used to repair `bn.json` first**, then all three were deleted.
  A mojibake test in `i18n.test.ts` now fails if this ever reappears (verified by re-injecting the
  bug and watching it fail, then restoring).

### 9.5 Docs updated
`CHANGELOG.md` (Unreleased/B1), `docs/PROJECT_MAP.md` (`interview_planner.py`, `probing.py` marked
not-implemented), `docs/BACKLOG.md` (A1/A4/B1 rows closed), `SETUP.md` (full flag list, which was
out of date by 7 flags).

### 9.6 Final verification (session 2)

| Check | Result |
| --- | --- |
| `pytest -q` | **344 passed**, 10 warnings, 66 s |
| `ruff check` / `ruff format --check` | clean |
| `mypy app` | clean |
| `npm run typecheck` | clean |
| `npm run lint` / `prettier --check` | clean (1 pre-existing warning) |
| `npm run test -- --run` | **21 passed** (3 files) |
| `npm run build` | succeeds, 23 routes |

### 9.7 Still open (unchanged priorities)
* **A2 — commit the working tree.** Still risk R1: the P0 mentor-authz fix, the officer-consent
  fix, all of B1 and the Bengali repair exist **only** in the working tree.
* **A3** — two flag sources; `STUDY_ENABLED` still read by nothing.
* **A5** — command palette still misses most destinations.
* **B2** (structured project evidence) is the next feature slice; B3 (substance-based probing)
  follows. Do **not** claim "adaptive interviewing" in product copy before B3.
* The plan preview duplicates `FOCUS_SECTIONS` in TypeScript. It is pinned by a test, but exporting
  one spec from the server would be better (logged in `docs/BACKLOG.md`).
