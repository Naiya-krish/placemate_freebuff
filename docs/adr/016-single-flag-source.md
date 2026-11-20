# ADR-016 — Feature flags have one source of truth

**Date:** 2026-11-18 · **Status:** Accepted · **Slice:** A3

## Context

Flags existed twice: a `feature_flags` dict of upper-case names, and one lower-case boolean field per
flag on `Settings`. A `model_validator` copied one into the other, but only for fields that were
explicitly set. `flag()` preferred the dict whenever the field was not in `model_fields_set` — which
was almost always, because the validator had already filled the dict with defaults.

Two failure modes followed:

* `/config` and `flag()` could disagree — a kill switch that lies.
* `STUDY_ENABLED` was declared but **read by nothing**, while the L6 pilot endpoints it was supposed
  to gate were open to any admin.

## Decision

1. The **lower-case boolean fields are the only source of truth**. `feature_flags` is derived from
   them in `_defaults` and cannot be written independently.
2. `FLAG_DEFAULTS` holds the documented default per name; `FLAG_NAMES` is the list.
3. The legacy upper-case dict is still accepted as input for backwards compatibility: an explicitly
   set boolean wins, otherwise the dict value is **adopted** into the boolean.
4. `STUDY_ENABLED` now gates the L6 endpoints (`require_study` → 404, matching `require_flag` so
   tooling cannot be enumerated).
5. `CONTENT_GATE_ENABLED` and `JUDGE0_ENABLED` were added to the table — they were real switches
   invisible in `/config`.

## Consequences

**Good**
* `flag()` is a plain attribute read, so a runtime flip works and there is nothing to synchronise.
* A test asserts every flag is read somewhere in `app/`, so a dangling flag fails CI.

**Bad**
* `FLAG_NAMES` must be updated when adding a flag; the coverage test makes that explicit.

**Neutral**
* Infrastructure switches (`scoring_async_enabled`) are deliberately **not** in `FLAG_NAMES` — they
  are deployment choices, not features to expose to a browser.
