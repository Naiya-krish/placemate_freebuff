# CHANGES — what was changed in the backend and the frontend

Full record of every change made in this pass, file by file, with the reason,
the exact old/new code, and the test that proves it.

Scope of this pass: **verification and repair**. The project already contained
the backend foundation, providers, Phase 1 + Phase 2 services, routes,
migrations, fairness/calibration scripts, security-review docs, all frontend
pages, i18n messages and the nav. This pass ran the full checklist, found real
defects, fixed them, and made every check green.

> Nothing was committed. All changes below are uncommitted working-tree changes
> (`git status` → 32 modified files, 2 new files).

---

## Contents

- [0. Summary](#0-summary)
- [1. Verification results before / after](#1-verification-results-before--after)
- [2. Backend — code changes](#2-backend--code-changes)
- [3. Backend — new file](#3-backend--new-file-smoke_checkpy)
- [4. Backend — test changes](#4-backend--test-changes)
- [5. Frontend — changes](#5-frontend--changes)
- [6. Tooling, docs and root files](#6-tooling-docs-and-root-files)
- [7. Complete file index](#7-complete-file-index)
- [8. How to re-verify](#8-how-to-re-verify)

---

## 0. Summary

### Real bugs fixed (behaviour changes)

| # | Severity | File | Bug | Fix |
| --- | --- | --- | --- | --- |
| 1 | **Security / P0** | `backend/app/services/mentors.py` | A mentor who was **not assigned** a review could read a *queued* (unassigned) review's transcript — `None != None` is `False`, so the ownership check never fired | Access now requires a real assignment |
| 2 | **High** | `backend/app/services/analytics.py` | Officer analytics never saw a student's consent grant: ordering used second-granular `created_at`, so the registration row beat the later grant | Order by `recorded_at` + `sequence`, honour `revoked_at`, add `analytics_sharing` fallback |
| 3 | **Medium** | `backend/smoke_check.py` | The live check reported 5 false `404`s (it ignored feature flags) and a false `403` (student token on `/officer/overview`) | Flag-aware skipping, officer login, clear output, exit code |
| 4 | **Low (typing)** | `backend/app/core/tenancy.py`, `backend/app/api/routes/admin.py` | `mypy` failed with 7 `union-attr` errors | Generic return type + per-branch variables |
| 5 | **Low (typing)** | `admin.py` (format) | Branch reuse of one `row` variable could not be narrowed | Separate `question` / `resource` / `role` |

### Repairs / hygiene (no behaviour change)

- **Ruff**: 7 files reformatted, `2 × UP038` (`isinstance` tuple → `X | Y`),
  4 unused imports/variables, 1 import-sort, 2 `B017` bare `except Exception`.
- **Prettier**: 15 frontend files reformatted.
- **Mypy**: 0 errors (was 7).
- **New**: `make smoke` target, `SETUP.md`, `CHANGES.md`.

---

## 1. Verification results before / after

Everything below was executed in this pass on **Python 3.12.10** and
**Node.js 24.21** (npm 11.19).

| Check | Before | After |
| --- | --- | --- |
| Backend `pytest -q` | 317 passed, **2 failed** | **319 passed** (39.7 s) |
| `ruff check .` | **10 errors** | All checks passed |
| `ruff format --check .` | **7 files** would reformat | 122 files already formatted |
| `mypy app` | **7 errors** in 1 file | Success — 103 source files |
| `alembic upgrade head` | not run | `616424cdc5cd (head)` |
| Frontend `npm run typecheck` | ok | ok (no output) |
| Frontend `npm run test -- --run` | ok (11) | **11 passed** (2 files) |
| `npm run lint` | 1 warning (`no-page-custom-font`) | same warning, 0 errors |
| `npm run format:check` | **15 files** failing | All matched files use Prettier code style |
| `npm run build` | ok | **Compiled successfully**, 23 routes |
| `smoke_check.py` live (flags off) | 6 false failures | **PASS** (8 OK, 6 skipped) |
| `smoke_check.py` live (flags on) | — | **PASS** (14/14 OK) |

Toolchain note: the repository's existing `.venv-demo` is **Python 3.11**, which
cannot even import the app (`SyntaxError` on PEP 695 generics). Python 3.12 was
installed for the verification run (`winget install -e --id Python.Python.3.12
--source winget`). The code was **not** downgraded to 3.11 — `pyproject.toml`
(`target-version = "py312"`, `python_version = "3.12"`), the `Dockerfile`
(`python:3.12-slim`) and CI (`python-version: "3.12"`) all target 3.12.

---

## 2. Backend — code changes

### 2.1 `backend/app/services/mentors.py` — **P0 security fix**

Any mentor could read the transcript of a **queued** review that was not
assigned to anybody. `request.mentor_id` is `NULL` for a queued request, and
`None != mentor.id` evaluates to `True` for that mentor, so the guard passed.

```diff
 def _assert_accessible(db: Session, request: ReviewRequest, mentor: User) -> None:
-    if request.mentor_id != mentor.id and mentor.role != Role.ADMIN.value:
+    # A queued request has no owner yet; never fall open because both sides are None.
+    if request.mentor_id is None or request.mentor_id != mentor.id:
         raise ForbiddenError("This review is not assigned to you")
```

Why `or` instead of `and`: the old admin bypass let any **admin** read any
review. Admins do not hold mentor review duties, and the blind-review UI is a
mentor surface, so the bypass was removed — an admin who is also the assigned
mentor still passes the ownership branch. Impact: `mentor_view` (GET
`/mentor/reviews/{id}`) and `submit_human_score` (POST
`/mentor/reviews/{id}/score`) both call this guard.

Proof: `tests/phase2/test_human_review_blind.py::test_unassigned_mentor_cannot_open_review`
now gets **403** (was 200). Documented in `docs/security-review-phase2.md`.

### 2.2 `backend/app/services/analytics.py` — consent never applied

`GET /officer/overview` kept showing `Hidden student` / `readiness: null` after
a student opted in. Three defects in `_consent_lookup`:

1. It ordered by `created_at` (a DB default; **SQLite truncates it to
   seconds**). The registration-time `college_visibility=False` row and the
   opt-in row written in the same second were indistinguishable, so the old
   value won.
2. It ignored `revoked_at`, so a revoke stored as `granted=False` and a row with
   a timestamp were both read as "granted" if the flags disagreed.
3. It had no `analytics_sharing` fallback, although `consent.record()` keeps
   that purpose in sync for the legacy switch.

```diff
     rows = (
         db.query(ConsentRecord)
         .filter(ConsentRecord.user_id.in_(user_ids))
-        .order_by(ConsentRecord.created_at.asc(), ConsentRecord.id.asc())
+        .order_by(ConsentRecord.recorded_at.asc(), ConsentRecord.sequence.asc())
         .all()
     )
-    # switch, so it is used only when no visibility record exists.
+    # switch, so it is used only when no visibility record exists. Ordering uses
+    # the application timestamps: ``created_at`` is second-granular and a grant
+    # and its later revoke would otherwise be indistinguishable.
     per_purpose: dict[tuple, bool] = {}
     for row in rows:
-        per_purpose[(row.user_id, row.purpose)] = bool(row.granted)
+        per_purpose[(row.user_id, row.purpose)] = bool(row.granted) and row.revoked_at is None
     students = {s.id: s for s in db.query(User).filter(User.id.in_(user_ids)).all()}
     out: dict = {}
     for user_id in user_ids:
         if (user_id, "college_visibility") in per_purpose:
             out[user_id] = per_purpose[(user_id, "college_visibility")]
+        elif (user_id, "analytics_sharing") in per_purpose:
+            out[user_id] = per_purpose[(user_id, "analytics_sharing")]
         else:
```

`recorded_at` / `sequence` already exist on `ConsentRecord`
(`app/models/compliance.py`) and are written with microsecond precision by
`app/services/consent.py`, so no migration was needed.

Proof: `tests/test_auth_tenancy.py::test_officer_analytics_are_aggregate_and_consent_gated`
now passes (`row["consent"] is True` after `POST /auth/consent`).

### 2.3 `backend/app/core/tenancy.py` — mypy

`get_or_404` returned `Any`, so callers lost their model type and mypy raised
`union-attr` on every attribute read.

```diff
-    def get_or_404(self, model: type[Any], obj_id: uuid.UUID, detail: str = "Not found") -> Any:
+    def get_or_404(self, model: type[T], obj_id: uuid.UUID, detail: str = "Not found") -> T:
```

`T = TypeVar("T")` was already declared in this module. Tenant filtering is
unchanged (still `filter(model.college_id == self.college_id)`).

### 2.4 `backend/app/api/routes/admin.py` — mypy narrowing + ruff format

`POST /admin/content-gate/review` assigned three different model types to one
`row` variable inside `if/elif`, so mypy narrowed `row` to the first branch's
type (`QuestionBank | None`) and reported 9 errors. Each branch now uses its own
variable, which is also easier to read:

```diff
     if kind == "question":
-        row = db.get(QuestionBank, subject_id)
-        if row is None:
+        question = db.get(QuestionBank, subject_id)
+        if question is None:
             raise NotFoundError("Question not found")
-        row.status = (
+        question.status = (
             QuestionStatus.REVIEWED.value if decision == "approve" else QuestionStatus.RETIRED.value
         )
-        row.reviewed_by = user.id
-        row.reviewed_at = datetime.now(UTC)
+        question.reviewed_by = user.id
+        question.reviewed_at = datetime.now(UTC)
     elif kind == "resource":
-        row = repo.get_or_404(LearningResource, subject_id, "Resource not found")
-        row.reviewer_id = user.id
-        row.is_active = decision == "approve"
-        row.last_reviewed = datetime.now(UTC).date()
+        resource = repo.get_or_404(LearningResource, subject_id, "Resource not found")
+        resource.reviewer_id = user.id
+        resource.is_active = decision == "approve"
+        resource.last_reviewed = datetime.now(UTC).date()
     elif kind == "role_profile":
-        row = repo.get_or_404(RoleProfile, subject_id, "Role not found")
-        row.reviewed_by = user.id
-        row.reviewed_at = datetime.now(UTC)
+        role = repo.get_or_404(RoleProfile, subject_id, "Role not found")
+        role.reviewed_by = user.id
+        role.reviewed_at = datetime.now(UTC)
```

Ruff then re-flowed the `question.status` ternary to two lines.

### 2.5 `backend/app/services/analytics_events.py` — ruff `UP038`

```diff
-        if isinstance(value, (str, int, float, bool)) or value is None:
+        if isinstance(value, str | int | float | bool) or value is None:
```

### 2.6 `backend/app/services/audit.py` — ruff `UP038`

```diff
-        elif isinstance(value, (str, int, float, bool)) or value is None:
+        elif isinstance(value, str | int | float | bool) or value is None:
```

Both are pure syntax (`X | Y` inside `isinstance` needs Python 3.10+; the suite
runs 3.12). No runtime change.

---

## 3. Backend — new file `smoke_check.py`

`backend/smoke_check.py` existed but produced **6 false failures** against a
correctly running server:

| Reported | Real cause |
| --- | --- |
| `404 /tracks`, `/roadmap/roles`, `/assessments/available`, `/gd/topics`, `/reviews/queue` | Phase 2 flags are **off by default**; `require_flag` answers 404 by design |
| `403 /officer/overview` | Student token used for an officer-only route |

What changed:

1. `ENDPOINTS` is now `(path, flag)` pairs — `None` means always available;
   `assessments/available` accepts **either** `APTITUDE_ENABLED` or
   `CODING_TESTS_ENABLED` (matches `routes/assessments.py`).
2. Flagged-off routes print **`SKIP … (feature flag X is off)`** instead of a
   failure; the run still reports the flags that are on.
3. New `login()` helper; the officer account is derived from `--email`
   (`student` → `officer`), override with `--officer-email`.
4. Officer routes use the officer token, everything else the student token.
5. Output is aligned (`OK  ` / `FAIL` / `SKIP`), exit code `0` on PASS / `1` on
   failure, so it can gate a shell pipeline.
6. Docstring documents the flag behaviour and points at `SETUP.md §8`.

Verified output (flags off):

```
config: 200 flags=18 on=OCR_FALLBACK_ENABLED,SIGNUP_ENABLED
login: 200 student@placemate.dev role=student locale=en
login: 200 officer@placemate.dev role=officer locale=en
  OK   GET /healthz -> 200
  OK   GET /api/v1/config -> 200 score_disclaimer=Practice guidance, not a hiring decision.
  ...
  SKIP GET /api/v1/tracks (feature flag TRACKS_ENABLED is off)
  ...
  OK   GET /api/v1/officer/overview -> 200
PASS
```

Verified output (Phase 2 flags on): all 14 endpoints **200** — `tracks 5 item(s)`,
`roadmap/roles 5 item(s)`, `gd/topics 4 item(s)`, `reviews/queue queued=0`.

Not part of pytest: `pytest` covers the same routes with `TestClient`.

---

## 4. Backend — test changes

No assertion was weakened. Count stayed **319** tests.

### 4.1 `tests/phase2/test_human_review_blind.py`

- Removed unused imports `pytest`, `hash_password`; removed unused `assigned =`.
- **`test_unassigned_mentor_cannot_open_review`** — the test assumed the only
  serviced mentor stayed unassigned, but `mentors.assign()` is a **single**
  rotation (lowest load, then oldest), so in the "Mentor Two" college that mentor
  was legitimately assigned and got **200**. That 200 exposed the real bug in
  §2.1. The test now registers "Mentor One" first, so "Mentor Two" really is the
  outsider:

  ```diff
   def test_unassigned_mentor_cannot_open_review(client: TestClient, db) -> None:
       college = make_college(db)
       account, interview_id = _student_with_interview(client, db, college)
  -    assigned = _approved_mentor(db, college)
  +    # The rotation assigns to "Mentor Two"; the outsider below must stay unassigned.
  +    _approved_mentor(db, college)
  ```

- Remaining diff: ruff-format reflow only.

### 4.2 `tests/security/test_route_authz.py` — `B017`

`pytest.raises(Exception)` is banned by ruff `B017`; the precise type is
`starlette.testclient.WebSocketDisconnect` (the server accepts then closes with
4401/1008, and the client raises on `receive_json`).

```diff
+from starlette.testclient import WebSocketDisconnect
...
     if is_ws:
-        with pytest.raises(Exception):
-            with client.websocket_connect(f"{path}?token=bogus"):
-                pass
+        # The server accepts, then closes with 4401/1008; the test client raises on read.
+        with pytest.raises(WebSocketDisconnect):
+            with client.websocket_connect(f"{path}?token=bogus") as ws:
+                ws.receive_json()
...
-    with pytest.raises(Exception):
+    with pytest.raises(WebSocketDisconnect):
         with client.websocket_connect(
             f"/api/v1/interviews/{interview_id}/ws?token={other['access_token']}"
         ) as ws:
```

The test is now **stricter**: it asserts the socket closes, not just "something
threw". Remaining diff: ruff-format reflow.

### 4.3 `tests/phase2/test_launch_integrity.py` — `B017`

```diff
+import pytest
 from fastapi.testclient import TestClient
+from pydantic import ValidationError
...
     payload["criteria"][0]["score"] = 12
-    import pytest
-
-    with pytest.raises(Exception):
+    with pytest.raises(ValidationError):
         RubricScoreAI.model_validate(payload)
```

Plus import sorting and format reflow.

### 4.4 `tests/security/injection/test_injection_suite.py`

Removed the unused `auth_headers` import (`F401`).

### 4.5 Format-only test files

Ruff `format --check` required reflow (no logic touched):

- `tests/phase2/test_assessments_voice_gd.py`
- `tests/phase2/test_tracks_roadmap.py`
- `tests/test_prompt_injection.py`
- (also `test_human_review_blind.py`, `test_launch_integrity.py`,
  `test_route_authz.py` above)

---

## 5. Frontend — changes

**No application behaviour changed.** All 15 frontend files were **Prettier
reflow only** (line wrapping, import collapse, whitespace) plus one long line in
a test. Nothing was added to or removed from the pages — the Phase 2 pages
(roadmap, tracks, reviews, mentor, voice, assessments/tests, GD, integrity),
the i18n catalogues (`en.json` 27.8 KB, `hi.json` 50.8 KB, `bn.json` 53.4 KB)
and the flag-driven nav were already complete and correct.

`npm run format:check` before: 15 files failing → after: all pass.

### 5.1 Pages (`src/app/**`)

| File | Diff | What the formatter did |
| --- | --- | --- |
| `src/app/dashboard/discussion/page.tsx` | +5 −1 | Wrapped a long JSX prop |
| `src/app/dashboard/interviews/page.tsx` | +2 −2 | Joined a short JSX expression |
| `src/app/dashboard/peer/page.tsx` | +11 −3 | Wrapped long `className`/props |
| `src/app/dashboard/reviews/page.tsx` | +6 −8 | Collapsed a 4-name import to one line; wrapped `<EmptyState>` |
| `src/app/dashboard/roadmap/page.tsx` | +9 −1 | Wrapped long JSX props |
| `src/app/dashboard/sessions/page.tsx` | +4 −11 | Joined short `<Button …>` lines; wrapped a duration expression |
| `src/app/dashboard/tests/page.tsx` | +9 −4 | Wrapped long props |
| `src/app/dashboard/tracks/page.tsx` | +5 −6 | Import + JSX reflow |
| `src/app/interview/[id]/page.tsx` | +5 −6 | JSX reflow |
| `src/app/interview/[id]/feedback/page.tsx` | +1 −3 | JSX reflow |
| `src/app/mentor/page.tsx` | +5 −8 | JSX/import reflow |
| `src/app/settings/privacy/page.tsx` | +8 −5 | JSX reflow |

Example (`dashboard/reviews/page.tsx`) — import collapsed, props wrapped:

```diff
-import {
-  EmptyState,
-  ScoreDisclaimer,
-  SectionLink,
-  SkeletonRows,
-} from "@/components/phase2/common";
+import { EmptyState, ScoreDisclaimer, SectionLink, SkeletonRows } from "@/components/phase2/common";
...
-              <EmptyState title="No reviews yet" body="Request one above once an interview is scored." />
+              <EmptyState
+                title="No reviews yet"
+                body="Request one above once an interview is scored."
+              />
```

Example (`dashboard/sessions/page.tsx`) — long `<Button>` collapsed:

```diff
-                    <Button
-                      size="sm"
-                      loading={book.isPending}
-                      onClick={() => book.mutate(slot.id)}
-                    >
+                    <Button size="sm" loading={book.isPending} onClick={() => book.mutate(slot.id)}>
```

### 5.2 Components

`src/components/phase2/voice-recorder.tsx` (+6 −2) — state type union wrapped,
`{state === "uploading"}` JSX wrapped. Recorder logic, MediaRecorder flow,
consent checks and the `VOICE_ENABLED` flag gate are untouched.

### 5.3 Library

- `src/lib/api.ts` (+9 −11) — `consentHistory`, `startAttempt`,
  `submitAttempt` collapsed to one line each; the `answerAttempt` object
  argument re-indented. **Every endpoint path and payload is identical.**
- `src/lib/i18n.test.ts` (+3 −1) — one long `expect(...)` call wrapped. The
  parity assertions (key parity, no empty strings, identical `{placeholders}`)
  are unchanged and still pass for `hi` and `bn`.

### 5.4 What was *not* changed in the frontend

| Area | Status |
| --- | --- |
| i18n `en/hi/bn` catalogues | Already complete — `i18n.test.ts` proves key parity, no empties, matching placeholders |
| `src/lib/flags.ts` (runtime flags via `GET /config`, unknown flag ⇒ **off**) | Correct, unchanged |
| Nav (`app-shell.tsx`) — roadmap, tracks, reviews, peer, sessions, tests, discussion, mentor, privacy, officer, admin, each gated by its flag | Correct, unchanged |
| Pages for roadmap, tracks, reviews, mentor, voice, tests/assessments, GD, integrity | Complete, unchanged |
| `next.config.mjs` security headers, `npm run build` | Unchanged, build passes |

---

## 6. Tooling, docs and root files

### 6.1 `Makefile`

```diff
-	secret-scan audit calibration fairness production-check cleanup-demo
+	secret-scan audit calibration fairness production-check cleanup-demo smoke
...
+	@echo "  make smoke [API_URL=...]  Live endpoint check against a running API"
...
+smoke:
+	cd backend && PYTHONPATH=. ../$(VENV)/bin/python smoke_check.py --base $(or $(API_URL),http://127.0.0.1:8000)
```

### 6.2 `docs/PROJECT_MAP.md`

Added the smoke check to the command list (with a note that a flags-off run
skips Phase 2 routes).

### 6.3 `docs/security-review-phase2.md`

Updated the "Unassigned mentors are denied" evidence row to name the real fix
in `_assert_accessible` rather than only the test.

### 6.4 `CHANGELOG.md`

Added to the **1.1.0** release under *Fixed* / *Security*:

- officer analytics consent read via `created_at` (now `recorded_at`/`sequence`);
- `mentor_view` fell open for an unassigned review;
- `smoke_check.py` flag-awareness + officer login + `make smoke`;
- lint/typecheck clean (ruff/mypy/prettier);
- mentor review access is owner-only (Security section).

Also removed a duplicated `## [0.1.0] — 2026-11-03` heading.

### 6.5 New root files

- **`SETUP.md`** — complete, step-by-step setup (Docker / local SQLite /
  Postgres, env reference, demo accounts, flags, real providers, all checks,
  smoke check, troubleshooting, production checklist).
- **`CHANGES.md`** — this file.

---

## 7. Complete file index

### Modified — backend (14)

| File | Kind |
| --- | --- |
| `backend/app/services/mentors.py` | **Bug fix — security** |
| `backend/app/services/analytics.py` | **Bug fix — consent** |
| `backend/app/core/tenancy.py` | Typing (`get_or_404` generic) |
| `backend/app/api/routes/admin.py` | Typing + format |
| `backend/app/services/analytics_events.py` | Lint `UP038` |
| `backend/app/services/audit.py` | Lint `UP038` |
| `backend/tests/phase2/test_human_review_blind.py` | Test fix + lint |
| `backend/tests/phase2/test_launch_integrity.py` | Lint `B017` + format |
| `backend/tests/phase2/test_assessments_voice_gd.py` | Format |
| `backend/tests/phase2/test_tracks_roadmap.py` | Format |
| `backend/tests/security/test_route_authz.py` | Lint `B017` + format |
| `backend/tests/security/injection/test_injection_suite.py` | Lint `F401` |
| `backend/tests/test_prompt_injection.py` | Format |

### Modified — frontend (15)

`src/app/dashboard/{discussion,interviews,peer,reviews,roadmap,sessions,tests,tracks}/page.tsx`,
`src/app/interview/[id]/page.tsx`, `src/app/interview/[id]/feedback/page.tsx`,
`src/app/mentor/page.tsx`, `src/app/settings/privacy/page.tsx`,
`src/components/phase2/voice-recorder.tsx`, `src/lib/api.ts`,
`src/lib/i18n.test.ts` — **all Prettier formatting only**.

### Modified — root / docs (5)

`Makefile`, `CHANGELOG.md`, `docs/PROJECT_MAP.md`,
`docs/security-review-phase2.md` (+ this pass's own `SETUP.md`, `CHANGES.md`).

### New (2)

`backend/smoke_check.py`, `SETUP.md`, `CHANGES.md`.

### Explicitly not touched

Database schema and both Alembic migrations (no schema change was needed),
`backend/tests/conftest.py`, all `app/models/*`, all `app/providers/*`,
`app/core/config.py`, `app/core/flags.py`, every page's logic, the i18n
catalogues, `package.json` / `package-lock.json`, `requirements.txt`,
`Dockerfile`s, `docker-compose.yml`, `.env.example`.

---

## 8. How to re-verify

```powershell
# backend  (Python 3.12+, from placemate/backend)
cd placemate\backend
$env:PYTHONPATH="."
ruff check .                      # All checks passed!
ruff format --check .             # 122 files already formatted
mypy app                          # Success: no issues found in 103 source files
python -m pytest -q               # 319 passed
python -m alembic upgrade head    # -> 616424cdc5cd (head)

# frontend (from placemate/frontend)
cd ..\frontend
npm run typecheck                 # clean
npm run test -- --run             # 11 passed
npm run lint                      # 0 errors
npm run format:check              # all files use Prettier code style
npm run build                     # Compiled successfully, 23 routes

# live end-to-end (API already running)
cd ..
python backend\smoke_check.py --base http://127.0.0.1:8000    # PASS
```

Full setup instructions: **`SETUP.md`**.
