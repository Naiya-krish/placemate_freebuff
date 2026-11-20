# Stabilization Slice — Development Report

> **Date:** 2026-11-18 · **Commits:** `c33e000` (A1), `9ce74ef` (A2–A5) · **Tag:** `pre-audit-baseline`
> **Scope:** fix verified critical bugs, security problems and incomplete workflows. **No new
> features.** Architecture and UI preserved.
> **Companions:** [`AUDIT_REPORT.md`](AUDIT_REPORT.md) · [`ROADMAP.md`](ROADMAP.md) ·
> [`RISKS.md`](RISKS.md) · [`FIRST_SLICE.md`](FIRST_SLICE.md)

---

## Slice report: stabilization (Phase A)

### Changed

**A1 — commit and protect the P0 security fixes**
* Committed the working tree: mentor-authorization fix, officer-consent read fix, slice B1, and the
  Bengali translation repair. Tagged `pre-audit-baseline`.
* **`.env.example` contained a real-looking `JWT_SECRET`.** Reset to a `replace-me` placeholder. It
  never reached git history (verified with `git log -S`), and the production guard rejects
  `replace-me`, so the leaked value would have *bypassed* the guard — the placeholder is the safe
  state.

**A2 — documentation that existed nowhere**
* **`docs/design.md`** created: the token document `AGENTS.md` §8 points at (colours, typography,
  shape, motion, a11y, an "adding a page" checklist). It states plainly that `tailwind.config.ts` and
  `globals.css` are the source of truth.
* **`docs/adr/`** created with ADR-011…017 recording the decisions made in B1 and this slice.
* **`PLANNING.md`** no longer claims Phase 3 is "planned, not built"; it records B1 as built behind a
  flag and names B2 as next.
* `test_docs_integrity.py` now **fails if any `docs/` path referenced by `AGENTS.md` does not
  exist**, and if `PLANNING.md` says "planned, not built".

**A3 — flag integrity (security-adjacent)**
* `feature_flags` is now **derived** from the declared booleans in `_defaults`, so `/config` and
  `flag()` cannot disagree. `FLAG_DEFAULTS`/`FLAG_NAMES` hold the single list.
* **`STUDY_ENABLED` gated nothing** while the L6 pilot endpoints (content gate, calibration sets,
  settings, review queues, demo-data) were reachable by **any admin**. Now 404 via `require_study`,
  matching `require_flag` so the tooling cannot be enumerated.
* `CONTENT_GATE_ENABLED` and `JUDGE0_ENABLED` were real switches **invisible in `/config`**; added.
* Simplified `flag()` to a plain attribute read.

**A4 — navigation parity**
* New `frontend/src/hooks/use-nav-items.ts` is the **only** list of destinations. Sidebar, mobile
  bottom bar (`mobileNavItems`, capped at 5) and ⌘K all read it.
* The palette previously knew **6 of 12** student destinations; it can no longer drift.
* `nav.toggleTheme` added to en/hi/bn (the palette hardcoded English for that row).

**A5 — scoring off the WebSocket request path**
* `SCORING_ASYNC_ENABLED` (default **true**): the interview is marked `COMPLETED` with
  `scoring_status="queued"` **before any model call**, the job is enqueued, a `scoring_queued` event
  is sent, and the socket closes immediately.
* The feedback page now **polls every 3 s while `scoring_status != "scored"`** — without this the
  queued path would strand the student on "pending" forever.
* The synchronous path is now an **explicit, logged choice** for environments without Redis, not a
  silent `except` fallback.

### Commands run and results

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `pytest -q` | **359 passed**, 10 warnings (was 344) |
| Flag integrity | `pytest tests/test_flag_integrity.py` | **9 passed** |
| Scoring async | `pytest tests/test_scoring_async.py` | **4 passed** |
| Docs integrity | `pytest tests/test_docs_integrity.py` | **4 passed** |
| Lint | `ruff check .` | clean |
| Format | `ruff format --check .` | clean |
| Types | `mypy app` | clean, 104 files |
| Frontend types | `npm run typecheck` | clean |
| Frontend lint | `npm run lint` | clean for changed files (1 pre-existing warning elsewhere) |
| Frontend format | `prettier --check` | clean |
| Frontend tests | `npm run test -- --run` | **27 passed**, 5 files (was 21) |
| Build | `npm run build` | **✓ Compiled successfully** |

### Assumptions / ADRs

| Assumption | ADR |
| --- | --- |
| `STUDY_ENABLED` gates the L6 pilot tooling (the launch pack's definition), so an off flag means 404 | 016 |
| The legacy upper-case `FEATURE_FLAGS` dict stays supported as input and is *adopted* into the boolean | 016 |
| `scoring_async_enabled` is infrastructure, deliberately **not** exposed in `/config` | 016 |
| Async scoring is correct by default; synchronous is opt-out, never silent | 015 |
| One nav hook owns role/flag routing for all three surfaces | 017 |
| B1 decisions (deterministic plan, per-section probes, probe ≠ slot, client preview mirror) | 011–014 |

### Known gaps or risks

* **Not exercised against a live Redis.** The queue path is verified by unit tests (disabled setting,
  unreachable Redis, ordering of the status change vs. the model call). A real ARQ round-trip needs a
  running Redis — **stop-and-ask** territory, not guessed here.
* **No Playwright run.** The CI workflow still has no e2e job; the interview-flow e2e remains
  unverified after this change. That is slice D4.
* **Judge0 and live Google STT/TTS remain untested** (risk R12). Unchanged by this slice, still open.
* **The flag-coverage test is a static scan** of `app/` for the flag name. It proves a flag is
  *mentioned*, not that the mention is a real gate everywhere it matters. It would have caught the
  original `STUDY_ENABLED` defect; it is not a proof of completeness.
* **`docs/design.md` is documentation about tokens**, not a generator. If `globals.css` changes, the
  file must be updated by hand — the code wins on conflict, by design.
* **Two commits, not one.** A1 was committed separately *because* it was the safety valve; the rest
  followed. History is not squashed deliberately.
* Content depth (R14) is untouched — still seed data, still a staffing task.

### You verify

```powershell
# 1. Everything still passes
cd "c:\Users\KRISHNENDU\Pythonproject\python for Ai\placemate-phase1_claude\placemate\backend"
$env:PYTHONPATH="."; ..\.venv\Scripts\python.exe -m pytest -q          # 359 passed
cd ..\frontend; npm run typecheck; npm run test -- --run               # 27 passed

# 2. The flags now tell the truth
git -C .. log --oneline -3                                             # c33e000, 9ce74ef on top
#   with the API running and STUDY_ENABLED unset:
#   GET /api/v1/admin/settings as an admin  ->  404 (was 200)
#   GET /api/v1/config                      ->  every FLAG_NAMES entry present

# 3. Navigation parity
#   press ⌘K on /dashboard with ROADMAP_ENABLED=true  ->  "Roadmap" appears
#   the same item appears in the sidebar (one list, both surfaces)

# 4. Async scoring (needs Redis + worker running)
#   finish an interview -> the socket closes with a "scoring" state, and the
#   feedback page shows a score within a few seconds without a manual reload
```

### Next slice

**B2 — structured project evidence**, per `docs/FIRST_SLICE.md`. Phase A is now closed; B2 is the
next feature slice and the first real step toward the differentiator.

---

## Defect ledger — what this slice closed

| ID (from `AUDIT_REPORT.md` §3.2) | Defect | Status |
| --- | --- | --- |
| O1 | Uncommitted P0 security fixes | **Closed** — committed + tagged |
| O2 | Admin UI cannot approve content | **Open** — API gated correctly now; UI is D1 |
| O3 | Two flag sources; `STUDY_ENABLED` did nothing | **Closed** |
| O4 | Command palette incomplete | **Closed** |
| O5 | Scoring synchronous in the WS path | **Closed** (queue default; sync is explicit) |
| O6 | Judge0 / live STT untested in CI | **Open** — C1 / D4 |
| O7 | `docs/design.md`, `docs/adr/` absent | **Closed** |
| O8 | `PLANNING.md` Phase 3 stale | **Closed** |

**New defects found and fixed while working on the above:**

| Defect | Severity | How it was found |
| --- | --- | --- |
| `.env.example` held a real-looking `JWT_SECRET` | **High** | Reviewing the staged diff before the first commit |
| Feedback page never polled → async scoring would strand the student | **High** | Tracing the A5 change end to end through the client |
| `CONTENT_GATE_ENABLED` / `JUDGE0_ENABLED` invisible in `/config` | Medium | The new coverage test |
| `flag()` preferred a stale derived dict over the field | Medium | A failing assertion in the new suite |
| Palette hardcoded an English "Toggle theme" | Low | Adding the shared nav hook to i18n |

---

## What this slice deliberately did **not** do

* No new feature, no new page, no UI redesign.
* No change to any student-facing flag **default** (all still off except `SIGNUP_ENABLED`,
  `OCR_FALLBACK_ENABLED`, `CONTENT_GATE_ENABLED` by existing design).
* No change to `AGENTS.md` — so `CLAUDE.md` stays identical by construction (still guarded by test).
* No migration. No database change at all.
