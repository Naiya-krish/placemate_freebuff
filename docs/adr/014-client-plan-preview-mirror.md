# ADR-014 — The web app mirrors the focus spec for a pre-interview preview

**Date:** 2026-11-18 · **Status:** Accepted · **Slice:** B1

## Context

The student should see what a focus covers **before** starting, while choosing it in the
new-interview dialog. At that moment no interview exists, so there is no `plan_summary` to read from
the API.

Options:

1. Add an endpoint (`GET /interviews/plan-preview?focus=…`) that builds a plan for a hypothetical
   interview.
2. Duplicate the section table in TypeScript.

## Decision

**Duplicate it, and pin it with a test** (`frontend/src/lib/interview-plan.ts`). A backend test
(`EXPECTED_SPECS` in `tests/test_interview_plan.py`) fails if `FOCUS_SECTIONS` changes without the
client mirror being updated.

The room and the feedback screen **never** use the mirror — they always read `plan_summary` from the
API — so a drift can only affect preview text, never what is actually asked.

## Consequences

**Good**
* No new endpoint, no unauthenticated plan generation, no speculative API surface.
* A drift is caught by CI rather than by a confused student.

**Bad**
* Two places to update when a focus changes. The test makes it loud, but it is still duplication.
* The preview cannot account for per-student variation in the future (e.g. branch-specific plans).

**Revisit when** the plan starts depending on student data. At that point option 1 becomes correct:
the preview must come from the same code path as the real plan.
