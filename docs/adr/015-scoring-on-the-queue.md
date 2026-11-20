# ADR-015 — Scoring runs on the ARQ queue, with an explicit local fallback

**Date:** 2026-11-18 · **Status:** Accepted · **Slice:** A5

## Context

`finish_interview` made three low-temperature model calls plus validation and retries, and it ran
**inside the WebSocket request**. A slow provider held the socket open and risked a client timeout
with the student's work already submitted.

The ARQ queue existed and the job (`score_interview_job`) was registered, but it was only reached
through a `try/except` that silently fell back to running the scoring inline. That made the "fast"
path an accident of whether Redis happened to answer within two seconds.

## Decision

`SCORING_ASYNC_ENABLED` (default **true**) decides. When it is on, the WS handler:

1. marks the interview `COMPLETED` **before** any model call, sets `scoring_status = "queued"`,
2. enqueues the job and sends a `scoring_queued` event,
3. closes the socket immediately.

The client moves to the feedback page, which polls every 3s while `scoring_status != "scored"`.

When the setting is off — or Redis is genuinely unreachable — the synchronous path runs, and the
fallback is **logged at warning level**. It is a visible choice, not a silent one.

## Consequences

**Good**
* A slow model cannot hold a socket or lose a finished interview.
* Status is committed first, so a scoring failure leaves `COMPLETED` + `scoring_failed`, never
  `ACTIVE` — the retry job can find it.
* The `scoring_queued` event means the client never sits on a dead socket waiting for a score.

**Bad**
* The feedback flow is now eventually consistent: the student may see "scoring" briefly.
* One more setting to get right in deployment.

**Neutral**
* Local demo still works with no Redis, by setting `SCORING_ASYNC_ENABLED=false` explicitly.
