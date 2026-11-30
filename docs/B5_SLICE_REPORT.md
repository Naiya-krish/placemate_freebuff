# B5 Slice Report — HR and behavioural depth

**Slice:** Phase B, B5 · **Flag:** `HR_DEPTH_ENABLED` (default `false`) ·
**Schema:** `b5d81f3c2a44` · **Tests:** 35 backend (B5) + 556 backend total, 7 frontend (B5) +
64 frontend total · **Verified:** 2026-11-30 · ruff / ruff format / mypy / tsc clean ·
eslint 0 errors (2 pre-existing warnings) · live UI and a live HR round checked

> **Scope discipline.** B5 only. Phase C/D/E are untouched. Three B5-era defects are also *B3/B4*
> bugs that B5's live checks exposed (`_thread_depth`, the flag table, Alembic's SQLite path); each
> is recorded here because it was found and fixed in this slice, and because none of B3's or B4's
> tests would have caught it.

---

## 1. What B5 changes, in one paragraph

Before B5 the HR round was one section with two generic questions drawn from a flat list. Nothing
checked **which** competencies it covered, so both slots could land on the same theme and the round
still looked complete, and no HR answer was ever probed for structure. B5 makes two things explicit
and testable. **Coverage** becomes plan data: eight competencies with reviewed prompts, and a
**distinct** competency on every HR section, so "≥ 3 competencies" is a property of the persisted
plan that a unit test reads. **Structure** is checked by code, not by the classifier: a
deterministic STAR detector gives a behavioural answer with no Result a `missing_result` probe (or
no Action a `missing_action` probe), and that trigger overrides a weaker classifier trigger inside
an HR section. The student's own stories live in `/dashboard/hr` — private, never generated, and
never used as interview evidence.

---

## 2. Architecture — coverage in the plan, structure in code, the library beside both

| Layer | File | Nature |
| --- | --- | --- |
| Taxonomy | `services/competencies.py` | 8 competencies, reviewed prompts, `MIN_COMPETENCIES = 3` |
| STAR detector | `services/competencies.py` | `detect_star`, `missing_star`, `star_trigger` — pure |
| Coverage | `services/interview_planner.py` | one section per competency; `_collapse_hr` for the flag-off shape; `PLAN_VERSION b1.3` |
| Probe decision | `services/probing.py` | `missing_result` / `missing_action` triggers; STAR override in `decide()`; behavioural probe wording and angles |
| Facts | `services/interview_service.py` | `InterviewFacts` carries `competency`, `answer`, `hr_depth` |
| Library | `models/story.py`, `api/routes/hr.py` | `answer_stories`; four gated routes |
| Prompt | `prompts/v3/answer_assessment.md`, `interview_probe.md` | new trigger vocabulary; rule 4a: a behavioural gap is never asked as a mechanism |
| UI | `app/dashboard/hr/page.tsx` | competency list + coverage, STAR builder, the student's stories |

**The rule the detector encodes.** Results before Actions: both missing gives `missing_result`,
because "what happened in the end?" is the more useful follow-up than "what did you do?".
`missing_star` reports `situation` and `task` **together** — telling a candidate who opened with
"our demo was two days away" that they missed "task" is noise.

**The rule the library encodes.** It is the student's own words about their own life. The STAR check
there is **advisory**: a draft may be saved incomplete, and the missing parts are shown, not hidden.
Nothing in the interview path reads the table. `approved` is persisted for a future feature and is
unread today — said plainly in `docs/database.md` and `docs/BACKLOG.md`.

---

## 3. Files changed

**Backend**

| File | Change |
| --- | --- |
| `app/services/competencies.py` | **new** — taxonomy, `detect_star`, `missing_star`, `star_trigger`, `covered_competencies`, `next_competency`, `is_opener`, `BEHAVIOURAL_ANGLES` consumers |
| `app/services/interview_planner.py` | `competency` on `SectionSpec`/`Section`; one section per competency; `_collapse_hr`; `PLAN_VERSION b1.3` |
| `app/services/probing.py` | `missing_result` / `missing_action` triggers + reasons; STAR override in `decide()`; behavioural wording in `deterministic_probe`; trigger-aware `angle_for` |
| `app/services/interview_service.py` | facts carry `competency`/`answer`/`hr_depth`; competency passed to candidates; **`_thread_depth` fixed** |
| `app/models/story.py` | **new** — `AnswerStory`, `STAR_PARTS`, `star_text` |
| `app/api/routes/hr.py` | **new** — competencies, list/create/patch/delete stories |
| `app/api/router.py` | mounts `hr.router` |
| `app/api/routes/interviews.py` | the `section` frame now carries `competency` |
| `app/schemas/ai.py` | `PROBE_TRIGGERS` extended |
| `app/core/config.py`, `app/core/flags.py`, `.env.example` | `HR_DEPTH_ENABLED` |
| `app/prompts/v3/answer_assessment.md`, `interview_probe.md` | new trigger vocabulary; behavioural probe rule 4a |
| `app/services/llm/mock.py` | probe openings for the STAR triggers; behavioural angle and second clause |
| `alembic/env.py` | uses `settings.resolved_database_url` (see §4 defect 5) |
| `alembic/versions/b5d81f3c2a44_answer_stories.py` | **new** — additive table; head moved to `b5d81f3c2a44` |
| `scripts/seed_questions.py` | HR rows generated from the taxonomy (16 prompts) |
| `tests/test_hr_depth.py` | **new** — 35 tests |

**Frontend**

| File | Change |
| --- | --- |
| `src/app/dashboard/hr/page.tsx` | **new** — competency list, STAR builder, library |
| `src/app/dashboard/hr/page.test.tsx` | **new** — 7 tests |
| `src/lib/types.ts` | `Competency`, `AnswerStory`, `StoryLibrary`, `StoryInput`, `HrCompetencies` |
| `src/lib/interview-plan.ts` | preview mirrors the per-competency HR sections |
| `src/hooks/use-nav-items.ts` | nav entry gated on `HR_DEPTH_ENABLED` |
| `src/messages/{en,hi,bn}.json` | `hr.*` + `nav.hr` |
| `src/lib/star.test.ts` | 4 tests (contract with the backend detector, not a duplicate) |

---

## 4. Defects found and fixed

| # | Defect | Effect | Found by |
| --- | --- | --- | --- |
| 1 | **`_thread_depth` never reset at a section boundary** | It counted the last 8 interviewer turns regardless of position, so once any earlier section had probed, **every later section's first answer saw `thread_depth >= MAX_THREAD_DEPTH` and could never be probed**. No HR answer could earn a STAR probe. A **B3 bug**, latent since B3 | a B5 diagnostic printing `declined_because` |
| 2 | `_section_by_dimension` matched on `(round, dimension)` only | All three HR slots share `hr_behavioural`, so it always returned the first — wrong competency, wrong goal | reading the code after #1 |
| 3 | `INTERVIEW_PER_QUESTION_SCORES` missing from `FLAG_DEFAULTS` | A **B4** gap: the flag was never exposed in `/config`, so an operator could not toggle it | `test_flag_table_covers_every_declared_boolean` |
| 4 | HR probe wording was technical | "walk me through the actual mechanism" on a behavioural answer | live-round test |
| 5 | **Alembic used `settings.database_url` while the API used `resolved_database_url`** | A relative SQLite path resolved against the CWD, so `alembic upgrade` (from `backend/`) and the server (from `backend/`) could migrate **two different files** — exactly the B4 handoff §5.2 gotcha, in code | preparing the live check |
| 6 | The STAR detector missed ordinary story wording | "I split the work", "I traced it", "our final-year demo was two days away" — a complete answer reported as missing an Action and a Situation | the **live UI check** (the save showed "Still missing: action, situation") |
| 7 | `missing_star` reported `situation` and `task` separately | Its docstring promised they were one gap; a complete story still said "missing: task" | the **live UI check** |
| 8 | A behavioural probe could carry technical wording | A repeated-answer branch appended "walk me through the actual mechanism" / "one example from the code"; the angle list added "if you rebuilt it" | the **live HR round** |

Defect 1 is the headline: a scored interview's *later* sections could never probe, and nothing in
B3's or B4's suites caught it. Defects 6–8 were all found by *looking at the running product*, not
by reading code — which is why the live check is a required step, not a courtesy.

---

## 5. Testing

**Commands and results (2026-11-30):**

| Command | Result |
| --- | --- |
| `pytest tests -q` (in `backend/`, `DEBUG="" ENV=development`) | **556 passed**, 0 failed, 0 errors |
| `pytest tests/test_hr_depth.py` | **35 passed** |
| `pytest tests/test_hr_depth.py tests/test_probing.py tests/test_projects.py tests/test_interview_plan.py` | **186 passed** |
| `ruff check app tests alembic` | All checks passed |
| `ruff format --check app tests alembic` | 138 files already formatted |
| `mypy app` | Success, 112 source files |
| `npx vitest run` (in `frontend/`) | **64 passed** (7 new for `/dashboard/hr`) |
| `npx tsc --noEmit` | 0 errors |
| `npx eslint src` | 0 errors, 2 pre-existing warnings (`app/layout.tsx`, `components/app-shell.tsx` — untouched since A1) |
| `alembic upgrade head` on an empty DB | head `b5d81f3c2a44`, `answer_stories` present |
| Real dev DB (`backend/placemate-demo.db` rebuilt from empty, seeded) | `b5d81f3c2a44`, 18 users, 8 competencies |

**What the tests defend** (`tests/test_hr_depth.py`, grouped as the file's docstring says):

* **Coverage** — the taxonomy has ≥ 3 competencies, each with reviewed prompts; every HR section
  names a distinct competency; the `mixed` focus meets the 3-competency bar; no section schedules
  the generic opener twice.
* **STAR** — a complete answer earns no trigger; a missing Result → `missing_result`; a missing
  Action → `missing_action`; the rule applies only to a named competency; the detector reads ordinary
  wording; `situation`+`task` are one gap.
* **Live round** — a no-Result answer in a real WebSocket HR round earns a STAR probe, and no HR
  question reads like a technical one.
* **Flag** — off collapses HR back to the pre-B5 shape.
* **Library** — tenant isolation, owner-only reads, unknown competency → 422, oversized part → 422,
  `missing` recomputed on edit, delete; and the "never evidence" rule (no interview path reads the
  table).

**Frontend** (`page.test.tsx`): the page does not mount `AppShell`; it lists the competencies the
interview plans from with a coverage badge; an incomplete draft shows "Still missing: result" and a
complete one shows "Complete STAR story"; saving posts only the student's words for the chosen
competency; delete calls the API; an API failure shows an error state, not an empty list.

---

## 6. UI verification — live, against the real app and API

All Phase-B flags on (`HR_DEPTH_ENABLED`, `INTERVIEW_PROBING_ENABLED`,
`INTERVIEW_PER_QUESTION_SCORES`, `INTERVIEW_PLAN_ENABLED`, `PROJECT_INTERVIEW_ENABLED`),
`STORAGE_BACKEND=local`, mock provider, API on `:8000`, `next dev` on `:3000`, signed in as the
seeded student through the real login form (typed after hydration).

| Check | Result |
| --- | --- |
| `/dashboard/hr` appears in the nav | ✅ |
| The competency list shows 8, with a coverage badge | ✅ `0/8` on a clean library |
| Pick a competency, fill situation + action, save | ✅ → the story shows **"Still missing: result"** |
| Add a result | ✅ → **"Complete STAR story"** |
| Delete | ✅ → removes the story; the list is empty after a reload |
| 390 px | ✅ no horizontal overflow (`scrollWidth === clientWidth`); cards stack |
| Shell | ✅ 1 `<header>`, 2 `<nav>` — identical to `/dashboard` (the B2 duplicate-mount regression is not present) |
| Light mode | ✅ via the app's own theme toggle (a Playwright `colorScheme` alone does **not** switch this app) |
| Console | 0 page errors, 0 console errors during the flows |
| **HR round in the room** (real WebSocket) | ✅ the plan announced `ownership`, `teamwork`, `learning`; a no-Result behavioural answer earned **3** `missing_result` probes; **0** HR questions contained "mechanism" / "trade-off" / "off topic" |

Screenshots: `frontend/b5_shots/` (`hr-dark-1440-empty`, `-incomplete`, `-complete`,
`-after-delete`, `hr-light-1440`, `hr-dark-390`).

> The first live pass **failed** two of these checks and is the reason defects 6–8 exist. The
> screenshot showed "Still missing: action, situation" on a story that plainly had both.

---

## 7. Security review

* **Flag off → 404, not 403.** The router is not mounted, so a disabled feature cannot be
  enumerated.
* **Tenant isolation in the data layer.** Every story query filters `college_id` **and** `user_id`;
  another student's story is a 404, never a 403 (which would confirm the row exists).
* **Role check.** The story routes are student-only; an officer gets 403. `/hr/competencies` is
  readable by any signed-in user because it is public taxonomy with no personal data.
* **Untrusted text.** Story parts are length-capped (1200 chars each, 120 for the title), stored as
  data, never executed, never used as a prompt and never fed to an interviewer.
* **Fail closed.** A missing migration returns **503 `migrations_pending`**, not a 500 trace.
* **Not evidence.** No interview, scoring, readiness or officer path reads `answer_stories`. The
  library cannot leak into a score because nothing joins it.

---

## 8. Assumptions and decisions

[ADR-021](adr/021-b5-competency-coverage.md) records the four load-bearing decisions: coverage is
plan data; STAR is deterministic and outranks a weaker classifier trigger; Result before Action; the
library is advisory and never evidence. The flag-off shape is achieved by `_collapse_hr`, so no
pre-B5 code path was rewritten.

---

## 9. Known gaps and risks

* **Only the `mixed` focus covers 3 competencies.** `project`, `technical` and `system_design` have
  two HR slots and spend the rest on technical depth. B5's acceptance bar is met by the default
  focus; claiming every focus clears three would be false.
* **STAR detection is a heuristic.** It was widened after the live check, but a story that states
  its outcome in very unusual words can still be flagged as missing a Result. The library check is
  advisory for this reason; the *probe* decision is not, so a false "missing Result" in a live round
  would ask a redundant follow-up.
* **Probe wording quality is unmeasured** — mock provider only, no real Gemini/Vertex call (needs a
  credential).
* **The library is not offered during an HR round.** Stories are rehearsal material only; `approved`
  is unread.
* **`next_competency` is unused by the interview path** — coverage comes from the plan's section
  order. It is tested and kept for a future adaptive picker; do not claim B5 uses it.
* **Carried forward, unchanged:** B4's bank-answer path is rare; B3's ungrounded-project-probe
  labelling gap (`test_known_gap_ungrounded_project_probe_is_labelled_as_fact`); classification
  accuracy unmeasured; provider failures tested only on the mock.

---

## 10. You verify

```powershell
# 1. Backend suite
cd backend
$env:DEBUG=""; $env:ENV="development"
& "../.venv/Scripts/python.exe" -m pytest tests -q          # expect 556 passed

# 2. Frontend
cd ..\frontend
npx vitest run                                              # expect 64 passed
npx tsc --noEmit

# 3. The page, with every Phase-B flag on
#    Start the API and `npx next dev -p 3000`, sign in as the seeded student,
#    open /dashboard/hr.
#    - pick any competency, fill Situation and Action, Save -> "Still missing: result"
#    - add a Result, Save -> "Complete STAR story"
#    - delete it; the list is empty
#    - narrow to 390 px: no sideways scroll
```

---

## 11. Next slice

**C1 — coding and DSA platform v1.** It is blocked on Judge0 being verified in CI (or a documented,
repeatable local verification). If that cannot be arranged, **C3** (aptitude topic practice) has no
dependency and is the unblocked alternative. Phase B is complete; do not reopen it.
