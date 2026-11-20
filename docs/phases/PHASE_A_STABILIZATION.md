# Phase A — Stabilization

> **State:** ✅ **Complete (5/5 slices)** — commits `c33e000`, `9ce74ef`, `507b82c`; tag `pre-audit-baseline`
> **Purpose:** nothing new. Fix what is broken, protect what is fixed, and make the documentation
> true — **before** any feature work.
> **Why before features:** a broken or unprotected system has no value regardless of what it can
> demo, and two P0 authorization defects were sitting uncommitted on one developer's disk.

---

## 1. Entry state

| | |
| --- | --- |
| HEAD | `171580f` |
| Working tree | **57 modified, 13 untracked, 0 commits, 0 tags** |
| Held, uncommitted | the P0 mentor-authz fix, the officer-consent fix, slice B1, a Bengali repair |
| Tests | 340 passing |
| Live High-severity risks | R1 (uncommitted security fixes), R3 (over-claiming adaptivity) |

---

## 2. Slices

### A1 — Commit and protect the baseline — ✅

**Problem.** Two authorization fixes existed only on one disk. One `git clean` and they are gone.

**What shipped.**
* Committed everything and tagged **`pre-audit-baseline`**.
* **`.env.example` carried a real-looking `JWT_SECRET`.** Reset to
  `replace-me-with-a-64-char-random-string`.

**Why that secret mattered more than it looks.** It had never reached git history (verified with
`git log -S`), but the production guard rejects only *known* placeholder strings. A real-looking value
would have **passed** the guard. The protection was luck, not design.

**Files:** `.env.example`, the whole working tree.
**Tests:** the existing 340; the P0 fixes already had coverage (`test_human_review_blind.py`,
`test_auth_tenancy.py`).

**Acceptance:** ✅ clean `git status`, ✅ tag set, ✅ suite green on the committed tree.

---

### A2 — Documentation that existed nowhere — ✅

**Problem.** `AGENTS.md` §8 says "Tokens live in `docs/design.md`" and §4.5 says "write a short ADR in
`docs/adr/`". **Neither existed.** `PLANNING.md` still called Phase 3 "planned, not built".

**What shipped.**

| File | Content |
| --- | --- |
| **`docs/design.md`** *(new)* | Colour tokens and their utilities, the gradient rule, typography, radii/spacing/elevation, motion, layout, a11y, an "adding a page" checklist. States that `tailwind.config.ts` and `globals.css` are the source of truth |
| **`docs/adr/README.md`** *(new)* | Index; ADRs 001–010 stay inline in `ARCHITECTURE.md` §8 |
| **`docs/adr/011…017`** *(new)* | Deterministic plan · per-section probe budget · probe ≠ slot · client preview mirror · async scoring · single flag source · shared nav list |
| `PLANNING.md` | Phase 3 marked in progress; B1 recorded as built behind a flag; B2 named next |

**Tests:** `tests/test_docs_integrity.py`
* `CLAUDE.md` == `AGENTS.md` (normalised for CRLF)
* `AGENTS.md` §15 still present
* **every `docs/` path referenced by `AGENTS.md` exists**
* `PLANNING.md` no longer says "planned, not built"

---

### A3 — Flag integrity — ✅

**Problem.** Two sources of truth (`feature_flags` dict + per-flag booleans), reconciled only for
explicitly-set fields. Consequences:

* `/config` and `flag()` could disagree — **a kill switch that lies**.
* **`STUDY_ENABLED` gated nothing**, while the L6 pilot endpoints (content gate, calibration sets,
  settings, review queues, demo data) were reachable by **any admin**.
* `CONTENT_GATE_ENABLED` and `JUDGE0_ENABLED` were real switches **invisible in `/config`**.

**What shipped.**

| Change | File |
| --- | --- |
| Lower-case booleans are the **only** source; `feature_flags` is derived in `_defaults` | `core/config.py` |
| `FLAG_DEFAULTS` (value) + `FLAG_NAMES` (list) | `core/config.py` |
| Legacy upper-case dict still accepted: an explicit boolean wins, otherwise its value is **adopted** | `core/config.py` |
| `flag()` simplified to a plain attribute read | `core/config.py` |
| `require_study` → **404** on the L6 endpoints | `api/routes/admin.py` |
| `CONTENT_GATE_ENABLED`, `JUDGE0_ENABLED` added to the table | `core/config.py` |

**Tests:** `tests/test_flag_integrity.py` — **9 tests**
* table ⇄ field agreement · coverage of every `*_enabled` field · intentionally-on defaults
* legacy uppercase dict adopted · explicit boolean wins
* **every flag is read somewhere in `app/`**
* L6 endpoints 404 when off, 200 when on
* infrastructure switches (`scoring_async_enabled`) deliberately excluded from `/config`

**ADR:** [016](../adr/016-single-flag-source.md).

---

### A4 — Navigation parity — ✅

**Problem.** The sidebar knew 12 destinations; the ⌘K palette knew **6**. A page could be visible and
unreachable at the same time.

**What shipped.**

| Change | File |
| --- | --- |
| **New** `useNavItems(role)` — the only list of destinations | `frontend/src/hooks/use-nav-items.ts` |
| Sidebar, mobile bar and palette all read it | `app-shell.tsx`, `command-palette.tsx` |
| `mobileNavItems()` caps the bottom bar at 5 | same file |
| `nav.toggleTheme` added to en/hi/bn (was hardcoded English) | `messages/*.json` |

**UI constraint honoured:** no new colours, no typography change, no layout change. Same components,
same tokens.

**Tests:** `frontend/src/hooks/use-nav-items.test.tsx` — **6 tests**
* ungated destinations with every flag off
* every gated destination appears when its flag is on
* **one flag off hides only its own destination**
* officer/admin/mentor role matrices
* mobile bar ≤ 5

**ADR:** [017](../adr/017-shared-nav-list.md).

---

### A5 — Scoring off the WebSocket request path — ✅

**Problem.** `finish_interview` makes three model calls plus validation and retries, and it ran
**inside the WebSocket request**. A slow provider held the socket open with the student's work already
submitted. The ARQ queue existed but was reached through a silent `except`.

**What shipped.**

| Change | File |
| --- | --- |
| `SCORING_ASYNC_ENABLED` (default **true**), `SCORING_ASYNC_TIMEOUT_SECONDS` | `core/config.py` |
| `_enqueue_scoring` now **returns whether it queued**; the silent fallback is gone | `api/routes/interviews.py` |
| WS `finish`: mark `COMPLETED` + `scoring_status="queued"` **before any model call** → enqueue → send `scoring_queued` → close socket | `api/routes/interviews.py` |
| Client handles `scoring_queued` | `app/interview/[id]/page.tsx` |
| **Feedback page polls every 3 s while `scoring_status != "scored"`** | `app/interview/[id]/feedback/page.tsx` |

**The defect only visible end-to-end.** Queuing scoring without the client poll would have left every
student on "pending" **forever**. Unit tests would still have passed; the workflow would have been
dead. Found by tracing the change through the client, not by reading the diff.

**Tests:** `tests/test_scoring_async.py` — **4 tests**
* async is the default
* `_enqueue_scoring` returns False when disabled
* returns False when Redis is unreachable (fails fast, does not hang)
* **status is set before enqueueing and before the inline scorer** (pins the ordering)

**ADR:** [015](../adr/015-scoring-on-the-queue.md).

---

## 3. Defect ledger — opened and closed in Phase A

| ID | Defect | Severity | Slice |
| --- | --- | --- | --- |
| D-A1 | Uncommitted P0 security fixes | **High** | A1 |
| D-A2 | Real-looking `JWT_SECRET` in `.env.example` | **High** | A1 |
| D-A3 | Bengali mojibake, 4,833 strings | **High** | A1 |
| D-A4 | `STUDY_ENABLED` gated nothing; pilot endpoints open to any admin | **High** | A3 |
| D-A5 | Feedback page never polled → async scoring would strand the student | **High** | A5 |
| D-A6 | Two flag sources could disagree | Medium | A3 |
| D-A7 | `flag()` preferred a stale derived dict over the field | Medium | A3 |
| D-A8 | `CONTENT_GATE_ENABLED` / `JUDGE0_ENABLED` invisible in `/config` | Medium | A3 |
| D-A9 | `CLAUDE.md` drift | Medium | A2 |
| D-A10 | Scoring synchronous in the WS path | Medium | A5 |
| D-A11 | Command palette 6 of 12 | Low | A4 |
| D-A12 | `docs/design.md`, `docs/adr/` absent | Low | A2 |
| D-A13 | `PLANNING.md` Phase 3 stale | Low | A2 |
| D-A14 | Palette hardcoded English "Toggle theme" | Low | A4 |

**Five of the fourteen were High.** Four of those five were only findable by running or tracing the
system — a standing argument for the audit-then-fix pattern.

---

## 4. Verification (final)

| Check | Result |
| --- | --- |
| `pytest -q` | **359 passed** (was 344) |
| `ruff check` / `ruff format --check` | clean |
| `mypy app` | clean, 104 files |
| `npm run typecheck` / `npm run lint` | clean |
| `prettier --check` | clean |
| `npm run test -- --run` | **27 passed** (was 21) |
| `npm run build` | ✓ compiled |

---

## 5. What remains

**Nothing in Phase A.** Every slice is closed.

Carried forward, deliberately:

| Item | Why | Phase |
| --- | --- | --- |
| ARQ queue never exercised against a live Redis | Queue path verified by unit tests + unreachable-Redis path; a real round-trip needs Redis running | D4 |
| No Playwright run | CI has no e2e job; the interview flow is unverified end to end | D4 |
| Judge0 / live STT untested | Needs infrastructure / a credential | C1, D4 |
| Admin content-approval **UI** | API is complete and now correctly gated; the page is not built | D1 |
| Flag-coverage test is a static scan | Proves a flag is *mentioned*, not that every gate is correct | — |

---

## 6. Risks moved

| Risk | Before | After |
| --- | --- | --- |
| R1 uncommitted P0 fixes | **High** | **Closed** |
| R2 `CLAUDE.md` drift | High | Closed (Phase A1/A2, earlier) |
| R3 over-claiming adaptivity | **High** | **Still open** — only B3 closes it |
| R5 sync scoring | Medium | Closed |
| R6 flag sources | Medium | Closed |
| R11 docs ahead of code | Medium | Low (guarded by test) |
| R16 bus factor / no commits | **High** | Low |

**The one High risk this phase could not close is R3** — and it cannot be closed by documentation. It
needs Phase B3, or honest product copy until then.
