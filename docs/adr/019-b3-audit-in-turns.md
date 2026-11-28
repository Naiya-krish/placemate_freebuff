# ADR-019 — The probe audit record lives in the interview turns, not a new table

**Date:** 2026-11-26 · **Status:** Accepted · **Slice:** B3

## Context

`docs/phases/PHASE_B_INTERVIEW.md` §5.2 and the roadmap both proposed a **new
`interview_probes` table** to hold the audit record for B3: one row per answer, carrying the
classification, the trigger, the claim and whether a probe was asked.

By the time B3 was implemented, three facts had changed the calculus:

1. **The columns already existed.** Revision `c2d5f8b13e46` (the one restored in
   [ADR-018](018-b2-migration-reconciliation.md)) already creates
   `interviews.followup_depth`, `interviews.followup_plan`, `interview_turns.assessment` and
   `interview_turns.dimension`. They were shipped deliberately as **B3's contract** and were
   unused until this slice.
2. **The record is 1:1 with an answer turn.** An assessment is produced *for* a candidate
   answer and has no meaning without it. A separate table would need a foreign key to the turn
   and would be joined on every read of a transcript.
3. **The audit must survive reconnects with the transcript.** A rejoin replays turns from the
   turns table; if the decision lived elsewhere, the room could resume without knowing it had
   already probed an answer.

## Decision

**No `interview_probes` table.** The audit record is laid out across the two tables that
already exist:

| Where | What it holds | Cardinality |
| --- | --- | --- |
| `interview_turns.assessment` (JSON) | One decision per **candidate** answer: `decision` (`probe` / `declined`), `trigger`, `reason`, `claim`, `hypothetical`, `declined_because`, `dimension`, `budget_left_before`, the reconciled `assessment`, and — when a probe followed — `question_turn_id` and `probed_question` | one per answer turn |
| `interview_turns.dimension` (`String(40)`) | The section dimension of the answer, and of the interviewer turn for a probe | one per turn |
| `interviews.followup_depth` (int) | The depth of the open probe thread (`0` = none) | one per interview |
| `interviews.followup_plan` (JSON) | The **open thread**: `dimension`, `trigger`, `reason`, `claim`, `hypothetical`, `trigger_turn_id`, `thread_turn_ids`, `depth` | one per interview |

The writer is `interview_service._record_probe`; the JSON shape is built by
`probing.thread_plan` and `probing.as_dict`. Nothing else writes these four columns.

**Silence is recorded too.** A declined probe writes `decision: "declined"` and a
`declined_because` from the closed set (`engine_disabled`, `assessment_failed`,
`probing_a_probe`, `no_trigger`, `thread_depth`, `budget_exhausted`, `answer_too_short`). A
missing record therefore always means "not assessed", never "assessed and silent".

## Consequences

**Good**
* No new table, no new migration, no backfill. B3 ships on the schema ADR-018 already
  documented.
* The decision and the answer it describes are written in the same transaction and read
  together — the transcript is self-describing.
* A resumed interview can see from `followup_plan.trigger_turn_id` that an answer was already
  probed, so `is_repetition` and the thread-depth check have the state they need.
* B4 (per-question evaluation) can read `assessment` directly when it adds per-question scores.

**Bad**
* The `assessment` JSON grows on every candidate turn (bounded at roughly 1.5 KB per answer,
  since `claim` is capped at 200 chars and `probed_question` at 400). Acceptable, and noted in
  the B3 report.
* There is no SQL-level index on the decision; querying "every probe across an interview"
  reads the turns and filters in Python. The volume per interview is tens of rows.
* A future analytics need that spans many interviews (e.g. "probe rate by dimension across a
  cohort") would want a table or a view. That is a B4/Phase-D concern, not a B3 one.

**Neutral**
* The closed vocabulary in `app/schemas/ai.py` (`ANSWER_CLASSES`, `PROBE_TRIGGERS`,
  `CLAIM_STATUSES`) is the single source of truth for what an `assessment` may contain.

## Alternatives considered

* **New `interview_probes` table (the original plan).** Rejected: duplicates a 1:1
  relationship, needs a migration and a join, and buys nothing the JSON column does not
  already provide at this scale.
* **Store only the probe, not the decline.** Rejected: the audit must show that a probe was
  *considered* and why it was not asked — that is the difference between a silent interviewer
  and one that decided silence was correct.
