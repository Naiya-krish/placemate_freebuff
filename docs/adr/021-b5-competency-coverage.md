# ADR-021 — HR coverage lives in the plan, STAR is deterministic, the library is never evidence

**Date:** 2026-11-30 · **Status:** Accepted · **Slice:** B5

## Context

Before B5 the HR round was one section (`hr_behavioural`, two generic slots) drawn from a flat
list of HR questions. Two problems followed from that:

1. **Coverage was a promise, not a property.** Both slots could land on "tell me about
   yourself" and "your greatest weakness" — the same theme twice — and the round still looked
   complete. Nothing in the system could *test* that an HR round covered a range of
   competencies.
2. **No HR answer was ever probed for structure.** B3 could probe on substance, but a fluent
   behavioural answer that never says what actually happened reads as substantive and passed
   untouched. "We turned it around and it went really well" is a complete-sounding sentence
   with no Result in it.

B5 has to make both explicit without breaking the invariants Phase B already established:
scores never change, coverage is testable without a model, and the interviewer is grounded in
real evidence.

## Decision

**1. Coverage is plan data, not a model promise.** `build_plan` assigns a **distinct
`competency`** to every HR section, so "an HR round covers ≥ 3 competencies" is a property of
the persisted plan document and is asserted by reading it — no model call, no classifier. A
model cannot quietly re-theme a round because it never chose the themes. This mirrors ADR-011
(the model decides *what* a question is, never *whether* a dimension is examined).

**2. STAR is detected by code, not by the classifier.** `detect_star` / `missing_star` /
`star_trigger` in `services/competencies.py` are pure functions. The probe decision uses them
directly, and inside an HR section with B5 on (`facts.hr_depth`) a STAR trigger **overrides** a
weaker classifier trigger. The reason is the failure mode above: a fluent answer can read as
substantive while containing no outcome. A deterministic check cannot be talked out of that by
good prose.

**3. Result before Action.** When both the Result and the Action are missing, the trigger is
`missing_result`, because "what actually happened in the end?" is the more useful follow-up
than "what did you do?". A missing Result is the single most common gap in a student's
behavioural answer and the most coachable one.

**4. The library is the student's own words, and never interviewer evidence.** `/dashboard/hr`
stores the student's STAR stories in `answer_stories`. Nothing is generated; nothing is offered
to an interviewer. The STAR check there is **advisory** — a draft may be saved incomplete and
the missing parts are *shown*, not hidden — because the library is rehearsal material, and
telling a student "this is incomplete" is more useful than refusing to save it. This is the same
trust boundary as B2's project evidence: student-owned data does not silently become evidence.

**5. Flag `HR_DEPTH_ENABLED`, default off; 404 when off.** Off collapses HR back to one section
with the slots summed (`_collapse_hr`), so the off-state keeps B4's plan shape byte for byte.
The routes are not mounted, so they 404 rather than 403: a disabled feature must not be
enumerable (same rule as B2).

## Consequences

* An HR round's coverage is **verifiable in a unit test** — the plan is read, the competencies
  counted — and cannot regress to two generic questions without a failing test.
* A live HR answer with no Result earns a behavioural "what happened?" probe, not a technical
  one, because the STAR trigger outranks a weaker classifier trigger inside an HR section.
* **Honest limit:** only the `mixed` focus has ≥ 3 HR slots; `project`, `technical` and
  `system_design` spend their slots on technical depth and cover **2** competencies. B5's
  acceptance bar is met by the default focus; the others are not, by design. The report says
  so plainly rather than implying every focus clears three.
* **Honest limit:** STAR detection is a heuristic. The vocabulary was widened after the live
  check found ordinary phrasings ("I split the work", "I traced it") that the first version
  missed — but a story that states its outcome in very unusual words may still be flagged as
  missing a Result. That is exactly why the *library* check is advisory; the *probe* decision
  is not, and a false "missing Result" in a live round would ask a redundant follow-up. Watch
  it; the vocabulary is in one place and cheap to extend.
