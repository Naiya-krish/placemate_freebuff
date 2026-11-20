# PlaceMate — Phase documentation

One file per phase, each holding **every detail** of that phase: what it is for, what shipped, the
exact files, the flags, the tests, the acceptance criteria, the defects found, and what remains.

| Phase | File | State | Progress |
| --- | --- | --- | --- |
| **Phase 0** — Foundations | [`PHASE_0_FOUNDATIONS.md`](PHASE_0_FOUNDATIONS.md) | ✅ Complete | 100% |
| **Phase 1** — Core product | [`PHASE_1_CORE_PRODUCT.md`](PHASE_1_CORE_PRODUCT.md) | ✅ Complete | 100% |
| **Phase 2** — Practice & governance | [`PHASE_2_PRACTICE_GOVERNANCE.md`](PHASE_2_PRACTICE_GOVERNANCE.md) | ✅ Complete behind flags | 100% |
| **Phase A** — Stabilization | [`PHASE_A_STABILIZATION.md`](PHASE_A_STABILIZATION.md) | ✅ Complete | 5/5 slices |
| **Phase B** — The differentiator | [`PHASE_B_INTERVIEW.md`](PHASE_B_INTERVIEW.md) | 🟡 Started | 1/5 slices |
| **Phase C** — Breadth of preparation | [`PHASE_C_BREADTH.md`](PHASE_C_BREADTH.md) | ⚪ Not started | 0/5 slices |
| **Phase D** — Analytics, admin, hardening | [`PHASE_D_ANALYTICS_ADMIN.md`](PHASE_D_ANALYTICS_ADMIN.md) | ⚪ Not started | 0/4 slices |
| **Phase E** — Peer & mentor collaboration | [`PHASE_E_COLLABORATION.md`](PHASE_E_COLLABORATION.md) | ⚪ Not started | 0/2 slices |

**Legend:** ✅ complete · 🟡 in progress · ⚪ not started · 🔴 blocked · ❌ broken

> The master view — including the current **done vs remaining** tally in one screen — is
> [`../../PHASES.md`](../../PHASES.md).

## How these files are kept true

* A phase file is written **when the phase starts** (as a plan) and **updated when a slice lands**
  (as a record). The "What remains" section is never deleted — an unfinished phase keeps its
  checkboxes.
* Status here must match `docs/ROADMAP.md` and `docs/BACKLOG.md`. If they disagree, the code is the
  tie-breaker and the docs are the bug.
* Every claim of "done" names a test. A phase cannot be ✅ without one.

## Repository state at the time of writing

| | |
| --- | --- |
| HEAD | `507b82c` (docs: stabilization report) |
| Tag | `pre-audit-baseline` |
| Working tree | clean |
| Backend tests | **359 passed** across 15 files |
| Frontend tests | **27 passed** across 4 files |
| Migrations | 3 (head `b1c4e7a90d21`) |
| Feature flags | 21 in `FLAG_DEFAULTS` |
| ADRs | 011–017 in `docs/adr/` |
| Pages | 22 |
| Route modules | 16 |
