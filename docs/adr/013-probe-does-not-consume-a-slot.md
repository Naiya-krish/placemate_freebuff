# ADR-013 — A follow-up does not consume a question slot

**Date:** 2026-11-18 · **Status:** Accepted · **Slice:** B1

## Context

`current_index` counts direct questions asked in the current round, and the plan maps that index to
a section (`index`-th section of the round).

When a probe was introduced, the accounting became ambiguous: if a probe advanced the index, a
planned section would be skipped; if it did not, the section just probed could be asked again.

The first implementation tried to advance and then restore the index around the probe. A diagnostic
run showed the section being asked **twice** — the bug the test suite now guards against.

## Decision

**A direct question consumes its slot. A probe does not.**

* On answering a direct question, `current_index` increments — and a probe is decided *after* that
  increment, so the probe cannot reschedule the section it belongs to.
* A probe is generated with `probe_dimension`, so it stays attached to the section that authorized
  it (`_section_by_dimension`) rather than to the moved-on index.
* Answering the probe does not increment again.

## Consequences

**Good**
* One section → one direct question → up to its probe budget. Predictable and easy to assert.
* The "probed section is asked again" defect cannot recur; a regression test fails the suite.

**Bad**
* The index is doing two jobs (position in the round, and identity of the current section). A future
  refactor should store the section index explicitly on the interview row.

**Neutral**
* `interviews.current_index` keeps its original meaning, so no migration was needed.
