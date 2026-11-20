# ADR-011 — The interview plan is deterministic code, not a model call

**Date:** 2026-11-18 · **Status:** Accepted · **Slice:** B1

## Context

`AGENTS.md` §15 requires a technical interview that examines architecture, trade-offs, database and
API design, security, debugging, performance, scalability and system design — and it calls this the
signature feature.

Before B1, question selection was: retrieve N bank rows by topic and ask them. Nothing decided
*whether* a given dimension was examined at all. Coverage was a by-product of retrieval luck.

There were two ways to add structure:

1. Ask the model to produce an interview plan, then follow it.
2. Compute the plan in code from a fixed table of section specifications.

## Decision

**The plan is computed in code** (`backend/app/services/interview_planner.py`). A focus
(`mixed` / `project` / `technical` / `system_design`) maps to an ordered list of sections, each
declaring its round, dimension, target depth, question slots and probe budget.

The model still decides **what** each question is. It never decides **whether** a dimension is
tested.

## Consequences

**Good**
* Coverage is testable without a model, so "a SWE interview covers ≥ 4 dimensions" is an assertion,
  not a hope.
* A resumed interview produces the same plan, because the plan is a pure function of its inputs.
* The plan can be shown to a student *before* they start.
* No tokens are spent deciding the plan.

**Bad**
* Adding a new focus means editing code and redeploying, not changing a prompt.
* The plan cannot adapt to what the student said earlier — that is[B3's job](../BACKLOG.md), and
  B3 changes the *questions inside* a section, not the section list.

**Neutral**
* A plan is only as good as the section table, which is a product judgement encoded as data.
