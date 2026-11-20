# ADR-012 — Probe budget is charged per section, not per interview

**Date:** 2026-11-18 · **Status:** Accepted · **Slice:** B1

## Context

Before B1, follow-up questions were capped by a single per-interview counter
(`MAX_FOLLOWUPS = 2`), and only in the project round, and only when the answer was under 150
words. Two consequences followed:

* A student could be probed twice on the first project and never again — even if the third
  project was the most interesting thing on their resume.
* Section-level budgeting was impossible because the plan did not exist yet.

## Decision

Each plan section declares a `probe_budget`. The budget is checked against **that section's** value,
and probes already spent in the round are deducted by counting `is_followup` interviewer turns for
the current round (see `_probe_budget_left` in `interview_service.py`).

With no plan (flag off), the legacy `MAX_FOLLOWUPS` behaviour is unchanged.

## Consequences

**Good**
* Total interview length stays bounded, but the bound is explicit and per-section rather than
  global and arbitrary.
* A probe cannot leak into a later section, so "why did you ask that?" always has a local answer.

**Bad**
* Budget bookkeeping is now stateful across turns. It is computed from the turns table rather than
  from a counter, which is slower but impossible to desynchronise.

**Neutral**
* Tuning *how many* probes a section gets is a content decision in `interview_planner.py`.
