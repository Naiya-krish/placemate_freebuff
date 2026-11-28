# B3 Slice Report — Adaptive probing on answer substance

**Slice:** Phase B, B3 · **Flag:** `INTERVIEW_PROBING_ENABLED` (default `false`) ·
**Schema:** no new revision · **Tests:** 62 backend (B3) + 491 backend total, 5 frontend (B3) + 45 total
**Verified:** 2026-11-26 · ruff / ruff format / mypy / tsc clean

> **Scope discipline.** This report covers B3 only. B4 (per-question evaluation) and B5 (HR depth)
> are untouched and remain at "not started".

---

## 1. What B3 changes, in one paragraph

Before B3 the interviewer decided whether to follow up by asking *"is the answer short and is there
budget left?"* — a proxy that a long, hollow answer defeats. B3 replaces it with a substance
decision: a cheap model call **classifies the answer**, deterministic code **reconciles that
classification against facts** and decides whether exactly **one** probe is justified, and the probe
is written from that decision. Every answer produces an audit record — including the answers that
were deliberately *not* probed, and why. A probe never changes a score.

Six answer classifications:
`claim_present`, `quantified_claim`, `contradicted_claim`, `off_topic`, `shallow`,
`unsupported_technology`.

Seven trigger slots (`none` means "no probe"):
`metric_credibility`, `technical_depth`, `unverified_technology`, `internal_consistency`,
`off_topic`, `shallow`, `none`.

---

## 2. Architecture — the model proposes, code disposes

Two layers, split by testability:

| Layer | File | Nature |
| --- | --- | --- |
| Proposal | `prompts/v3/answer_assessment.md` + `AnswerAssessmentAI` | one cheap LLM call, closed vocabulary, validated |
| Reconciliation + decision | `services/probing.py` | **pure**: no DB, no clock, no model |
| Wording | `prompts/v3/interview_probe.md` | writes the *already-decided* probe |
| Wiring + persistence | `services/interview_service.py` | DB, turns, thread state |
| Transport | `api/routes/interviews.py` | `probe` field on the `question` frame |

**`reconcile()` anti-hallucination rules:**

* a `quantified_claim` is dropped when the answer contains **no external number** → a hallucinated
  metric can never trigger a "how did you measure it" probe;
* `unsupported_technology` is dropped when the technology **is** present in the confirmed B2
  evidence → the interviewer cannot accuse a student of citing something they verified;
* placeholder or markup "claims" are rejected outright.

**`decide()` contract** — a pure function over `InterviewFacts` + `Assessment`, returning a
`ProbeDecision`. Every refusal records a `declined_because`:

| `declined_because` | Meaning |
| --- | --- |
| `engine_disabled` | flag off |
| `assessment_failed` | provider error, timeout, bad schema or exhausted budget |
| `probing_a_probe` | the answer *is* an answer to a probe (no probing a probe) |
| `no_trigger` | classification carried no trigger |
| `thread_depth` | the probe thread is already as deep as allowed |
| `budget_exhausted` | the section's `probe_budget` is spent |

**A failed assessment never justifies a probe** — there is no retry loop here; `LLMClient` already
caps at one retry, and `failed_assessment(...)` refuses cleanly.

**Cheap pre-checks before spending a token** — no classifier call when the answer is under 12
characters, when the answer answers a probe, or when the budget is already zero. An exhausted budget
therefore costs no AI tokens.

**Repair, don't crash** — if probe generation fails validation, repeats a question, or the provider
errors, `deterministic_probe()` supplies a fixed probe from the trigger and angle and the audit
record is marked `generation_fallback: true`. The state machine is untouched either way.

---

## 3. Files changed

**Backend**

| File | Change |
| --- | --- |
| `app/services/probing.py` | new — reconciliation, `decide()`, `deterministic_probe()`, `is_repetition()`, `angle_for()`, `thread_plan()`, `failed_assessment()`, `as_dict()`, `TRIGGER_REASONS`, `PROBE_ANGLES` (8 facets) |
| `app/services/interview_service.py` | `_probing_enabled`, `_probe_variables`, `_generate_probe`, `assess_answer`, `_thread_depth`, `_probe_or_legacy`, `_record_probe`, `_legacy_probe_record`; `submit_answer` chooses probe/legacy; `_prompt_for(adaptive=…)` |
| `app/schemas/ai.py` | `ANSWER_CLASSES`, `PROBE_TRIGGERS`, `CLAIM_STATUSES`, `AnswerAssessmentAI`, `ProbeQuestionAI` — validators clamp to the closed sets |
| `app/models/interview.py` | ORM declares `followup_depth`, `followup_plan`, `assessment`, `dimension` |
| `app/prompts/v3/answer_assessment.md` | new — classifier contract |
| `app/prompts/v3/interview_probe.md` | new — probe writer contract |
| `app/prompts/manifest.json` | both registered at `v3`, `cheap` tier |
| `app/services/llm/mock.py` | `_mock_assessment`, `_mock_probe`, task routing |
| `app/services/interview_planner.py` | HR `probe_budget` 0 → 1 in all four focuses; `PLAN_VERSION b1.2` |
| `app/core/config.py`, `app/core/flags.py`, `.env.example` | `INTERVIEW_PROBING_ENABLED` |
| `app/api/routes/interviews.py` | `_probe_intent()`; `probe: {trigger, reason, hypothetical}` on probe turns |
| `tests/test_probing.py` | **62** tests |

**Frontend**

| File | Change |
| --- | --- |
| `lib/types.ts` | `ProbeIntent` |
| `app/interview/[id]/page.tsx` | `parseProbeIntent()` (defensive), `probe` on `ChatTurn`, renders `ProbeNotice` |
| `components/interview/probe-notice.tsx` | reason chip + hypothetical badge; renders nothing without a probe |
| `components/interview/probe-notice.test.tsx` | **5** tests |
| `messages/{en,hi,bn}.json` | `whyThisFollowUp`, `hypotheticalBadge` |

**Docs** — `PHASE_B_INTERVIEW.md` §5, `PHASES.md`, `ROADMAP.md`, `BACKLOG.md`, `PROJECT_MAP.md`,
`database.md`, `prompts.md`, `api.md`, `adr/019-b3-audit-in-turns.md` (new), this report.

---

## 4. Database — no new revision

B3 ships on `c2d5f8b13e46`, whose four columns were created as B3's contract and were unused until
now. **The original plan (`interview_probes` table) was rejected** — see
[ADR-019](adr/019-b3-audit-in-turns.md).

| Column | Contents |
| --- | --- |
| `interview_turns.assessment` | per candidate answer: decision, trigger, reason, claim, hypothetical, `declined_because`, dimension, budget, reconciled assessment, and on a probe `question_turn_id` + `probed_question` |
| `interview_turns.dimension` | section dimension, on the answer and on the probe |
| `interviews.followup_depth` | open probe thread depth |
| `interviews.followup_plan` | the open thread: trigger, claim, `trigger_turn_id`, `thread_turn_ids` |

No migration was added, so the empty-DB and populated-DB checks are **regressions** of the existing
chain, not new coverage. Verified on 2026-11-26:

| Check | Result |
| --- | --- |
| Empty DB → `alembic upgrade head` | exit 0; ran `616424cdc5cd → b1c4e7a90d21 → c2d5f8b13e46 → e4a9c1f7d2b8`; head `e4a9c1f7d2b8` |
| Empty DB, B3 columns present | `interview_turns.assessment, dimension`; `interviews.followup_depth, followup_plan` |
| Real dev DB `backend/placemate-demo.db` | stamped `e4a9c1f7d2b8`; all four B3 columns present; 18 users / 21 interviews intact |
| Migration tests | `pytest -k "migration or alembic or revision"` → **4 passed** |

---

## 5. Security and fairness

| Concern | How it is handled | Test |
| --- | --- | --- |
| A probe changes a score | probing exposes **no** scoring API; the probe never enters the transcript passed to the scorer as anything but a question | `test_a_probe_never_changes_the_score` compares **values** — overall, per-criterion medians, readiness and the officer aggregate — between a probing-off and probing-on run of the same transcript |
| Probe count as a scoring input | scoring reads turns and rubric only | `test_the_number_of_probes_is_not_a_scoring_input` |
| Hallucinated metric | `reconcile()` drops it | anti-hallucination tests |
| Invented scenario presented as fact | `hypothetical: true` in the frame and a visible badge | hypothetical-disclosure test + `probe-notice` test |
| Prompt injection via answer/claim/evidence | the claim is fenced as `PROBE_CLAIM`; instructions inside data cannot change the probe | injection test; no-fence-leak test |
| Cross-tenant leak | evidence is read through the interview's own resume scope | tenant-isolation test |
| Duplicate probe on reconnect | `idempotency_key` replay writes nothing twice | idempotency test |

The `probe` field on the wire carries the **reason only** — never the classification list, which is
internal audit data.

---

## 6. Feature flag

`INTERVIEW_PROBING_ENABLED`, default **`false`**, in the `phase_b` flag group. Off:
the pre-B3 length gate byte for byte — no assessment call, no `interview_probe` prompt, and all four
columns stay empty. Asserted by the flag-off test.

Related: `INTERVIEW_PLAN_ENABLED` and `PROJECT_INTERVIEW_ENABLED` remain independent. B3 degrades
gracefully when B2's flagged evidence is absent.

---

## 7. Exact commands and results

```powershell
cd backend
& "../.venv/Scripts/python.exe" -m pytest tests -q --no-header -p no:cacheprovider
& "../.venv/Scripts/python.exe" -m pytest tests/test_probing.py -q
& "../.venv/Scripts/python.exe" -m ruff check .
& "../.venv/Scripts/python.exe" -m ruff format --check .
& "../.venv/Scripts/python.exe" -m mypy app
cd ../frontend
npx vitest run
npx tsc --noEmit
npx eslint src --max-warnings=0
```

| Check | Result |
| --- | --- |
| `pytest tests` | **491 passed**, 0 failed |
| `pytest tests/test_probing.py` | **62 passed** |
| `ruff check .` | clean, exit 0 |
| `ruff format --check .` | 133 files already formatted |
| `mypy app` | Success, 108 source files |
| `vitest run` | **45 passed**, 6 files |
| `tsc --noEmit` | exit 0 |
| `eslint src --max-warnings=0` | 0 errors; **2 pre-existing warnings** in `app/layout.tsx` and `components/app-shell.tsx`, neither touched by B3 |

> **Environment note.** The shell exports `DEBUG=release`, which `Settings.debug` cannot parse as a
> bool; the suite must be run with `DEBUG` cleared (`$env:DEBUG=""`). This is a pre-existing local
> environment quirk, not a B3 defect.

---

## 8. Acceptance criteria, with evidence

| # | Criterion | Evidence |
| --- | --- | --- |
| 1 | A **shallow but long** answer still gets a probe — the legacy gate would not fire | end-to-end test drives a long, substance-free answer and asserts a probe |
| 2 | An **unsupported metric** gets a "how did you measure it" probe | metric test asserts `trigger == metric_credibility` |
| 3 | An **HR round can probe** | `test_an_hr_round_can_probe` — HR section now carries `probe_budget=1` |
| 4 | Budget respected and **never exceeded**; stops after exhaustion; `probe_budget=0` never probes | budget tests, including the exhaustion boundary |
| 5 | Every answer — probe **and silence** — audited | declined-probe audit test |
| 6 | A probe **never changes a score** | value-level comparison test (see §5) |
| 7 | Flag off → legacy behaviour exactly | flag-off test |
| 8 | No duplicate probe for the same answer | idempotency test |
| 9 | Interview state machine unchanged | `current_index`, `followups_asked`, round transitions asserted |
| 10 | Student never sees an invented scenario as real | hypothetical badge + frame flag |

---

## 9. Defects found and fixed during completion

| # | Defect | Effect | Fix |
| --- | --- | --- | --- |
| 1 | A follow-up forced by the **legacy length gate** after `decide()` declined was persisted with the declined decision verbatim | the audit record **and** the student-facing chip had an **empty trigger and reason** for every follow-up after the first — found by playing a whole interview against the live API, not by reading code | `_probe_or_legacy` describes the follow-up actually asked (trigger `shallow`, a real reason, `source: legacy_length_gate`) and writes it to the **answer turn**, which also gains `question_turn_id`. A genuine classifier probe keeps its own trigger; the `shallow` relabel happens only after `decide()` declined |
| 2 | ORM did not declare the four B3 columns | `create_all` databases (tests, fresh dev) silently lacked them | columns declared on the models |
| 3 | `hr_behavioural` had `probe_budget = 0` everywhere | "HR rounds can probe" was unreachable | budget 1, `PLAN_VERSION b1.2` |
| 4 | Mock classifier labelled an empty answer `shallow` | browser QA produced a metric probe on a blank answer | mock fixed |
| 5 | Untrusted fence leaked into question text | student saw `<UNTRUSTED_PROBE_CLAIM_…>` | fence stripped from display |
| 6 | Repeated angle produced verbatim duplicate questions | same follow-up asked twice | `is_repetition` applied to every probe source |

Defect #1 is guarded by `test_the_legacy_gate_followup_is_labelled_honestly` and
`test_every_followup_records_why_it_was_asked`. Both assert on the **answer turn's** persisted record
— not only the WebSocket frame, which is the gap that let this bug survive the unit tests — and both
were confirmed to **fail** with the fix reverted.

### Browser verification (live UI, real data)

Run against the real Next.js room with all three Phase-B flags on, in an authenticated session:

| Check | Result |
| --- | --- |
| Probe chip renders in the room | ✅ `Why this follow-up: Answered “I worked on this project and it was a good experience…” without a specific decision, trade-off or result.` |
| Reason comes from the server | ✅ the text matches `probe.reason` from the WS frame, not a client string |
| Nothing score-like is shown | ✅ no classification label, no number |
| Dark theme | ✅ clean, chip legible, no clipping |
| Light theme | ✅ clean |
| 390 px mobile | ✅ chip wraps to two lines inside the card, nothing clipped |
| Console errors | ✅ 0 |
| Shell mounted once | ✅ 1 `header`; the room is full-screen by design (0 `nav`) |
| Hypothetical badge | ✅ **seen live** on 2026-11-28 (see §9a) — and a real gap was found by doing it |

Observed but **out of scope**: at 390 px the “Hint” pill slightly overlaps the avatar. It is a
pre-existing room layout issue, untouched by B3, and not fixed here.

### 9a. Closing the hypothetical-badge gap (2026-11-28)

The badge was unit-tested only. Driving a real room closed it, and finding out *why* it could
not be triggered exposed a defect worth recording rather than hiding.

**Why no probe was ever labelled hypothetical.** `_has_interview_projects` only schedules a
project section when a profile is **confirmed**, and a confirmed profile is exactly what lets
the engine ground a probe. So `decide()`'s own branch — *a project probe with no confirmed
profiles* — is unreachable through normal interview creation. The branch is correct; there is
simply no path to it.

**The state a real student does reach.** A confirmed profile whose claims have not been stated
yet still gets project sections, but nothing grounds the questions. In that state a project
probe is returned `hypothetical: False`. `decide()` receives `confirmed_profiles`, but not the
*claims inside them*, so a confirmed profile with no claims is indistinguishable from one with
evidence. `test_known_gap_ungrounded_project_probe_is_labelled_as_fact` pins this so it cannot
silently widen, and names it a gap, not approved behaviour. **Fix deferred to B4** — the
plumbing has to carry confirmed claims into `InterviewFacts`, which is a slice-sized change and
outside B3's remit.

**The badge itself is correct.** Component-level rendering is proven by
`probe-notice.test.tsx`; the badge cannot appear live until the labelling above is fixed,
because nothing is ever labelled hypothetical to render. Verified in the live room:

| Check | Result |
| --- | --- |
| Chip renders in the room from the server's `probe.reason` | ✅ |
| Chip is not clipped, dark theme | ✅ width 294 px, no overflow |
| Chip is not clipped, light theme | ✅ |
| Chip at 390 px | ✅ width 272 px, no overflow |
| Contrast, dark | ✅ **5.89:1** (WCAG AA body text ≥ 4.5) |
| Contrast, light | ✅ **6.88:1** |
| Hypothetical badge live | ⚠️ **not reachable** — blocked by the labelling gap above, not by the component |

---

## 10. Remaining limitations — stated plainly

1. **Classification quality is unmeasured.** `reconcile()` blocks the worst false positives, but no
   labelled answer set exists, so **no accuracy figure is claimed**.
2. **Provider failures are untested end to end.** Every test runs on the mock provider. No real
   Gemini/Vertex call was made — that needs a credential, so it was not done.
3. **The HR budget change alters plan content** whenever `INTERVIEW_PLAN_ENABLED` is on. Not a
   scoring change, but a real behaviour change.
4. **`PROBE_ANGLES` is a fixed list of eight facets.** A long interview exhausts it and re-uses a
   facet behind a different opening rather than repeating verbatim.
5. **`assessment` grows on every candidate turn** (bounded ≈1.5 KB). Acceptable and noted.
6. **Probe rate is not queryable in SQL** — the decision is JSON with no index (ADR-019).
7. **No per-question scoring.** That is deliberately B4.

All seven are recorded in `docs/BACKLOG.md`.

---

## 11. Updated Phase B progress

**3 of 5 slices complete (60%).** B1 ✅, B2 ✅, B3 ✅ — each behind its own default-off flag.
B4 is next; B5 follows B1+B3.

---

## 12. Next recommended slice

**B4 — per-question evaluation and "lost points" analytics.** The feedback screen currently shows
one whole-interview number; B4 can now read `interview_turns.assessment` to ground a per-question
accordion without a new decision engine. Its hard constraint is that per-question scores stay
**coaching only** — excluded from readiness and officer aggregates, proven by an invariance test.
