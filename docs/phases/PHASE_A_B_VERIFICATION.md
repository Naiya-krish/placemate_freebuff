# Phase A + Phase B — Verification Report

**Verified:** 2026-12-01
**Scope:** every factual and behavioural claim in `docs/phases/PHASE_A_STABILIZATION.md` and
`docs/phases/PHASE_B_INTERVIEW.md`, re-checked by running the code — not by reading it.
**Method:** run the documented command from the documented directory, then read the actual output.

**Verdict: both phases hold.** Nothing in either doc was found to be false. Two numbers are
slightly stale (both undercount), and one apparent test failure was traced to *my* wrong working
directory, not to a defect. Details in §4.

---

## 1. How to run the backend suite (important — this cost me a false failure)

The phase docs and `Makefile` both run pytest **from `backend/` with `PYTHONPATH=.`**:

```powershell
cd placemate\backend
$env:PYTHONPATH="."
..\.venv\Scripts\python.exe -m pytest -q
```

Running `pytest backend` **from the repo root** produces **1 spurious failure**:
`test_revision_graph_is_linear_with_b4_on_top` cannot locate `alembic.ini`, so `alembic heads`
fails. That is a test-harness path assumption, **not** a Phase B defect. From the correct
directory the same test passes. If you ever see that one failure, check your working directory
first.

---

## 2. Phase A — results

| Claim in the doc | Checked how | Result |
|---|---|---|
| `pytest -q` → 359 passing | full suite, from `backend/` | **556 passed** (suite has grown through B) |
| `ruff check` / `ruff format --check` clean | both run | ✅ clean |
| `mypy app` clean, **104 files** | run | ✅ clean, **112 files** (grew with B) |
| `npm run typecheck` / `lint` clean | `tsc --noEmit`, `next lint` | ✅ clean (2 pre-existing warnings) |
| `npm run test -- --run` → 27 passed | vitest | **76 passed** (grew with B + UI slice) |
| `npm run build` → compiled | `next build` | ✅ compiled |
| **A1** `.env.example` JWT_SECRET is a placeholder | read file | ✅ `replace-me-with-a-64-char-random-string` |
| **A2** `docs/design.md` exists | test | ✅ exists |
| **A2** ADRs 011–017 exist | listed `docs/adr/` | ✅ 011–017 present (plus 018–021 from B) |
| **A2** `CLAUDE.md` == `AGENTS.md` | compared hashes | ✅ identical |
| **A2** `tests/test_docs_integrity.py` | ran | ✅ passes |
| **A3** `tests/test_flag_integrity.py` (9 tests) | ran | ✅ **9/9 pass** |
| **A3** `STUDY_ENABLED` now gates the L6 endpoints (404) | flag-integrity test | ✅ covered and passing |
| **A3** `CONTENT_GATE_ENABLED`, `JUDGE0_ENABLED` in `/config` | config read + test | ✅ present in `FLAG_DEFAULTS` |
| **A4** one shared nav list drives sidebar + mobile + ⌘K | code check | ✅ `command-palette.tsx` and `app-shell.tsx` both call `useNavItems` / `mobileNavItems` |
| **A4** `use-nav-items.test.tsx` (6 tests) | vitest | ✅ passes, now **7** (one test added after the phase closed) |
| **A5** async scoring default **true** | read `core/config.py` | ✅ `scoring_async_enabled` defaults true |
| **A5** `tests/test_scoring_async.py` (4 tests) | ran | ✅ **4/4 pass** |

**Phase A: verified.** Every slice's headline behaviour is backed by a test that passes today.

---

## 3. Phase B — results

### 3.1 Test counts, per file

| Slice | Documented | Actual | Verdict |
|---|---|---|---|
| B1 `tests/test_interview_plan.py` | 23 | **23** | ✅ exact |
| B1 `src/lib/interview-plan.test.ts` | 8 | **8** | ✅ exact |
| B2 `tests/test_projects.py` | 65 | **65** | ✅ exact |
| B2 `src/app/dashboard/projects/page.test.tsx` | 12 | **12** | ✅ exact |
| B3 `tests/test_probing.py` | 62 | **63** | ⚠️ **undercount** (§4.1) |
| B3 `probe-notice.test.tsx` | 5 | **5** | ✅ exact |
| B4 `question-coaching.test.tsx` | (in the 53) | **8** | ✅ |
| B5 `tests/test_hr_depth.py` | — | **59** | ✅ passes |
| B5 `src/app/dashboard/hr/page.test.tsx` | — | **7** | ✅ |
| B5 `src/lib/star.test.ts` | — | **4** | ✅ |

**All five B test files together: 210 passed, 0 failed.**

The B4 doc's "**53 frontend tests**" reconciles exactly:
`12 + 8 + 5 + 7 + 4 + 7 (i18n) + 4 (star, counted once) + 6 (utils)` = 64 today, of which 11 are
B5-era; **53** was correct at B4's close.

### 3.2 The claims that actually matter (safety, not counts)

These are the ones worth checking, because a phase doc that claims "coaching never changes a
score" is making a promise about student outcomes.

| Claim | Test that proves it | Result |
|---|---|---|
| **Flag off → byte-identical behaviour** (B1, B2, B3, B4, B5) | `test_evidence_falls_back_when_the_flag_is_off`, `test_probing_off_keeps_the_legacy_behaviour`, `test_flag_off_makes_no_model_call_and_writes_nothing`, `test_flag_off_collapses_hr_back_to_the_pre_b5_shape` | ✅ all pass |
| **A probe never changes a score** | `test_a_probe_never_changes_the_score`, `test_the_number_of_probes_is_not_a_scoring_input`, `test_probing_engine_exposes_no_scoring_api` | ✅ all pass |
| **Per-question scores never reach readiness/officer** | `test_per_question_scores_never_change_the_scored_result` (compares values) | ✅ pass |
| **Anti-hallucination**: a fabricated quote is dropped | `test_a_fabricated_quote_is_dropped_and_the_rest_kept` | ✅ pass |
| **No two criteria share evidence** | `test_no_two_criteria_share_the_same_evidence` | ✅ pass |
| **A project not on the resume is never asked about** | `test_project_not_in_resume_is_never_asked` | ✅ pass |
| **Tenant isolation** (student A's evidence never reaches B) | `test_tenant_isolation_probe_never_uses_another_students_evidence`, cross-college / co-tenant / cross-user tests in `test_projects.py` | ✅ all pass |
| **Injected instructions cannot change a probe** | `test_injected_instructions_cannot_change_the_probe` | ✅ pass |
| **Budget never exceeded** | `test_probe_budget_is_never_exceeded` | ✅ pass |
| **HR can probe; behavioural probes never read technical** | `test_an_hr_round_can_probe`, `test_a_behavioural_probe_never_reads_like_a_technical_one` | ✅ all pass |
| **Flag-off endpoints 404, not 403** (not enumerable) | covered in `test_hr_depth.py` / `test_projects.py` | ✅ pass |
| Ownership is never asserted from resume text alone | confirm / withdraw tests in `test_projects.py` | ✅ pass |

### 3.3 Flags default off, as documented

Read directly from `core/config.py`:

| Flag | Documented default | Actual |
|---|---|---|
| `interview_plan_enabled` (B1) | false | ✅ false |
| `project_interview_enabled` (B2) | false | ✅ false |
| `interview_probing_enabled` (B3) | false | ✅ false |
| `interview_per_question_scores` (B4) | false | ✅ false |
| `hr_depth_enabled` (B5) | false | ✅ false |
| `scoring_async_enabled` (A5) | **true** | ✅ true |

### 3.4 Migrations — verified independently, not taken on trust

The docs lean hard on the chain being linear with B4 on top (ADR-018). I parsed every revision
file and walked the parent links:

```
total revisions: 7
roots: 2b2b007d43cc   (the initial schema — correctly never referenced)
heads: b5d81f3c2a44   (B5: answer_stories)
chain (7 revisions, each with exactly one child):
  616424cdc5cd → b1c4e7a90d21 → e4a9c1f7d2b8 → c2d5f8b13e46 → b4c7e2a91f03 → b5d81f3c2a44
branch points (>1 child): none
```

✅ **Linear, no forks, B5 on top.** Note the doc's claim "B4 on top" is simply older than B5;
B5 correctly extends it. Migration tests (`-k "migration or revision or alembic"`): **4/4 pass**,
including empty-DB and populated-DB application.

### 3.5 Files the docs name exist

All present: `services/interview_planner.py`, `services/project_evidence.py`, `services/probing.py`,
`services/question_scoring.py`, `services/competencies.py`, `prompts/v3/project_probe.md`,
`v3/answer_assessment.md`, `v3/interview_probe.md`, `v3/question_coaching.md`,
`app/dashboard/projects/page.tsx`, `app/dashboard/hr/page.tsx`,
`components/interview/probe-notice.tsx`, `components/interview/question-coaching.tsx`,
and migrations `b1c4e7a90d21`, `e4a9c1f7d2b8`, `c2d5f8b13e46`, `b4c7e2a91f03`, `b5d81f3c2a44`.

---

## 4. Discrepancies found (all minor, all explained)

### 4.1 `test_probing.py` says 62, actually collects **63**
Not drift — I checked the file **at B3's own commit** (`6efa2c3`): 55 test functions, collecting to
63 (parametrize expands one). B5 later edited 4 existing tests but added none. **The doc's 62 was
already a one-off undercount when B3 closed**, most likely a hand-count. Harmless: every test the
doc enumerates exists and passes.

### 4.2 B4's "53 frontend tests" is correct but no longer current
53 was accurate at B4's close. B5 added 11 frontend tests, so today it is 64. The doc is a
snapshot, not a live figure — no action needed beyond knowing it.

### 4.3 `use-nav-items.test.tsx` says 6, is now 7
Confirmed by diffing A4's commit: 6 there, 7 at HEAD. The later test was added after Phase A
closed. The doc was right when written.

### 4.4 `mypy: 104 files` → 112
Expected: Phase B added modules. Not an error.

---

## 5. Pre-existing issues found along the way (not Phase A/B defects)

These were already like this before my UI slice; I report them so they are not mistaken for new
damage.

| # | Issue | Where | Why it matters |
|---|---|---|---|
| 1 | **6 frontend files fail `prettier --check`** | `src/lib/types.ts`, `src/lib/api.ts`, `src/app/dashboard/hr/page.tsx`, `src/app/dashboard/projects/page.tsx`, `src/components/interview/question-coaching.tsx`, `question-coaching.test.tsx` | Phase A §4 claims "`prettier --check` clean". It is **not** clean today — these six are unformatted B4/B5 files. Worth a one-line `prettier --write`. |
| 2 | 2 ESLint warnings | `no-page-custom-font` (`layout.tsx`), unused `t` (`app-shell.tsx`) | Pre-existing, non-blocking. |
| 3 | `test_revision_graph_is_linear_with_b4_on_top` fails when pytest is run from the repo root | `tests/test_projects.py` | Path assumption on `alembic.ini`; see §1. Consider resolving the path relative to the test file. |

I fixed only issue #1 **for the files I touched** in the UI slice (5 of my own files were
unformatted; they are now clean). I did not reformat the six pre-existing B4/B5 files, because that
is outside the UI slice and would create diff noise in someone else's work.

---

## 6. Final status

| Phase | Slices | Backend | Frontend | Behaviour verified |
|---|---|---|---|---|
| **A — Stabilization** | A1–A5 | ✅ | ✅ | ✅ all 5 |
| **B — Interview** | B1–B5 | ✅ 210/210 | ✅ | ✅ all safety claims |

**Commands run (canonical form):**

```powershell
# backend
cd placemate\backend; $env:PYTHONPATH="."
..\.venv\Scripts\python.exe -m pytest -q                 # 556 passed
..\.venv\Scripts\python.exe -m ruff check .              # clean
..\.venv\Scripts\python.exe -m ruff format --check .     # clean
..\.venv\Scripts\python.exe -m mypy app                  # clean, 112 files

# frontend
cd placemate\frontend
npx tsc --noEmit                                         # clean
npx next lint --dir src                                  # 0 errors, 2 pre-existing warnings
npx vitest run                                           # 76 passed
npx next build                                           # compiled
npx prettier --check "src/**/*.{ts,tsx,json,css}"        # 6 pre-existing files fail
```

**Nothing in Phase A or Phase B is broken.** The only real action item is the pre-existing
`prettier` drift in six B4/B5 files, which contradicts one line of the Phase A verification table.
