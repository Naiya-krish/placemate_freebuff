"""Pseudonymous product analytics (launch L3).

* Behind ``ANALYTICS_ENABLED`` with a no-op fallback, so disabling it cannot
  break a request.
* Only a per-college pseudonym is stored. Names, emails, resume text and answers
  never leave the request handler (enforced by the allow-list below and a test).
* PostHog (optional) receives the same pseudonymous payload, never personal data.
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.flags import is_enabled
from app.models.compliance import AnalyticsEvent
from app.models.user import User

logger = logging.getLogger(__name__)

EVENT_NAMES = {
    "onboarded",
    "resume_uploaded",
    "resume_scored",
    "interview_started",
    "interview_completed",
    "interview_abandoned",
    "score_viewed",
    "score_disputed",
    "streak_extended",
    "mentor_review_requested",
    "roadmap_generated",
    "assessment_started",
    "assessment_completed",
    "voice_interview_used",
}

# Only these property keys may be stored or forwarded.
SAFE_PROP_KEYS = {
    "role",
    "branch",
    "track",
    "round",
    "language",
    "mode",
    "kind",
    "score_band",
    "has_resume",
    "reason",
    "count",
    "minutes",
    "verdict",
}


def pseudonym(user: User) -> str:
    """Stable per-user id that cannot be reversed without the server secret."""
    return hashlib.sha256(f"{settings.jwt_secret}:{user.id}".encode("utf-8")).hexdigest()[:32]


def _clean_props(props: dict[str, Any] | None) -> dict[str, Any]:
    clean: dict[str, Any] = {}
    for key, value in (props or {}).items():
        if key not in SAFE_PROP_KEYS:
            continue
        if isinstance(value, (str, int, float, bool)) or value is None:
            clean[key] = value[:120] if isinstance(value, str) else value
    return clean


def track(db: Session, user: User, name: str, props: dict[str, Any] | None = None) -> None:
    if name not in EVENT_NAMES:
        logger.debug("analytics_event_rejected name=%s", name)
        return
    if not is_enabled("ANALYTICS_ENABLED"):
        return
    clean = _clean_props(props)
    try:
        db.add(
            AnalyticsEvent(
                college_id=user.college_id,
                pseudonym=pseudonym(user),
                name=name,
                props=clean,
            )
        )
        db.flush()
    except Exception:  # pragma: no cover - analytics must never break a request
        logger.warning("analytics_write_failed")
        db.rollback()
    if settings.posthog_key:
        _forward_posthog(user, name, clean)


def _forward_posthog(user: User, name: str, props: dict[str, Any]) -> None:
    try:
        import httpx

        httpx.post(
            f"{settings.posthog_host.rstrip('/')}/capture/",
            json={
                "api_key": settings.posthog_key,
                "event": f"placemate_{name}",
                "distinct_id": pseudonym(user),
                "properties": props,
            },
            timeout=5,
        )
    except Exception:  # pragma: no cover - optional integration
        logger.debug("posthog_forward_failed")


def funnel_metric(db: Session, college_id: uuid.UUID) -> dict[str, Any]:
    """Percent of onboarded students with three or more interviews."""
    from sqlalchemy import distinct, func

    onboarded = set(
        row[0]
        for row in db.query(distinct(AnalyticsEvent.pseudonym))
        .filter(AnalyticsEvent.college_id == college_id, AnalyticsEvent.name == "onboarded")
        .all()
    )
    completed: dict[str, int] = {}
    for row in (
        db.query(AnalyticsEvent.pseudonym, func.count(AnalyticsEvent.id))
        .filter(
            AnalyticsEvent.college_id == college_id,
            AnalyticsEvent.name == "interview_completed",
        )
        .group_by(AnalyticsEvent.pseudonym)
        .all()
    ):
        completed[str(row[0])] = int(row[1])
    returning = sum(1 for pseudonym_id in onboarded if completed.get(pseudonym_id, 0) >= 3)
    percent = round(returning / len(onboarded) * 100) if onboarded else 0
    return {
        "onboarded": len(onboarded),
        "with_three_interviews": returning,
        "percent_three_plus": percent,
    }
