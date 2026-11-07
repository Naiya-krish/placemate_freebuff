"""Human mock interviews: mentor onboarding, blind review, peer rounds, live sessions.

Every route here is behind ``HUMAN_MOCK_ENABLED`` (or a narrower flag) and returns
404 when the flag is off. Mentor-facing responses never include the AI score
until the human has submitted.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.deps import CurrentUser, DbSession, require_roles
from app.core.errors import ApiError, ForbiddenError, NotFoundError
from app.core.flags import is_enabled, require_flag
from app.models.enums import Role
from app.models.human import (
    MentorProfile,
    MentorSlot,
    PeerRound,
    ReviewRequest,
    SessionBooking,
)
from app.models.interview import Interview
from app.models.user import User
from app.schemas.phase2 import (
    BlindScoreSubmit,
    BookingCreate,
    CalibrationSubmit,
    CodeOfConductAccept,
    ConflictIn,
    MentorApply,
    MentorProfileOut,
    MentorRatingIn,
    PeerFeedback,
    PeerInvite,
    PeerMatch,
    PeerOut,
    ReportIn,
    RevealOut,
    ReviewRequestCreate,
    ReviewRequestOut,
    ReviewView,
    SlotCreate,
    SlotOut,
)
from app.services import analytics_events, consent, mentors
from app.services.interview_service import get_owned_interview

router = APIRouter(tags=["reviews"])
MentorUser = Annotated[
    User, Depends(require_roles(Role.MENTOR, Role.FACULTY, Role.ADMIN))
]
StaffUser = Annotated[User, Depends(require_roles(Role.OFFICER, Role.ADMIN, Role.FACULTY))]


# --------------------------------------------------------------------------- #
# Mentor onboarding
# --------------------------------------------------------------------------- #
@router.get("/mentors/me", response_model=MentorProfileOut | None)
def my_mentor_profile(user: MentorUser, db: DbSession) -> MentorProfile | None:
    return mentors.profile_for(db, user)


@router.post("/mentors/apply", response_model=MentorProfileOut)
def apply_mentor(payload: MentorApply, user: MentorUser, db: DbSession) -> MentorProfile:
    require_flag("MENTOR_REVIEW_ENABLED")
    return mentors.apply_as_mentor(db, user, payload)


@router.post("/mentors/conduct", response_model=MentorProfileOut)
def accept_conduct(payload: CodeOfConductAccept, user: MentorUser, db: DbSession) -> MentorProfile:
    require_flag("MENTOR_REVIEW_ENABLED")
    return mentors.accept_conduct(db, user, payload.version)


@router.post("/mentors/calibration")
def submit_calibration(
    payload: CalibrationSubmit, user: MentorUser, db: DbSession
) -> dict:
    require_flag("MENTOR_REVIEW_ENABLED")
    result = mentors.complete_calibration(db, user, payload.answers)
    return {
        "agreement": result.agreement,
        "passed": result.passed,
        "message": (
            "Calibration passed. An admin can now approve you for reviews."
            if result.passed
            else "Calibration is below the threshold. Review the rubric anchors and retry."
        ),
    }


@router.post("/mentors/conflicts", status_code=201)
def declare_conflict(payload: ConflictIn, user: MentorUser, db: DbSession) -> dict:
    require_flag("MENTOR_REVIEW_ENABLED")
    from app.models.human import ConflictDeclaration

    row = ConflictDeclaration(
        college_id=user.college_id,
        mentor_id=user.id,
        student_id=payload.student_id,
        branch=payload.branch,
        reason=payload.reason,
        note=payload.note,
    )
    db.add(row)
    db.commit()
    return {"id": str(row.id), "reason": row.reason}


# --------------------------------------------------------------------------- #
# Student: request and track a review
# --------------------------------------------------------------------------- #
@router.post("/reviews/request", response_model=ReviewRequestOut)
def request_review(
    payload: ReviewRequestCreate, user: CurrentUser, db: DbSession
) -> ReviewRequest:
    require_flag("HUMAN_MOCK_ENABLED")
    if not is_enabled("MENTOR_REVIEW_ENABLED"):
        raise NotFoundError()
    if user.role != Role.STUDENT.value:
        raise ForbiddenError("Only students request a mentor review")
    interview = get_owned_interview(db, user, payload.interview_id)
    reason = mentors.should_create_request(db, interview, requested=True) or "requested"
    if payload.reason == "flagged":
        reason = "flagged"
    row = mentors.request_review(
        db, user, interview, reason=reason, share_consent=payload.share_consent
    )
    analytics_events.track(db, user, "mentor_review_requested", {"reason": reason})
    db.commit()
    return row


@router.get("/reviews/mine", response_model=list[ReviewRequestOut])
def my_reviews(user: CurrentUser, db: DbSession) -> list[ReviewRequest]:
    require_flag("HUMAN_MOCK_ENABLED")
    if user.role != Role.STUDENT.value:
        return []
    return (
        db.query(ReviewRequest)
        .filter(
            ReviewRequest.student_id == user.id,
            ReviewRequest.college_id == user.college_id,
        )
        .order_by(ReviewRequest.created_at.desc())
        .all()
    )


@router.get("/reviews/queue")
def queue_state(user: CurrentUser, db: DbSession) -> dict:
    """Honest wait estimate when no mentor is available yet."""
    require_flag("HUMAN_MOCK_ENABLED")
    return mentors.queue_estimate(db, user.college_id)


@router.get("/reviews/{request_id}/reveal", response_model=RevealOut)
def reveal(request_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict:
    require_flag("HUMAN_MOCK_ENABLED")
    row = db.get(ReviewRequest, request_id)
    if row is None or row.college_id != user.college_id:
        raise NotFoundError("Review not found")
    return mentors.reveal(db, row, student=user)


@router.post("/reviews/{request_id}/rating")
def rate(request_id: uuid.UUID, payload: MentorRatingIn, user: CurrentUser, db: DbSession) -> dict:
    require_flag("HUMAN_MOCK_ENABLED")
    row = db.get(ReviewRequest, request_id)
    if row is None or row.college_id != user.college_id:
        raise NotFoundError("Review not found")
    mentors.rate_mentor(db, row, user, usefulness=payload.usefulness, comment=payload.comment)
    return {"status": "recorded"}


# --------------------------------------------------------------------------- #
# Mentor: blind review screen and submission
# --------------------------------------------------------------------------- #
@router.get("/mentor/reviews", response_model=list[ReviewRequestOut])
def mentor_queue(user: MentorUser, db: DbSession) -> list[ReviewRequest]:
    require_flag("MENTOR_REVIEW_ENABLED")
    return (
        db.query(ReviewRequest)
        .filter(
            ReviewRequest.mentor_id == user.id,
            ReviewRequest.college_id == user.college_id,
        )
        .order_by(ReviewRequest.mentor_assigned_at.desc())
        .limit(50)
        .all()
    )


@router.get("/mentor/reviews/{request_id}", response_model=ReviewView)
def mentor_review(request_id: uuid.UUID, user: MentorUser, db: DbSession) -> dict:
    require_flag("MENTOR_REVIEW_ENABLED")
    return mentors.mentor_view(db, request_id, user)


@router.post("/mentor/reviews/{request_id}/score")
def mentor_submit(
    request_id: uuid.UUID, payload: BlindScoreSubmit, user: MentorUser, db: DbSession
) -> dict:
    require_flag("MENTOR_REVIEW_ENABLED")
    human = mentors.submit_human_score(
        db, request_id, user, criteria=payload.criteria, comments=payload.comments
    )
    return {
        "status": "submitted",
        "human_overall": human.overall,
        # The mentor still does not see the AI score; only that a reveal is ready.
        "reveal_available_for_student": True,
    }


@router.post("/admin/mentors/{mentor_id}/approve")
def approve_mentor(mentor_id: uuid.UUID, user: StaffUser, db: DbSession) -> dict:
    require_flag("MENTOR_REVIEW_ENABLED")
    if user.role != Role.ADMIN.value:
        raise ForbiddenError("Only admins approve mentors")
    mentor_user = db.get(User, mentor_id)
    if mentor_user is None or mentor_user.college_id != user.college_id:
        raise NotFoundError("Mentor not found")
    profile = mentors.approve_mentor(db, mentor_user, actor=user)
    return {"status": profile.verification_status}


@router.post("/admin/mentors/{mentor_id}/suspend")
def suspend_mentor(mentor_id: uuid.UUID, user: StaffUser, db: DbSession) -> dict:
    require_flag("MENTOR_REVIEW_ENABLED")
    if user.role != Role.ADMIN.value:
        raise ForbiddenError("Only admins suspend mentors")
    mentor_user = db.get(User, mentor_id)
    if mentor_user is None or mentor_user.college_id != user.college_id:
        raise NotFoundError("Mentor not found")
    mentors.suspend_mentor(db, mentor_user, actor=user)
    return {"status": "suspended"}


@router.get("/admin/reviews/overview")
def review_overview(user: StaffUser, db: DbSession) -> dict:
    require_flag("MENTOR_REVIEW_ENABLED")
    college_id = user.college_id
    from sqlalchemy import func

    by_status = {
        row[0]: int(row[1])
        for row in db.query(ReviewRequest.status, func.count(ReviewRequest.id))
        .filter(ReviewRequest.college_id == college_id)
        .group_by(ReviewRequest.status)
        .all()
    }
    disagree = (
        db.query(func.count(ReviewRequest.id))
        .filter(
            ReviewRequest.college_id == college_id,
            ReviewRequest.disagreement_flag.is_(True),
        )
        .scalar()
        or 0
    )
    mentors_rows = (
        db.query(MentorProfile)
        .filter(MentorProfile.college_id == college_id)
        .all()
    )
    return {
        "by_status": by_status,
        "disagreements": disagree,
        "queue": mentors.queue_estimate(db, college_id),
        "mentors": [
            {
                "user_id": str(m.user_id),
                "verification_status": m.verification_status,
                "weekly_cap": m.weekly_cap,
                "agreement": mentors.mentor_agreement(db, m.user_id),
            }
            for m in mentors_rows
        ],
        "aggregate_only": True,
    }


# --------------------------------------------------------------------------- #
# Peer rounds
# --------------------------------------------------------------------------- #
@router.post("/peer/invite", response_model=PeerOut)
def invite(payload: PeerInvite, user: CurrentUser, db: DbSession) -> PeerRound:
    require_flag("PEER_ROUNDS_ENABLED")
    if user.role != Role.STUDENT.value:
        raise ForbiddenError("Only students run peer rounds")
    return mentors.invite_peer(
        db, user, email=payload.partner_email, track_slug=payload.track_slug, language=payload.language
    )


@router.post("/peer/match", response_model=PeerOut)
def match(payload: PeerMatch, user: CurrentUser, db: DbSession) -> PeerRound:
    require_flag("PEER_ROUNDS_ENABLED")
    if user.role != Role.STUDENT.value:
        raise ForbiddenError("Only students run peer rounds")
    return mentors.join_pool(db, user, track_slug=payload.track_slug, language=payload.language)


@router.get("/peer/mine", response_model=list[PeerOut])
def my_peers(user: CurrentUser, db: DbSession) -> list[PeerRound]:
    require_flag("PEER_ROUNDS_ENABLED")
    return (
        db.query(PeerRound)
        .filter(
            PeerRound.college_id == user.college_id,
            (PeerRound.host_id == user.id) | (PeerRound.partner_id == user.id),
        )
        .order_by(PeerRound.created_at.desc())
        .limit(40)
        .all()
    )


@router.post("/peer/{round_id}/feedback", response_model=PeerOut)
def peer_feedback(
    round_id: uuid.UUID, payload: PeerFeedback, user: CurrentUser, db: DbSession
) -> PeerRound:
    require_flag("PEER_ROUNDS_ENABLED")
    row = db.get(PeerRound, round_id)
    if row is None or row.college_id != user.college_id:
        raise NotFoundError("Peer round not found")
    updated = mentors.peer_feedback(
        db, row, user, ratings=payload.ratings, comment=payload.comment
    )
    # Store practice scores separately; they never count toward readiness.
    if payload.ratings:
        mentors.peer_human_score(db, row, user, payload.ratings)
        db.commit()
    return updated


# --------------------------------------------------------------------------- #
# Live sessions
# --------------------------------------------------------------------------- #
@router.post("/slots", response_model=SlotOut, status_code=201)
def create_slot(payload: SlotCreate, user: MentorUser, db: DbSession) -> MentorSlot:
    require_flag("LIVE_SESSIONS_ENABLED")
    return mentors.create_slot(db, user, payload)


@router.get("/slots", response_model=list[SlotOut])
def list_slots(user: CurrentUser, db: DbSession) -> list[MentorSlot]:
    require_flag("LIVE_SESSIONS_ENABLED")
    now = datetime.now(timezone.utc)
    return (
        db.query(MentorSlot)
        .filter(
            MentorSlot.college_id == user.college_id,
            MentorSlot.is_open.is_(True),
            MentorSlot.starts_at >= now,
        )
        .order_by(MentorSlot.starts_at.asc())
        .limit(60)
        .all()
    )


@router.post("/bookings", status_code=201)
def book(payload: BookingCreate, user: CurrentUser, db: DbSession) -> dict:
    require_flag("LIVE_SESSIONS_ENABLED")
    if user.role != Role.STUDENT.value:
        raise ForbiddenError("Only students book sessions")
    if payload.recording_consent:
        # Recording is off by default and needs explicit per-session consent.
        consent.record(db, user, "mentor_sharing", True, source="live_session")
        raise ApiError(
            422,
            "Recording is not enabled in this release. The session stays unrecorded.",
            "recording_not_supported",
        )
    booking = mentors.book(db, user, payload)
    slot = db.get(MentorSlot, booking.slot_id)
    return {
        "id": str(booking.id),
        "status": booking.status,
        "meeting_url": booking.meeting_url,
        "starts_at": slot.starts_at.isoformat() if slot else None,
    }


@router.get("/bookings/mine")
def my_bookings(user: CurrentUser, db: DbSession) -> list[dict]:
    require_flag("LIVE_SESSIONS_ENABLED")
    rows = (
        db.query(SessionBooking)
        .filter(
            SessionBooking.college_id == user.college_id,
            (SessionBooking.student_id == user.id) | (SessionBooking.mentor_id == user.id),
        )
        .order_by(SessionBooking.created_at.desc())
        .limit(40)
        .all()
    )
    slots = {
        slot.id: slot
        for slot in db.query(MentorSlot)
        .filter(MentorSlot.id.in_([row.slot_id for row in rows] or [uuid.uuid4()]))
        .all()
    }
    return [
        {
            "id": str(row.id),
            "status": row.status,
            "meeting_url": row.meeting_url,
            "starts_at": slots[row.slot_id].starts_at.isoformat() if row.slot_id in slots else None,
            "role": "mentor" if row.mentor_id == user.id else "student",
        }
        for row in rows
    ]


@router.post("/bookings/{booking_id}/cancel")
def cancel_booking(
    booking_id: uuid.UUID, user: CurrentUser, db: DbSession, reason: str = ""
) -> dict:
    require_flag("LIVE_SESSIONS_ENABLED")
    row = db.get(SessionBooking, booking_id)
    if row is None or row.college_id != user.college_id:
        raise NotFoundError("Booking not found")
    if user.id not in {row.student_id, row.mentor_id}:
        raise ForbiddenError("Not your booking")
    mentors.cancel(db, row, actor=user, reason=reason, by_student=user.id == row.student_id)
    return {"status": row.status}


@router.post("/bookings/{booking_id}/no-show")
def no_show(booking_id: uuid.UUID, user: MentorUser, db: DbSession) -> dict:
    require_flag("LIVE_SESSIONS_ENABLED")
    row = db.get(SessionBooking, booking_id)
    if row is None or row.college_id != user.college_id:
        raise NotFoundError("Booking not found")
    if user.id not in {row.student_id, row.mentor_id}:
        raise ForbiddenError("Not your booking")
    by = "student" if user.id == row.mentor_id else "mentor"
    mentors.mark_no_show(db, row, by=by, actor=user)
    return {"status": row.status}


# --------------------------------------------------------------------------- #
# Safety
# --------------------------------------------------------------------------- #
@router.post("/reports", status_code=201)
def report(payload: ReportIn, user: CurrentUser, db: DbSession) -> dict:
    if user.role == Role.STUDENT.value and not is_enabled("PEER_ROUNDS_ENABLED"):
        raise NotFoundError()
    row = mentors.report_conduct(db, user, payload)
    return {"id": str(row.id), "status": row.status}


@router.post("/blocks/{user_id}", status_code=201)
def block_user(user_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict:
    if user.id == user_id:
        raise ApiError(422, "You cannot block yourself", "self_block")
    target = db.get(User, user_id)
    if target is None or target.college_id != user.college_id:
        raise NotFoundError("Student not found")
    row = mentors.block(db, user, user_id)
    return {"id": str(row.id)}


@router.get("/reports/mine")
def moderation_queue(user: StaffUser, db: DbSession) -> list[dict]:
    from app.models.human import ConductReport

    rows = (
        db.query(ConductReport)
        .filter(ConductReport.college_id == user.college_id)
        .order_by(ConductReport.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": str(row.id),
            "reason": row.reason,
            "session_kind": row.session_kind,
            "status": row.status,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]


def _interview_owned(db: DbSession, user: User, interview_id: uuid.UUID) -> Interview:
    return get_owned_interview(db, user, interview_id)
