"""ARQ background worker.

Phase 1 performs resume parsing and scoring inline so the student sees a result in
one request. The worker owns scheduled housekeeping: expired refresh tokens and
interviews that were abandoned with no activity. It is deliberately idempotent so a
retry after a Redis blip is safe.

Run locally:  arq app.workers.worker.WorkerSettings
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from arq import cron
from arq.connections import RedisSettings
from sqlalchemy import update

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.auth import RefreshToken
from app.models.enums import InterviewStatus
from app.models.interview import Interview

logger = logging.getLogger(__name__)


def _purge_expired_refresh_tokens() -> int:
    cutoff = datetime.now(UTC)
    with SessionLocal() as db:
        result = db.execute(
            update(RefreshToken).where(RefreshToken.expires_at < cutoff).values(revoked=True)
        )
        db.commit()
        return int(result.rowcount or 0)


def _close_stale_interviews(hours: int = 24) -> int:
    cutoff = datetime.now(UTC) - timedelta(hours=hours)
    with SessionLocal() as db:
        result = db.execute(
            update(Interview)
            .where(
                Interview.status == InterviewStatus.ACTIVE.value,
                Interview.started_at < cutoff,
            )
            .values(status=InterviewStatus.ABANDONED.value)
        )
        db.commit()
        return int(result.rowcount or 0)


async def cleanup_expired_tokens(ctx: dict[str, Any]) -> int:
    """Mark refresh tokens past their expiry as revoked (cron, daily)."""
    purged = await asyncio.to_thread(_purge_expired_refresh_tokens)
    logger.info("worker.refresh_tokens_purged", extra={"count": purged})
    return purged


async def close_stale_interviews(ctx: dict[str, Any]) -> int:
    """Abandon interview rooms with no activity for 24 hours."""
    closed = await asyncio.to_thread(_close_stale_interviews)
    logger.info("worker.stale_interviews_closed", extra={"count": closed})
    return closed


def _score_interview(interview_id: str) -> dict[str, Any]:
    """Background scoring so the interview ends immediately (slice 1E / launch L1)."""
    import uuid as _uuid

    from app.models.interview import Interview
    from app.models.rubric import RubricVersion
    from app.models.user import User
    from app.services.defaults import active_rubric
    from app.services.interview_service import score_finished_interview

    with SessionLocal() as db:
        interview = db.get(Interview, _uuid.UUID(interview_id))
        if interview is None:
            return {"status": "missing"}
        user = db.get(User, interview.user_id)
        if user is None:
            return {"status": "missing_user"}
        rubric = (
            db.query(RubricVersion)
            .filter(
                RubricVersion.college_id == interview.college_id,
                RubricVersion.version == interview.rubric_version,
            )
            .one_or_none()
        ) or active_rubric(db, interview.college_id)
        result = score_finished_interview(db, user, interview, rubric)
        return {"status": interview.scoring_status, "overall": result.get("overall")}


async def score_interview_job(ctx: dict[str, Any], interview_id: str) -> dict[str, Any]:
    return await asyncio.to_thread(_score_interview, interview_id)


async def retry_failed_scoring(ctx: dict[str, Any]) -> int:
    """Re-queue interviews whose scoring failed (never invent a score)."""
    with SessionLocal() as db:
        rows = (
            db.query(Interview.id)
            .filter(
                Interview.scoring_status.in_(["scoring_failed", "queued"]),
                Interview.status == InterviewStatus.COMPLETED.value,
            )
            .limit(20)
            .all()
        )
        ids = [str(row[0]) for row in rows]
    for interview_id in ids:
        await asyncio.to_thread(_score_interview, interview_id)
    return len(ids)


async def retention_sweep(ctx: dict[str, Any]) -> dict[str, int]:
    """Delete rows past the documented retention window (launch L4)."""

    def _run() -> dict[str, int]:
        from app.services.privacy import run_retention

        with SessionLocal() as db:
            return run_retention(db)

    counts = await asyncio.to_thread(_run)
    logger.info("worker.retention_swept", extra={"counts": counts})
    return counts


async def session_reminders(ctx: dict[str, Any]) -> int:
    """Email reminders for sessions starting in the next 24 hours (mock provider)."""

    def _run() -> int:
        from datetime import timedelta

        from app.models.human import MentorSlot, SessionBooking
        from app.models.user import User
        from app.providers.email import EmailMessage, get_email_provider

        now = datetime.now(UTC)
        sent = 0
        with SessionLocal() as db:
            bookings = (
                db.query(SessionBooking, MentorSlot)
                .join(MentorSlot, MentorSlot.id == SessionBooking.slot_id)
                .filter(
                    SessionBooking.status == "booked",
                    SessionBooking.reminder_sent_at.is_(None),
                    MentorSlot.starts_at <= now + timedelta(hours=24),
                    MentorSlot.starts_at >= now,
                )
                .all()
            )
            provider = get_email_provider()
            for booking, slot in bookings:
                student = db.get(User, booking.student_id)
                if student is None:
                    continue
                provider.send(
                    EmailMessage(
                        to=student.email,
                        subject="Your PlaceMate mock session reminder",
                        body=(
                            f"Your mentor session starts at {slot.starts_at.isoformat()}. "
                            f"Join link: {booking.meeting_url}"
                        ),
                        kind="session_reminder",
                    )
                booking.reminder_sent_at = now
                sent += 1
            db.commit()
        return sent

    return await asyncio.to_thread(_run)


class WorkerSettings:
    functions = [
        cleanup_expired_tokens,
        close_stale_interviews,
        score_interview_job,
        retry_failed_scoring,
        retention_sweep,
        session_reminders,
    ]
    cron_jobs = [
        cron(cleanup_expired_tokens, hour=2, minute=30),
        cron(close_stale_interviews, hour=3, minute=0),
        cron(retry_failed_scoring, minute={0, 20, 40}),
        cron(retention_sweep, hour=4, minute=0),
        cron(session_reminders, minute={5, 35}),
    ]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 10
    job_timeout = 300
    keep_result = 3600
