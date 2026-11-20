# PlaceMate — Risk Register

> **Date:** 2026-11-18 · **Companion to:** [`AUDIT_REPORT.md`](AUDIT_REPORT.md) ·
> [`ROADMAP.md`](ROADMAP.md) · [`FIRST_SLICE.md`](FIRST_SLICE.md)
> **Scoring:** Likelihood × Impact, each Low/Medium/High. **Residual** = risk after the stated
> mitigation is applied.

---

## 1. Live risks — act now

### R1 — Uncommitted P0 security fixes
| | |
| --- | --- |
| **Severity** | **High** |
| **Likelihood** | Medium (one accidental `git clean`, `git checkout .`, or disk loss) |
| **Impact** | High — reintroduces two real authorization defects |
| **Where** | working tree; `services/mentors.py`, `services/analytics.py` |
| **Detail** | 57 modified + 13 untracked files, **0 commits and 0 tags** since `171580f`. The mentor-authz fix (an unassigned mentor could read a queued review) and the officer-consent read fix exist **only on this disk**. Everything built in slice B1 and the Bengali repair are in the same state. |
| **Mitigation** | **Slice A1** — commit and tag `pre-audit-baseline` |
| **Residual** | **Low** |
| **Owner action** | Approve the commit. It is the cheapest risk reduction available. |

### R2 — `CLAUDE.md` drifted from `AGENTS.md`
| | |
| --- | --- |
| **Severity** | High → **resolved** |
| **Detail** | `CLAUDE.md` was 9,304 B against `AGENTS.md` 13,913 B, missing §15 (the entire product vision and P0–P8 priorities). An agent reading only `CLAUDE.md` had no knowledge of the differentiator. |
| **Mitigation** | **Done** — copied and now byte-identical; `tests/test_docs_integrity.py` fails if they diverge |
| **Residual** | **Low** |

### R3 — Product copy over-claims adaptivity
| | |
| --- | --- |
| **Severity** | **High (trust)** |
| **Likelihood** | High if marketing or a demo script is written from `AGENTS.md` §15 rather than from code |
| **Impact** | High — a student who is told the interviewer "investigates unsupported claims" and then gets two fixed questions has been misled |
| **Where** | `interview_service.submit_answer`; any landing-page or pitch copy |
| **Detail** | Follow-ups are now section-budgeted (B1) but **still not substance-aware**. There is no claim detection, no contradiction check, no metric probing. |
| **Mitigation** | Keep copy factual until **B3** lands: "a structured three-round mock interview with rubric-based feedback". Add a release-checklist item forbidding "adaptive" in copy before B3. |
| **Residual** | Medium → Low after B3 |

---

## 2. Security and privacy risks

### R4 — Admin cannot approve content from the UI
| | |
| --- | --- |
| **Severity** | Medium |
| **Likelihood** | High during a pilot (someone will need to approve questions) |
| **Impact** | Medium — the API can approve (`routes/admin.py`), but the page covers only colleges, questions, rubrics. Content gate, settings, review queues, calibration sets and anchors have **no UI**. |
| **Failure mode** | An operator uses a raw API call or a database edit, bypassing the audit trail. |
| **Mitigation** | **Slice D1** (tabs on the existing `/admin`) |
| **Residual** | Low |

### R5 — Scoring runs synchronously in the WebSocket path
| | |
| --- | --- |
| **Severity** | Medium |
| **Impact** | Medium — an LLM slowdown holds the socket, risks a timeout, and loses the student's wait state |
| **Where** | `interview_service.finish_interview` |
| **Mitigation** | **Slice A5** — ARQ queue is the default, sync is an explicit config choice |
| **Residual** | Low |

### R6 — Two flag sources; one flag does nothing
| | |
| --- | --- |
| **Severity** | Medium |
| **Impact** | Medium — a kill switch that silently does nothing creates false confidence in a rollback |
| **Where** | `core/config.py` (`feature_flags` dict vs per-flag booleans); `STUDY_ENABLED` read by no route |
| **Mitigation** | **Slice A3** — single source + a static test that every flag is referenced |
| **Residual** | Low |

### R7 — Prompt injection via resume, JD or answer text
| | |
| --- | --- |
| **Severity** | High (if it regressed) · **Current:** controlled |
| **Detail** | Untrusted text is fenced (`fence_untrusted`), injection heuristics run, outputs are schema-validated, and **rubric weights are recomputed server-side** so a model cannot inflate a score. Project evidence (B2/B3) will add **new** untrusted surfaces. |
| **Mitigation** | Keep fencing for every new block; never pass project claims as instructions; add an injection regression test per new prompt |
| **Residual** | Low, **but must be re-verified for B2 and B3** |

### R8 — Tenant isolation regressions on new tables
| | |
| --- | --- |
| **Severity** | High (if it regressed) · **Current:** controlled |
| **Detail** | Every model carries `college_id` and `TenantRepository` filters. `tests/security/test_route_authz.py` enumerates routes so new ones are covered automatically. **New tables in B2/B3/C4 must carry `college_id`.** |
| **Mitigation** | A migration checklist item: every new table has `college_id` + an FK + an index |
| **Residual** | Low with the checklist |

### R9 — Per-question scores leaking into readiness or officer analytics
| | |
| --- | --- |
| **Severity** | High (fairness/policy) — **not yet live** |
| **Detail** | `AGENTS.md` §7 forbids peer scores and coaching detail from feeding readiness or college analytics. B4 introduces per-question scores, which are exactly the kind of data that tempts aggregation. |
| **Mitigation** | B4 ships with explicit **readiness-invariance** and **aggregate-invariance** tests, not comments |
| **Residual** | Low once tested |

### R10 — Integrity signals drifting beyond metadata
| | |
| --- | --- |
| **Severity** | High (legal/privacy) · **Current:** correctly conservative |
| **Detail** | Today only tab-hidden counts and paste **lengths** are recorded — no clipboard text, no keystrokes, no capture. A future "improvement" could quietly cross that line. |
| **Mitigation** | Keep `AGENTS.md` §14 as a hard rule; add a test asserting the signal schema has no content fields |
| **Residual** | Low |

---

## 3. Product and delivery risks

### R11 — Documentation drifting ahead of code (already happened once)
| | |
| --- | --- |
| **Severity** | Medium |
| **Evidence** | `CLAUDE.md` lost §15; `SETUP.md` listed 14 of 19 flags; `PLANNING.md` still shows B1 as "pending approval"; `AGENTS.md` points at a `docs/design.md` that does not exist. |
| **Impact** | An agent or engineer works from false premises — the most expensive kind of bug, because it is silent. |
| **Mitigation** | `test_docs_integrity.py` (CLAUDE parity + referenced-path existence); update docs **in the same slice** as the behaviour |
| **Residual** | Low |

### R12 — Judge0 and live voice untested
| | |
| --- | --- |
| **Severity** | Medium |
| **Detail** | The coding sandbox is correctly isolated (never in the API process), but the Judge0 path has **never run in CI**, and the Google STT/TTS adapters have never run against a live project. |
| **Failure mode** | C1 (coding) and voice ship broken and are discovered by a student. |
| **Mitigation** | A Docker-gated provider contract test before C1; a documented live-verification step (which will need a real credential — a **stop-and-ask** event per `AGENTS.md` §13) |
| **Residual** | Medium until verified |

### R13 — Plan preview mirrored in TypeScript
| | |
| --- | --- |
| **Severity** | Low |
| **Detail** | `frontend/src/lib/interview-plan.ts` duplicates the server's `FOCUS_SECTIONS` so a student can preview a plan before an interview exists. |
| **Mitigation** | Pinned by `EXPECTED_SPECS` in `tests/test_interview_plan.py` — a server change without a client change fails the suite. Logged in `BACKLOG.md`. The cleaner fix is exporting one spec from the server. |
| **Residual** | Low |

### R14 — Content depth is seed data
| | |
| --- | --- |
| **Severity** | Medium |
| **Detail** | Question bank, aptitude items, roadmap skills, CS resources and coding problems are largely placeholder/demo content. Production gates them behind `reviewed`, which is correct — but a pilot will hit the wall quickly. |
| **Mitigation** | Treat content production as a first-class workstream, not an afterthought; D1 (admin approval UI) unblocks the review loop |
| **Residual** | Medium — **this is a staffing task, not an engineering one** |

### R15 — Question repetition and variety at scale
| | |
| --- | --- |
| **Severity** | Low |
| **Detail** | The mock provider is deterministic and now de-duplicates, but a **real** model with a small bank will still feel repetitive. B1 improves structure; B2/B3 improve specificity. |
| **Mitigation** | Bank size targets per focus and role; measure repeat rate across a cohort |
| **Residual** | Low |

### R16 — Single-developer bus factor, uncommitted work
| | |
| --- | --- |
| **Severity** | High (process) |
| **Detail** | Compounding R1: no commits, no tags, no CI run on the current tree. Evidence of correctness is a terminal session, not a pipeline. |
| **Mitigation** | A1 immediately; then commit-per-slice; ensure CI runs on every push |
| **Residual** | Low after A1 |

---

## 4. Risk summary

| ID | Risk | Severity | Residual | Slice |
| --- | --- | --- |
| R1 | Uncommitted P0 security fixes | **High** | Low | A1 |
| R2 | CLAUDE.md drift | High | Low ✅ | A2 *done* |
| R3 | Over-claiming adaptivity | **High** | Medium | B3 |
| R4 | Admin content approval blocked | Medium | Low | D1 |
| R5 | Sync scoring on the WS path | Medium | Low | A5 |
| R6 | Two flag sources | Medium | Low | A3 |
| R7 | Prompt injection | High | Low | per-prompt tests |
| R8 | Tenant isolation on new tables | High | Low | migration checklist |
| R9 | Per-question scores leaking | High | Low | B4 |
| R10 | Integrity signals expanding | High | Low | test |
| R11 | Docs ahead of code | Medium | Low | test_docs_integrity |
| R12 | Judge0 / voice untested | Medium | Medium | C1 |
| R13 | TS plan mirror | Low | Low | pinned |
| R14 | Seed content depth | Medium | Medium | staffing |
| R15 | Question repetition | Low | Low | content |
| R16 | Bus factor / no commits | **High** | Low | A1 |

**The two "High" risks that are live today are R1 (uncommitted fixes) and R3 (over-claiming
adaptivity).** R1 is closed by a commit. R3 is closed by B3 — or, until then, by honest copy.

---

## 5. Explicitly NOT risks (verified, so nobody "fixes" them)

| Thing | Why it is correct as-is |
| --- | --- |
| Code execution never in the API process | Judge0 is a separate service. **Do not** add an in-process sandbox for convenience. |
| Integrity signals are metadata only | Required by `AGENTS.md` §14. Adding clipboard or keystroke capture would be a policy violation, not an improvement. |
| Peer scores excluded from readiness | `counts_toward_readiness=False` is deliberate. |
| Officer sees aggregates only | Consent-ledger gated by design. |
| Flag defaults are `false` | Every non-MVP feature is off until its slice passes. Do not flip defaults to make a demo easier. |
| Rubric weights recomputed server-side | The model must never decide its own weighting. |
| `min(participants, MIN_GROUP_SIZE)` suppression | Prevents re-identification in small cohorts. |
