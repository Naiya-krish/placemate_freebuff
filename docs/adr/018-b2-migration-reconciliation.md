# ADR-018: Reconcile the mislabeled `c2d5f8b13e46` migration for slice B2

> **Status:** accepted (slice B2, 2026-11-23)
> **Context docs:** [`../phases/PHASE_B_INTERVIEW.md`](../phases/PHASE_B_INTERVIEW.md),
> [`../database.md`](../database.md), [`../FIRST_SLICE.md`](../FIRST_SLICE.md)

## Context

While drafting slice **B2** (structured project evidence), a new Alembic revision was written
at `backend/alembic/versions/` with:

* **file name** `c2d5f8b13e46_project_profiles.py`,
* **contents** `CREATE TABLE project_profiles`,
* **and a docstring claiming** the id `c2d5f8b13e46` "previously carried the B3 adaptive
  follow-up columns … and is therefore repurposed in place".

That is two separate mistakes stacked on each other:

1. **The id was already used by another slice.** `c2d5f8b13e46` is B3's revision
   (adaptive-follow-up columns `interviews.followup_depth`, `interviews.followup_plan`,
   `interview_turns.assessment`, `interview_turns.dimension`). The compiled artefact of the
   original revision was still on disk (`__pycache__/c2d5f8b13e46_adaptive_followup.cpython-312.pyc`)
   and was recovered by disassembly to prove the original body.
2. **The claim that the id had never been applied was not verified.**
   And even if it had been true, *"no database is stamped"* is not a reason to reuse a
   revision id — it is a reason to check harder.

## Evidence gathered before deciding

| Question | Finding | How |
| --- | --- | --- |
| Revision graph | already linear: `… → b1c4e7a90d21 → c2d5f8b13e46 (head)` | `alembic history`, `ScriptDirectory.walk_revisions()` |
| Any later revision depending on `c2d5f8b13e46`? | none — it was the head | graph walk |
| Any database stamped at `c2d5f8b13e46`? | none at the time | scanned every `*.db` in the repo for `alembic_version` (table absent, or older values) |
| Alembic-managed dev DB (`backend/placemate-demo.db`) | stamped `616424cdc5cd` (pre-B1) | `alembic current`, `_b2_dbstate.py` |
| DBs holding B1 columns | no `alembic_version` table (created by `create_all`, not Alembic) | introspection |
| Multiple database environments? | one database URL from `Settings.database_url`; SQLite locally, Postgres in compose/CI | `app/core/config.py`, `alembic/env.py` |
| Original B3 body recoverable? | yes | disassembly of the stale `.pyc` |

## Decision

**Restore the id to the slice it names, and ship B2 under its own id on top of it.**

1. `c2d5f8b13e46_adaptive_followup.py` is restored to B3's schema (the original body), with an
   accurate docstring that explains the draft mishap and points here.
2. B2 ships as **`e4a9c1f7d2b8_project_profiles.py`**, `down_revision = "c2d5f8b13e46"`.
3. **No database is rewritten, no `alembic_version` row is edited by hand.** Any database that
   is later found stamped at `c2d5f8b13e46` under the draft body is corrected with
   `alembic stamp e4a9c1f7d2b8` (recorded here) rather than by rewriting history.

## Why not the alternatives

| Alternative | Why rejected |
| --- | --- |
| Keep `project_profiles` under `c2d5f8b13e46` and drop the B3 columns | The id would permanently lie about its contents; a future B3 author would collide with it. Revision ids are the only stable name across environments. |
| Delete `c2d5f8b13e46` and renumber | Rewrites history. A stamped database (ours or a reviewer's) would point at a revision that no longer exists, and `alembic upgrade` would fail with "Can't locate revision". |
| Squash everything into one new initial revision | Destroys the auditable per-slice history that `docs/database.md` relies on. |
| Ship the B3 columns *inside* B2 | Ships unused schema ahead of the feature (and before the B3 tests exist). Additive or not, it is code with no owner. |

## Consequences

* **Forward-only.** Two additive revisions on top of B1; every NOT NULL column carries a
  `server_default`, so both upgrade an **empty** and a **populated** database.
* B3's columns now exist in schema but nothing reads or writes them. That is deliberate:
  they are B3's contract, and B3 will test them when it lands. Untested schema is *not*
  the same as *unowned* schema, but the risk is the same size either way — so `PHASE_B_INTERVIEW.md`
  §5 now states that the columns exist and are unused.
* A regression test (`tests/test_projects.py::test_b3_revision_id_describes_b3_not_b2`) keeps
  the id honest, and `test_revision_graph_is_linear_and_the_b2_revision_is_on_top` keeps the
  chain single-headed.
* **Rule adopted:** a revision id is chosen from `alembic revision`, never reused, and its
  file name always states what it contains.

## Verified

* Empty database → `alembic upgrade head` → `project_profiles` exists, `alembic_version = e4a9c1f7d2b8`.
* Populated pre-B2 database (seeded colleges/users/resumes/interviews) → `upgrade head` → all
  rows preserved, `project_profiles` empty.
* Real dev database (`backend/placemate-demo.db`, 17 users / 14 resumes / 15 interviews) →
  `616424cdc5cd → b1c4e7a90d21 → c2d5f8b13e46 → e4a9c1f7d2b8`, row counts identical.
* `alembic downgrade b1c4e7a90d21` removes both tables/columns cleanly.

Exact commands and outputs are in the B2 slice report (this session) and reproduced by
`backend/tests/test_projects.py::test_migration_*`.
