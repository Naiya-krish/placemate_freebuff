# PHASES.md — Master progress dashboard

> **What this file is:** the one-screen answer to *"how much is done, and how much is left?"*
> **Companions:** one detailed file per phase in [`docs/phases/`](docs/phases/) ·
> [`docs/AUDIT_REPORT.md`](docs/AUDIT_REPORT.md) · [`docs/ROADMAP.md`](docs/ROADMAP.md) ·
> [`docs/RISKS.md`](docs/RISKS.md) · [`docs/FIRST_SLICE.md`](docs/FIRST_SLICE.md)
> **Authority:** `AGENTS.md` (unchanged; `CLAUDE.md` identical by test).
>
> **Last verified:** 2026-11-26 · HEAD `993850f` + uncommitted B3 slice · working tree dirty (B3)
> **Tests:** 491 backend · 45 frontend · ruff, ruff format, mypy, eslint, tsc clean

---

## 1. The whole picture

| Phase | Slices done | Progress | State |
| --- | --- | --- | --- |
| **0 — Foundations** | 6 / 6 | ██████████ **100%** | ✅ Complete |
| **1 — Core product** | 6 / 6 | ██████████ **100%** | ✅ Complete |
| **2 — Practice & governance** | 8 / 8 | ██████████ **100%** | ✅ Complete behind flags |
| **A — Stabilization** | 5 / 5 | ██████████ **100%** | ✅ Complete |
| **B — Interview (differentiator)** | 3 / 5 | ██████░░░░ **60%** | 🟡 In progress |
| **C — Breadth** | 0 / 5 | ░░░░░░░░░░ **0%** | ⚪ Not started |
| **D — Analytics, admin, hardening** | 0 / 4 | ░░░░░░░░░░ **0%** | ⚪ Not started |
| **E — Collaboration** | 0 / 2 | ░░░░░░░░░░ **0%** | ⚪ Not started |
| **TOTAL** | **28 / 41 slices** | ███████░░░ **68%** | 🟡 |

**28 of 41 slices are complete. 13 remain.** Two of the remaining slices are in Phase B and directly
serve the product's differentiator.

---

## 2. Done — what actually works today

### ✅ Foundations (detail: [PHASE_0](docs/phases/PHASE_0_FOUNDATIONS.md))

- [x] Repo layout, Next.js + FastAPI + Postgres/pgvector + Redis, Docker, Makefile
- [x] `AGENTS.md` authority; `CLAUDE.md` identical (now enforced by test)
- [x] Typed both sides: mypy strict, TypeScript strict
- [x] `make dev`, `make test`, `make lint`, `make production-check`
- [x] Security rails from day one (uploads, secrets, CORS, headers, PII-redacted logs)
- [x] Mock-first: every external service has a working mock, no paid keys needed

### ✅ Core product (detail: [PHASE_1](docs/phases/PHASE_1_CORE_PRODUCT.md))

- [x] Auth: JWT + rotating refresh, scrypt, Origin checks
- [x] Tenant isolation in the **data layer** (cross-tenant → 404) + RBAC
- [x] Resume: validated upload, extract, structured parse, scoring, evidence-guarded suggestions
- [x] Interview lifecycle: 3 rounds over WebSocket, hints, reconnect, idempotent answers
- [x] Scoring integrity: 3-sample median, verbatim evidence, server-recomputed total, version stamps
- [x] Readiness v2 (versioned formula) + cost ledger with budget
- [x] Student dashboard, officer aggregates with suppression, admin console (partial UI)

### ✅ Practice & governance (detail: [PHASE_2](docs/phases/PHASE_2_PRACTICE_GOVERNANCE.md))

- [x] Branch tracks + bridge resume
- [x] Deterministic roadmap planner
- [x] **Blind** mentor review, human and AI scores in separate fields
- [x] Peer rounds that never feed readiness
- [x] Timed aptitude, coding (isolated), group discussion
- [x] Voice behind STT/TTS interfaces (mock verified; live adapters untested)
- [x] Integrity signals: **metadata only**, never clipboard/keystrokes/capture
- [x] Consent ledger, export, deletion, retention, age gate
- [x] Content gate + calibration gate, i18n en/hi/bn, PWA

### ✅ Stabilization (detail: [PHASE_A](docs/phases/PHASE_A_STABILIZATION.md))

- [x] **A1** Committed + tagged `pre-audit-baseline`; real-looking `JWT_SECRET` removed from `.env.example`
- [x] **A2** `docs/design.md`, `docs/adr/` (011–017), `PLANNING.md` corrected
- [x] **A3** One flag source; `STUDY_ENABLED` now gates the L6 pilot endpoints; 2 hidden switches exposed
- [x] **A4** One nav list for sidebar, mobile bar and ⌘K
- [x] **A5** Scoring queued by default; feedback page polls; sync is an explicit fallback

### 🟡 Phase B — started (detail: [PHASE_B](docs/phases/PHASE_B_INTERVIEW.md))

- [x] **B1** Interview plan: 4 focuses, 15 dimensions, ordered sections, per-section probe budget,
      persisted plan, web focus selector + preview + room chip — **behind `INTERVIEW_PLAN_ENABLED`, off by default**
- [x] **B2** Structured project evidence: `project_profiles` table, deterministic claim extraction,
      student confirmation, `/dashboard/projects`, project-scoped prompt `v3/project_probe` —
      **behind `PROJECT_INTERVIEW_ENABLED`, off by default**
- [x] **B3** Adaptive probing on answer substance: six-class answer classifier, deterministic decision
      engine, per-section probe budget honoured in every round (HR included), audit record for probes
      **and** declines, hypothetical scenarios labelled for the student —
      **behind `INTERVIEW_PROBING_ENABLED`, off by default**

---

## 3. Remaining — every open slice

| # | Slice | Phase | Priority | Status today | Depends on | Size |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | ~~**B4 Per-question evaluation**~~ ✅ delivered | B | P1 | **class 5 → 1 behind flag** | B3 ✅ | M |
| 2 | B5 HR / behavioural depth | B | P4 | class 2 | B1 ✅, B3 ✅ | S |
| 3 | C1 Coding & DSA platform | C | P2 | class 2 — 🔴 **blocked** (Judge0 unverified) | Phase A ✅ | L |
| 4 | C2 Core CS learning | C | P2 | class 3 | C1 | M |
| 5 | C3 Aptitude topic practice | C | P3 | class 2 | — | S |
| 6 | C4 Company / JD preparation | C | P5 | class **6 missing** | B1 ✅, B2 ✅ | M |
| 7 | C5 Placement simulation | C | P6 | class **6 missing** | C1, C3, C4 | L |
| 8 | D1 Admin console completion | D | **P1** | class 3 | Phase A ✅ | M |
| 9 | D2 Officer analytics depth | D | P1 | class 1→2 | B4 | M |
| 10 | D3 Roadmap from weaknesses | D | P8 | class 2 | B4 | S |
| 11 | D4 CI hardening + MFA | D | **P0/P1** | class 2 | Phase A ✅ | M |
| 12 | E1 Richer peer practice | E | P7 | class 1→2 | B4 | M |
| 13 | E2 Live mentor sessions | E | P7 | class 1→2 | D2 | M |

**Legend:** class 1 verified · 2 needs improvement · 3 partial · 4 mocked · 5 documented only ·
6 missing · 🔴 blocked

---

## 4. The critical path

```
        ┌──────────────────────────────────────────────┐
        │  Phase B — the differentiator                │
        │  B1 ✅ ──► B2 ✅ ──► B3 ✅ ──► B4 ✅ ──► B5   │
        │                      │      ├──► D2, D3, E1  │
        │                      └──► B5                │
        └──────────────────────────────────────────────┘
                 ▲
                 │  (B3 landed on 2026-11-26 — "adaptive" is now true behind the flag)
                 │
   Phase C and E must NOT start before B4, unless explicitly re-prioritised.
```

**Why B5 next:** B4 turned the single number into per-answer coaching, so the differentiator
now works in technical rounds. The HR round is the last weak one: it has two generic questions
and no competency coverage. B5 closes Phase B with competency-based HR depth and STAR probing on
top of B3.

---

## 5. What is not a slice but still outstanding

| Item | Why it is not planned as a slice | Where tracked |
| --- | --- | --- |
| **Real question-bank content** | Staffing, not engineering | `RISKS.md` R14 |
| **Mentor recruitment & calibration** | Human work (launch pack §ALPHA) | `docs/calibration` |
| **Live Google STT/TTS verification** | Needs a real credential → **stop-and-ask** | `RISKS.md` R12 |
| **ARQ round-trip against real Redis** | Infrastructure; deferred to D4 | `STABILIZATION_REPORT.md` |
| **Resume Studio editor / versions / export** | Valuable but orthogonal to the differentiator | `docs/BACKLOG.md` |

---

## 6. Open risks, by severity

| Risk | Severity | Closes with |
| --- | --- | --- |
| **R3 — "adaptive" is over-claimed in copy** | ~~High~~ **Closed** | ✅ **B3** (2026-11-26) — the word is now true behind `INTERVIEW_PROBING_ENABLED` |
| R12 — Judge0 / live voice untested | Medium | C1 / D4 |
| R14 — content depth is seed data | Medium | Staffing |
| R9 — per-question scores must not leak into readiness | High *(not yet live)* | B4, with invariance tests |
| R1 — uncommitted P0 fixes | ~~High~~ | ✅ **Closed (A1)** |
| R16 — bus factor / no commits | ~~High~~ | ✅ **Closed (A1)** |

**The only High risk left is R3**, and it cannot be closed by documentation.

---

## 7. Verification snapshot

| Check | Result |
| --- | --- |
| `pytest -q` | **491 passed** (re-run 2026-11-26 for B3) |
| `pytest tests/test_probing.py` | **62 passed** (B3) |
| `npm run test -- --run` | **45 passed** (6 files) |
| `ruff check` / `ruff format --check` | clean (133 files already formatted) |
| `mypy app` | clean (108 source files) |
| `npm run typecheck` / `lint` | clean (2 pre-existing warnings in untouched files) |
| `npm run build` | see slice report — run separately |
| Migrations | 5, head `e4a9c1f7d2b8`, verified on empty **and** populated DB **and** the real dev DB; B3 adds **no** revision |
| Feature flags | 23 declared, all default-off except `SIGNUP_ENABLED`, `OCR_FALLBACK_ENABLED`, `CONTENT_GATE_ENABLED` |
| ADRs | 011–019 |

**Not verified anywhere yet:** Playwright e2e, secret scan, axe accessibility, Judge0 execution, live
voice. All four are Phase D/C work and are recorded as risks, not silently assumed.

---

## 8. How to use this file

* **Asking "are we nearly done?"** → §1. 68% of slices; the remaining 32% is mostly the differentiator
  depth and breadth, not plumbing.
* **Asking "what do I build next?"** → §3 row 1: **B4**.
* **Asking "what is blocked and why?"** → C1 (Judge0), and anything depending on B4.
* **Asking "is anything broken?"** → §6. No High risk is open.

**Update this file when a slice lands.** §1 percentages, §3 remove the row, §7 refresh the numbers.
If this file and the code disagree, the code wins and this file is the bug.
