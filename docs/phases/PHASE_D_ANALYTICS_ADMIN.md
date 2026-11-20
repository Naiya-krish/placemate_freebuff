# Phase D — Analytics, Administration and Hardening

> **State:** ⚪ **Not started (0/4 slices)**
> **Purpose:** make the platform operable and credible — an admin who can actually approve content, an
> officer who can act on a skill gap, a roadmap that responds to real weaknesses, and CI that would
> catch what a reviewer missed.
> **Priority:** D1 and D4 are P0/P1 operational blockers. D2 and D3 depend on B4.

---

## 1. D1 — Admin console completion — ⚪

> **Priority:** **P1** · **Status:** class 3 — the API is complete, the page covers ~4 of 10 capabilities
> **Deps:** Phase A ✅ (A2, A3) · **Complexity:** M

### 1.1 The problem

`routes/admin.py` implements colleges, questions, rubrics **and** content gate, calibration sets,
settings, review queues, demo-data checks. `frontend/src/app/admin/page.tsx` calls only overview,
colleges, questions and rubrics.

**Consequence:** an admin **cannot approve an unreviewed question from a browser.** In production,
scoring uses `reviewed` questions only — so the content pipeline that a pilot needs **stalls**, and an
operator resorts to raw API calls or a database edit, bypassing the audit trail.

### 1.2 Scope

**Tabs on the existing `/admin` page — no new route, no redesign.**

| Tab | Endpoint |
| --- | --- |
| Content gate (what is still placeholder, reviewer + date) | `GET /admin/content-gate`, `POST /admin/content-gate/review` |
| Review queues | `GET /admin/review-queues` |
| Calibration sets | `GET /admin/calibration-sets`, `POST /admin/calibration/status` |
| Rubric anchors editor | anchor CRUD (currently seeded only) |
| Settings | `GET /admin/settings` |
| Demo-data check | `GET /admin/demo-data` |

> **Note:** all of the above are now gated by `STUDY_ENABLED` (Phase A, A3) and return **404** when
> it is off. The UI must reflect that (hide the tabs, or show a disabled state — never a broken page).

### 1.3 Acceptance

- [ ] An admin can approve a question and see it leave the gate queue
- [ ] Anchors are editable and persisted
- [ ] Settings toggles persist
- [ ] With `STUDY_ENABLED` off the tabs are hidden, and the page still renders
- [ ] Every action is in the audit log

### 1.4 Tests

Admin-route authz (auto-covered by `security/test_route_authz.py`) · approval transition test ·
flag-off renders without the L6 tabs · Vitest for tab visibility per flag.

---

## 2. D2 — Officer analytics depth — ⚪

> **Priority:** P1 · **Status:** class 1 → needs improvement · **Deps:** B4 · **Complexity:** M

### 2.1 Scope

| Layer | Change |
| --- | --- |
| **Frontend** | skill-gap drill-down by dimension; intervention tracking |
| **Backend** | dimension roll-ups from rubric criteria (and from B4 per-question data **only as coaching, never as an aggregate score**) |
| **Security/fairness** | aggregates only; suppression rules unchanged; **per-question coaching scores excluded** |

### 2.2 Acceptance

- [ ] Drill-down never reveals an individual student without a consent-ledger opt-in
- [ ] `MIN_GROUP_SIZE` suppression and the differencing guard hold at every drill level
- [ ] CSV and PDF use the same rules

### 2.3 Tests

Suppression extended to the new dimensions · differencing-guard test · consent-gated named row ·
export-parity test.

---

## 3. D3 — Roadmap fed by interview weaknesses — ⚪

> **Priority:** P8 · **Status:** class 2 — the planner's input is proficiency, **not** scored weaknesses
> **Deps:** B4 · **Complexity:** S

### 3.1 Scope

* `services/roadmap_planner.py` consumes **scored rubric weaknesses** (and B4 per-question signals)
  instead of proficiency alone.
* The feedback screen's "improve your weakest criterion" becomes a **real roadmap task**, not a copy
  line.

### 3.2 Acceptance

- [ ] After an interview, the roadmap contains a task targeting the weakest criterion
- [ ] Re-planning after each interview is deterministic and idempotent
- [ ] A low-confidence interview does not drive a roadmap task

### 3.3 Tests

Planner-input test · "weakest criterion produces a task" · idempotence · low-confidence exclusion.

---

## 4. D4 — Security and CI hardening — ⚪

> **Priority:** **P0 (CI items)** · **Status:** class 2 · **Deps:** Phase A ✅ · **Complexity:** M

### 4.1 What CI has today

`.github/workflows/ci.yml`: backend lint / mypy / pytest, frontend lint / typecheck / test / build.

### 4.2 What is missing — and why it matters

| Missing job | Why |
| --- | --- |
| **Secret scan** | A real-looking `JWT_SECRET` sat in `.env.example` and was only caught by a human reading a diff |
| **Playwright e2e** | The interview flow is **never** exercised end to end in CI; the scoring change in A5 was verified by unit tests and tracing, not by a browser run |
| **axe accessibility** | WCAG AA is a stated requirement (`AGENTS.md` §8) and is currently unverified |
| **Judge0 contract test** | Blocks C1 (risk R12) |

### 4.3 Scope

| Item | Detail |
| --- | --- |
| CI | add secret scan (`gitleaks` or equivalent), Playwright job, axe job |
| Auth | **MFA enrolment UI** (already tracked, still open) |
| Queue | an integration test that scores through a **real Redis** (closes the A5 verification gap) |

### 4.4 Acceptance

- [ ] A deliberately committed fake key **fails CI**
- [ ] The interview e2e runs on every PR
- [ ] Zero critical axe violations on the main student pages
- [ ] The scoring round-trip through Redis is exercised automatically

### 4.5 Tests

The CI jobs are the test. Each must be proven to fail on a deliberately broken input before it is
trusted.

---

## 5. Phase D scoreboard

| Slice | State | Class before → after | Deps |
| --- | --- | --- | --- |
| D1 Admin console | ⚪ | 3 → — | A2, A3 ✅ |
| D2 Officer depth | ⚪ | 1 → — | B4 |
| D3 Roadmap from weaknesses | ⚪ | 2 → — | B4 |
| D4 CI + hardening | ⚪ | 2 → — | A1 ✅ |

**Phase D is 0% complete (0 of 4).**

---

## 6. Recommended order inside this phase

1. **D4's secret scan** — immediately, regardless of phase order. It is cheap and would have caught a
   real problem.
2. **D1** — unblocks a pilot.
3. **D4** remaining jobs.
4. **D2 / D3** — after B4 provides per-question data.

> D4's CI items are the only work in Phases C–E that is justifiable **before** Phase B2/B3, because
> they are cheap, independent, and each closes a defect found during the audit.
