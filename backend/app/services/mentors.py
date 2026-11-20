"""Human mock interviews (Phase 2C/2D): mentors, blind review, peer rounds and
live sessions.

Non-negotiable rules enforced here, not only in the UI:

* Mentors score **blind**: the review payload has no AI score or AI criteria.
  The AI score is only returned after the human submits (the reveal step).
* Human scores live in ``human_scores`` and never overwrite
  ``interviews.overall_score``.
* Peer scores are practice only: ``counts_toward_readiness`` is always False and
  readiness/analytics queries filter on that column.
* Consent for sharing the resume and transcript is required before a review is
  created, and a conflict of interest blocks assignment.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from app.core.errors import ApiError, ForbiddenError, NotFoundError
from app.models.enums import InterviewStatus, ReviewRequestStatus, Role
from app.models.human import (
    BlockedPair,
    ConductReport,
    ConflictDeclaration,
    HumanScore,
    MentorCalibrationResult,
    MentorCalibrationSet,
    MentorProfile,
    MentorRating,
    MentorSlot,
    PeerRound,
    ReviewRequest,
    SessionBooking,
    SessionCredit,
)
from app.models.interview import Interview, InterviewScore, InterviewTurn
from app.models.resume import Resume
from app.models.user import User
from app.services import audit, consent
from app.services.defaults import rubric_weights

REVIEW_TTL_DAYS = 7
PEER_CRITERIA = [
    {"key": "clarity", "label": "Clarity", "weight": 0.3},
    {"key": "depth", "label": "Technical depth", "weight": 0.4},
    {"key": "communication", "label": "Communication", "weight": 0.3},
]
DISAGREEMENT_THRESHOLD = 15.0
MILESTONE_EVERY = 5


# --------------------------------------------------------------------------- #
# Mentor setup
# --------------------------------------------------------------------------- #
def profile_for(db: Session, user: User) -> MentorProfile | None:
    return db.query(MentorProfile).filter(MentorProfile.user_id == user.id).one_or_none()


def apply_as_mentor(db: Session, user: User, payload: Any) -> MentorProfile:
    if user.role not in {Role.MENTOR.value, Role.FACULTY.value, Role.ADMIN.value}:
        raise ForbiddenError("Only mentor or faculty accounts can offer reviews")
    _ = consent  # imported for the shared consent ledger used by request_review
    profile = profile_for(db, user)
    if profile is None:
        profile = MentorProfile(
            college_id=user.college_id,
            user_id=user.id,
            verification_status="pending",
        )
        db.add(profile)
    profile.kind = payload.kind
    profile.headline = payload.headline
    profile.languages = payload.languages or ["en"]
    profile.branches = payload.branches
    profile.topics = payload.topics
    profile.weekly_cap = payload.weekly_cap
    profile.timezone = payload.timezone
    db.commit()
    return profile


def _accepted_conduct(profile: MentorProfile | None) -> bool:
    return bool(profile and profile.code_of_conduct_accepted_at)


def accept_conduct(db: Session, user: User, version: str) -> MentorProfile:
    profile = profile_for(db, user)
    if profile is None:
        profile = MentorProfile(college_id=user.college_id, user_id=user.id)
        db.add(profile)
    profile.code_of_conduct_version = version
    profile.code_of_conduct_accepted_at = datetime.now(UTC)
    db.commit()
    return profile


def complete_calibration(
    db: Session, user: User, answers: list[dict[str, Any]]
) -> MentorCalibrationResult:
    profile = profile_for(db, user)
    if profile is None:
        raise NotFoundError("No mentor profile")
    calibration = (
        db.query(MentorCalibrationSet)
        .filter(
            MentorCalibrationSet.college_id == user.college_id,
            MentorCalibrationSet.is_active.is_(True),
        )
        .order_by(MentorCalibrationSet.created_at.desc())
        .first()
    )
    if calibration is None:
        raise ApiError(409, "No calibration set is available yet", "no_calibration_set")
    expected = [float(item.get("expected_overall", 50)) for item in calibration.items]
    given = [float(answer.get("overall", 0)) for answer in answers][: len(expected)]
    if not given:
        raise ApiError(422, "Submit at least one calibration score", "invalid_calibration")
    diffs = [abs(a - b) for a, b in zip(given, expected, strict=False)]
    agreement = max(0.0, 1.0 - (sum(diffs) / len(diffs)) / 50)
    passed = agreement >= calibration.pass_threshold
    result = MentorCalibrationResult(
        college_id=user.college_id,
        mentor_id=user.id,
        calibration_set_id=calibration.id,
        scores=answers,
        agreement=round(agreement, 3),
        passed=passed,
    )
    db.add(result)
    profile.calibration_passed = passed
    db.commit()
    return result


def approve_mentor(db: Session, mentor_user: User, *, actor: User) -> MentorProfile:
    profile = profile_for(db, mentor_user)
    if profile is None:
        raise NotFoundError("No mentor profile")
    if not profile.calibration_passed:
        raise ApiError(
            409, "The mentor must pass calibration before approval", "calibration_required"
        )
    profile.verification_status = "approved"
    mentor_user.is_mentor_verified = True
    audit.log(
        db,
        actor=actor,
        action="mentor.approve",
        subject_kind="mentor",
        subject_id=mentor_user.id,
    )
    db.commit()
    return profile


def suspend_mentor(db: Session, mentor_user: User, *, actor: User, reason: str = "") -> None:
    profile = profile_for(db, mentor_user)
    if profile is None:
        raise NotFoundError("No mentor profile")
    profile.is_suspended = True
    audit.log(
        db,
        actor=actor,
        action="mentor.suspend",
        subject_kind="mentor",
        subject_id=mentor_user.id,
        meta={"reason": reason[:200]},
    )
    db.commit()


def eligible_mentors(
    db: Session, *, college_id: uuid.UUID, language: str, branch: str | None
) -> list[User]:
    rows = (
        db.query(User, MentorProfile)
        .join(MentorProfile, MentorProfile.user_id == User.id)
        .filter(
            User.college_id == college_id,
            User.role.in_([Role.MENTOR.value, Role.FACULTY.value]),
            User.is_active.is_(True),
            MentorProfile.verification_status == "approved",
            MentorProfile.is_suspended.is_(False),
        )
        .all()
    )
    out: list[User] = []
    for user, profile in rows:
        if language and language not in (profile.languages or []):
            continue
        if branch and profile.branches and branch not in profile.branches:
            continue
        if weekly_load(db, user.id) >= profile.weekly_cap:
            continue
        out.append(user)
    return out


def weekly_load(db: Session, mentor_id: uuid.UUID) -> int:
    since = datetime.now(UTC) - timedelta(days=7)
    return (
        db.query(func.count(ReviewRequest.id))
        .filter(
            ReviewRequest.mentor_id == mentor_id,
            ReviewRequest.mentor_assigned_at >= since,
            ReviewRequest.status.in_(
                [ReviewRequestStatus.ASSIGNED.value, ReviewRequestStatus.SUBMITTED.value]
            ),
        )
        .scalar()
        or 0
    )


def conflicts(db: Session, mentor_id: uuid.UUID, student: User) -> bool:
    declared = (
        db.query(ConflictDeclaration)
        .filter(
            ConflictDeclaration.mentor_id == mentor_id,
            ConflictDeclaration.is_active.is_(True),
            or_(
                ConflictDeclaration.student_id == student.id,
                and_(
                    ConflictDeclaration.student_id.is_(None),
                    ConflictDeclaration.branch.is_(None),
                ),
            ),
        )
        .count()
    )
    if declared:
        return True
    blocked = (
        db.query(BlockedPair)
        .filter(
            or_(
                and_(BlockedPair.blocker_id == mentor_id, BlockedPair.blocked_id == student.id),
                and_(BlockedPair.blocker_id == student.id, BlockedPair.blocked_id == mentor_id),
            )
        )
        .count()
    )
    return bool(blocked)


# --------------------------------------------------------------------------- #
# Triage
# --------------------------------------------------------------------------- #
def should_create_request(db: Session, interview: Interview, *, requested: bool) -> str | None:
    """Only three cases: flagged/disputed, milestone, or student request."""
    if requested:
        return "requested"
    if interview.needs_review or interview.variance_flag or interview.disputed:
        return "flagged"
    completed = (
        db.query(func.count(Interview.id))
        .filter(
            Interview.user_id == interview.user_id,
            Interview.status == InterviewStatus.COMPLETED.value,
        )
        .scalar()
        or 0
    )
    if completed and completed % MILESTONE_EVERY == 0:
        return "milestone"
    return None


def request_review(
    db: Session, user: User, interview: Interview, *, reason: str, share_consent: bool
) -> ReviewRequest:
    from app.core.flags import is_enabled

    if not is_enabled("HUMAN_MOCK_ENABLED"):
        raise NotFoundError()
    if not share_consent:
        raise ApiError(
            422,
            "Sharing your transcript with a mentor needs your explicit consent.",
            "consent_required",
        )
    consent.record(db, user, "mentor_sharing", True, source="review_request")
    existing = (
        db.query(ReviewRequest)
        .filter(
            ReviewRequest.interview_id == interview.id,
            ReviewRequest.status.in_(
                [ReviewRequestStatus.QUEUED.value, ReviewRequestStatus.ASSIGNED.value]
            ),
        )
        .one_or_none()
    )
    if existing is not None:
        return existing
    raw_token = secrets.token_urlsafe(32)
    row = ReviewRequest(
        college_id=user.college_id,
        interview_id=interview.id,
        student_id=user.id,
        reason=reason,
        status=ReviewRequestStatus.QUEUED.value,
        language=interview.language or "en",
        branch=user.branch,
        access_token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
        expires_at=datetime.now(UTC) + timedelta(days=REVIEW_TTL_DAYS),
        student_consent_at=datetime.now(UTC),
    )
    db.add(row)
    db.flush()
    assign(db, row, student=user)
    db.commit()
    return row


def assign(db: Session, request: ReviewRequest, *, student: User) -> bool:
    candidates = eligible_mentors(
        db, college_id=request.college_id, language=request.language, branch=request.branch
    )
    candidates = [m for m in candidates if not conflicts(db, m.id, student)]
    if not candidates:
        return False
    # Deterministic rotation: lowest load, then oldest created_at.
    mentor = sorted(candidates, key=lambda m: (weekly_load(db, m.id), m.created_at))[0]
    request.mentor_id = mentor.id
    request.status = ReviewRequestStatus.ASSIGNED.value
    request.mentor_assigned_at = datetime.now(UTC)
    db.flush()
    return True


def queue_estimate(db: Session, college_id: uuid.UUID) -> dict[str, Any]:
    queued = (
        db.query(func.count(ReviewRequest.id))
        .filter(
            ReviewRequest.college_id == college_id,
            ReviewRequest.status == ReviewRequestStatus.QUEUED.value,
        )
        .scalar()
        or 0
    )
    mentors = (
        db.query(func.count(MentorProfile.id))
        .filter(
            MentorProfile.college_id == college_id,
            MentorProfile.verification_status == "approved",
        )
        .scalar()
        or 0
    )
    hours = round(queued * 0.5, 1) if mentors else None
    return {"queued": queued, "mentors": mentors, "estimated_wait_hours": hours}


# --------------------------------------------------------------------------- #
# Mentor review (blind)
# --------------------------------------------------------------------------- #
def _assert_accessible(db: Session, request: ReviewRequest, mentor: User) -> None:
    # A queued request has no owner yet; never fall open because both sides are None.
    if request.mentor_id is None or request.mentor_id != mentor.id:
        raise ForbiddenError("This review is not assigned to you")
    if request.status != ReviewRequestStatus.ASSIGNED.value:
        raise ApiError(409, "This review is closed", "review_closed")
    if request.expires_at is not None:
        expires = (
            request.expires_at
            if request.expires_at.tzinfo
            else request.expires_at.replace(tzinfo=UTC)
        )
        if expires < datetime.now(UTC):
            request.status = ReviewRequestStatus.EXPIRED.value
            db.commit()
            raise ApiError(410, "This review link has expired", "review_expired")


def mentor_view(db: Session, request_id: uuid.UUID, mentor: User) -> dict[str, Any]:
    """Everything the mentor needs and NOTHING about the AI score."""
    request = db.get(ReviewRequest, request_id)
    if request is None or request.college_id != mentor.college_id:
        raise NotFoundError("Review not found")
    _assert_accessible(db, request, mentor)
    interview = db.get(Interview, request.interview_id)
    student = db.get(User, request.student_id)
    turns = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == request.interview_id)
        .order_by(InterviewTurn.idx.asc())
        .all()
    )
    resume = db.get(Resume, interview.resume_id) if interview and interview.resume_id else None
    rubric = {
        "version": interview.rubric_version if interview else "v2",
        "criteria": _rubric_criteria(db, request.college_id, interview),
    }
    audit.log(
        db,
        actor=mentor,
        action="mentor.view_transcript",
        subject_kind="review_request",
        subject_id=request.id,
        meta={"weights": rubric_weights([dict(c) for c in rubric["criteria"]])},  # type: ignore[arg-type]
    )
    db.commit()
    return {
        "request_id": request.id,
        "interview_id": request.interview_id,
        "student_name": student.name if student else "Student",
        "branch": request.branch,
        "role": interview.role if interview else "swe",
        "language": request.language,
        "rubric": rubric,
        "transcript": [
            {
                "idx": turn.idx,
                "round": turn.round,
                "speaker": turn.speaker,
                "content": turn.content,
            }
            for turn in turns
        ],
        # Only what the student agreed to share; no contact details.
        "resume_excerpt": (resume.raw_text[:2500] if resume else ""),
        "expires_at": request.expires_at,
    }


def _rubric_criteria(db: Session, college_id: uuid.UUID, interview: Interview | None) -> list[dict]:
    from app.services.defaults import rubric_for_version

    version = interview.rubric_version if interview else "v2"
    row = rubric_for_version(db, college_id, version)
    return [dict(c) for c in row.criteria]  # type: ignore[misc]


def submit_human_score(
    db: Session,
    request_id: uuid.UUID,
    mentor: User,
    *,
    criteria: list[dict[str, Any]],
    comments: str,
) -> HumanScore:
    request = db.get(ReviewRequest, request_id)
    if request is None or request.college_id != mentor.college_id:
        raise NotFoundError("Review not found")
    _assert_accessible(db, request, mentor)
    human = _store_human(
        db,
        request=request,
        mentor=mentor,
        criteria=criteria,
        comments=comments,
        source="mentor",
        counts=False,
        source_flag=True,
    )
    request.status = ReviewRequestStatus.SUBMITTED.value
    request.submitted_at = datetime.now(UTC)
    _flag_disagreement(db, request)
    audit.log(
        db,
        actor=mentor,
        action="mentor.submit_score",
        subject_kind="review_request",
        subject_id=request.id,
        meta={"criteria": len(criteria)},
    )
    db.commit()
    return human


def _store_human(
    db: Session,
    *,
    request: ReviewRequest,
    mentor: User | None,
    criteria: list[dict[str, Any]],
    comments: str,
    source: str,
    counts: bool,
    source_flag: bool,
    subject_id: uuid.UUID | None = None,
) -> HumanScore:
    from app.models.enums import HumanScoreSource

    interview = db.get(Interview, request.interview_id) if request.interview_id else None
    rubric_version = interview.rubric_version if interview else "v2"
    if source == "peer":
        # Peer rounds use the short practice sheet, scored with default weights.
        rubric = [dict(c) for c in PEER_CRITERIA]
    else:
        rubric = _rubric_criteria(db, request.college_id, interview)
    weights = rubric_weights([dict(c) for c in rubric])  # type: ignore[arg-type]
    cleaned = []
    for item in criteria:
        key = str(item.get("key", "")).strip()
        if key not in weights:
            continue
        try:
            score = int(item.get("score", 0))
        except (TypeError, ValueError):
            continue
        cleaned.append(
            {
                "key": key,
                "label": str(item.get("label", key)),
                "weight": weights[key],
                "score": max(0, min(10, score)),
                "note": str(item.get("note", ""))[:800],
                "evidence": str(item.get("evidence", ""))[:400],
            }
        )
    if not cleaned:
        raise ApiError(422, "Provide at least one valid rubric score", "invalid_criteria")
    overall = round(
        sum(float(str(c["score"])) / 10 * float(str(c["weight"])) * 100 for c in cleaned),
        1,
    )
    row = HumanScore(
        college_id=request.college_id,
        interview_id=request.interview_id,
        subject_id=subject_id,
        review_request_id=request.id,
        student_id=request.student_id,
        rater_id=mentor.id if mentor else None,
        source=source if source_flag else HumanScoreSource.PEER.value,
        blind=True,
        rubric_version=rubric_version,
        criteria=cleaned,
        overall=overall,
        comments=comments[:4000],
        counts_toward_readiness=counts,
    )
    db.add(row)
    db.flush()
    return row


def _flag_disagreement(db: Session, request: ReviewRequest) -> None:
    ai = (
        db.query(InterviewScore)
        .filter(InterviewScore.interview_id == request.interview_id)
        .one_or_none()
    )
    human = (
        db.query(HumanScore)
        .filter(HumanScore.review_request_id == request.id, HumanScore.source != "peer")
        .order_by(HumanScore.created_at.desc())
        .first()
    )
    if ai is None or human is None or human.overall is None:
        return
    if abs(float(ai.overall) - float(human.overall)) > DISAGREEMENT_THRESHOLD:
        request.disagreement_flag = True
        interview = db.get(Interview, request.interview_id)
        if interview is not None:
            interview.needs_review = True


def reveal(db: Session, request: ReviewRequest, *, student: User) -> dict[str, Any]:
    if request.student_id != student.id:
        raise ForbiddenError("Not your review")
    if request.status != ReviewRequestStatus.SUBMITTED.value:
        raise ApiError(409, "Your mentor is still reviewing this interview", "review_pending")
    ai_row = (
        db.query(InterviewScore)
        .filter(InterviewScore.interview_id == request.interview_id)
        .one_or_none()
    )
    human_rows = (
        db.query(HumanScore)
        .filter(HumanScore.review_request_id == request.id)
        .order_by(HumanScore.created_at.asc())
        .all()
    )
    return {
        "ai": {
            "overall": ai_row.overall if ai_row else None,
            "criteria": ai_row.medians if ai_row else [],
            "rubric_version": ai_row.rubric_version if ai_row else "",
        },
        "human": [
            {
                "source": row.source,
                "overall": row.overall,
                "criteria": row.criteria,
                "comments": row.comments,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in human_rows
        ],
        "disagreement": request.disagreement_flag,
    }


def rate_mentor(
    db: Session, request: ReviewRequest, student: User, *, usefulness: int, comment: str
) -> MentorRating:
    if request.student_id != student.id:
        raise ForbiddenError("Not your review")
    if not (1 <= usefulness <= 5):
        raise ApiError(422, "Usefulness must be between 1 and 5", "invalid_rating")
    row = MentorRating(
        college_id=request.college_id,
        review_request_id=request.id,
        student_id=student.id,
        mentor_id=request.mentor_id or student.id,
        usefulness=usefulness,
        comment=comment[:1000],
    )
    request.student_rating = usefulness
    request.student_feedback = comment[:1000]
    db.add(row)
    mentor_user = db.get(User, request.mentor_id) if request.mentor_id else None
    profile = profile_for(db, mentor_user) if mentor_user else None
    if profile is not None:
        total = profile.rating_avg * profile.rating_count + usefulness
        profile.rating_count += 1
        profile.rating_avg = round(total / profile.rating_count, 2)
    db.commit()
    return row


def request_second_score(db: Session, request: ReviewRequest, *, actor: User) -> ReviewRequest:
    """Double-scoring a sample of reviews: assign a second mentor, still blind."""
    candidates = eligible_mentors(
        db, college_id=request.college_id, language=request.language, branch=request.branch
    )
    candidates = [m for m in candidates if m.id != request.mentor_id]
    if not candidates:
        raise ApiError(409, "No second mentor is available", "no_mentor")
    second = sorted(candidates, key=lambda m: (weekly_load(db, m.id), m.created_at))[0]
    request.second_mentor_id = second.id
    audit.log(
        db,
        actor=actor,
        action="review.double_score",
        subject_kind="review_request",
        subject_id=request.id,
        meta={"mentor": str(second.id)},
    )
    db.commit()
    return request


# --------------------------------------------------------------------------- #
# Peer rounds (2D)
# --------------------------------------------------------------------------- #
def _same_college(db: Session, user: User, email: str) -> User:
    partner = (
        db.query(User)
        .filter(
            User.college_id == user.college_id,
            func.lower(User.email) == email.lower(),
            User.role == Role.STUDENT.value,
        )
        .one_or_none()
    )
    if partner is None:
        raise NotFoundError("No student at your college matches that email")
    return partner


def _blocked(db: Session, a: uuid.UUID, b: uuid.UUID) -> bool:
    return bool(
        db.query(BlockedPair)
        .filter(
            or_(
                and_(BlockedPair.blocker_id == a, BlockedPair.blocked_id == b),
                and_(BlockedPair.blocker_id == b, BlockedPair.blocked_id == a),
            )
        )
        .count()
    )


def _recent_partner(db: Session, user_id: uuid.UUID, partner_id: uuid.UUID, days: int = 30) -> bool:
    since = datetime.now(UTC) - timedelta(days=days)
    return bool(
        db.query(PeerRound)
        .filter(
            PeerRound.completed_at >= since,
            or_(
                and_(PeerRound.host_id == user_id, PeerRound.partner_id == partner_id),
                and_(PeerRound.host_id == partner_id, PeerRound.partner_id == user_id),
            ),
        )
        .count()
    )


def invite_peer(
    db: Session, user: User, *, email: str, track_slug: str, language: str
) -> PeerRound:
    partner = _same_college(db, user, email)
    if partner.id == user.id:
        raise ApiError(422, "Invite a classmate, not yourself", "self_invite")
    if _blocked(db, user.id, partner.id):
        raise ApiError(403, "You cannot invite this student", "blocked")
    row = PeerRound(
        college_id=user.college_id,
        host_id=user.id,
        partner_id=partner.id,
        status="matched",
        track_slug=track_slug,
        language=language,
    )
    db.add(row)
    db.flush()
    _populate_cards(db, row, partner)
    db.commit()
    return row


def join_pool(db: Session, user: User, *, track_slug: str, language: str) -> PeerRound:
    """Match with a waiting student from the same college; never cross-college."""
    waiting = (
        db.query(PeerRound)
        .filter(
            PeerRound.college_id == user.college_id,
            PeerRound.status == "invited",
            PeerRound.partner_id.is_(None),
            PeerRound.host_id != user.id,
            PeerRound.track_slug == track_slug,
            PeerRound.language == language,
        )
        .order_by(PeerRound.created_at.asc())
        .first()
    )
    if waiting is not None:
        if _blocked(db, user.id, waiting.host_id) or _recent_partner(db, user.id, waiting.host_id):
            waiting.status = "expired"
            db.flush()
            return join_pool(db, user, track_slug=track_slug, language=language)
        waiting.partner_id = user.id
        waiting.status = "matched"
        partner = db.get(User, waiting.host_id)
        if partner is not None:
            _populate_cards(db, waiting, partner)
        db.commit()
        return waiting
    row = PeerRound(
        college_id=user.college_id,
        host_id=user.id,
        partner_id=None,
        status="invited",
        track_slug=track_slug,
        language=language,
    )
    db.add(row)
    db.commit()
    return row


def _populate_cards(db: Session, round_row: PeerRound, partner: User) -> None:
    """Question cards generated from the partner's resume and chosen track."""
    from app.schemas.ai import QuestionCardsAI
    from app.services.llm.client import LLMClient
    from app.services.safety import fence_untrusted

    resume = (
        db.query(Resume)
        .filter(Resume.user_id == partner.id, Resume.college_id == partner.college_id)
        .order_by(Resume.created_at.desc())
        .first()
    )
    projects = (
        [p.get("name", "") for p in (resume.parsed_data.get("projects") or [])[:3]]
        if resume
        else []
    )
    try:
        llm = LLMClient(db, partner, feature="question_cards")
        cards, _ = llm.structured(
            "question_cards",
            {
                "project_names": projects,
                "track": round_row.track_slug,
                "language": round_row.language,
                "resume_block": fence_untrusted(
                    "RESUME", resume.raw_text[:6000] if resume else "No resume", max_chars=6000
                ),
            },
            QuestionCardsAI,
            retries=0,
        )
        round_row.cards = [card.model_dump() for card in cards.cards]
    except Exception:
        db.rollback()
        round_row.cards = [
            {
                "question": "Walk me through your strongest project.",
                "intent": "ownership",
                "difficulty": "medium",
            }
        ]
    round_row.rubric_sheet = [dict(c) for c in PEER_CRITERIA]
    round_row.status = "card_ready"


def peer_feedback(
    db: Session, round_row: PeerRound, user: User, *, ratings: list[dict[str, Any]], comment: str
) -> PeerRound:
    if user.id not in {round_row.host_id, round_row.partner_id}:
        raise ForbiddenError("Not your peer round")
    payload = {"ratings": ratings, "comment": comment[:2000]}
    if user.id == round_row.host_id:
        round_row.host_feedback = payload
    else:
        round_row.partner_feedback = payload
    if round_row.host_feedback and round_row.partner_feedback:
        round_row.status = "completed"
        round_row.completed_at = datetime.now(UTC)
    db.commit()
    return round_row


def peer_human_score(
    db: Session, round_row: PeerRound, rater: User, ratings: list[dict]
) -> HumanScore:
    """Peer scores are stored for the student's own practice view only."""
    target = round_row.partner_id if rater.id == round_row.host_id else round_row.host_id
    review = ReviewRequest(
        college_id=round_row.college_id,
        interview_id=round_row.interview_id,
        student_id=target or rater.id,
        reason="peer",
        status=ReviewRequestStatus.SUBMITTED.value,
        language=round_row.language,
        branch=None,
    )
    db.add(review)
    db.flush()
    return _store_human(
        db,
        request=review,
        mentor=rater,
        criteria=ratings,
        comments="Peer practice round",
        source="peer",
        counts=False,
        source_flag=False,
        subject_id=round_row.id,
    )


# --------------------------------------------------------------------------- #
# Live sessions (2D)
# --------------------------------------------------------------------------- #
def create_slot(db: Session, mentor: User, payload: Any) -> MentorSlot:
    profile = profile_for(db, mentor)
    if profile is None or profile.verification_status != "approved":
        raise ForbiddenError("Only approved mentors can publish slots")
    starts = payload.starts_at
    if starts.tzinfo is None:
        starts = starts.replace(tzinfo=UTC)
    slot = MentorSlot(
        college_id=mentor.college_id,
        mentor_id=mentor.id,
        starts_at=starts,
        ends_at=starts + timedelta(minutes=payload.minutes),
        languages=payload.languages,
        branches=payload.branches,
    )
    db.add(slot)
    db.commit()
    return slot


def credits_for(db: Session, user: User) -> SessionCredit:
    period = datetime.now(UTC).strftime("%Y-%m")
    row = db.query(SessionCredit).filter(SessionCredit.user_id == user.id).one_or_none()
    if row is None:
        row = SessionCredit(college_id=user.college_id, user_id=user.id, credits=3, period=period)
        db.add(row)
        db.flush()
    elif row.period != period:
        row.period = period
        row.credits = 3
        row.strikes = 0
        db.flush()
    return row


def book(db: Session, user: User, payload: Any) -> SessionBooking:
    credit = credits_for(db, user)
    if credit.credits <= 0:
        raise ApiError(409, "No live-session credits left this month", "no_credits")
    slot = (
        db.query(MentorSlot)
        .filter(MentorSlot.id == payload.slot_id, MentorSlot.college_id == user.college_id)
        .with_for_update()
        .one_or_none()
    )
    if slot is None:
        raise NotFoundError("Slot not found")
    taken = (
        db.query(SessionBooking)
        .filter(
            SessionBooking.slot_id == slot.id,
            SessionBooking.status.in_(("booked", "rescheduled", "completed")),
        )
        .with_for_update()
        .count()
    )
    if taken or not slot.is_open:
        raise ApiError(409, "That slot was just booked by someone else", "slot_taken")
    mentor_user = db.get(User, slot.mentor_id)
    profile = profile_for(db, mentor_user) if mentor_user else None
    if profile is None or profile.is_suspended:
        raise ApiError(409, "This mentor is unavailable", "mentor_unavailable")
    if _blocked(db, user.id, slot.mentor_id):
        raise ApiError(403, "You cannot book this mentor", "blocked")
    from app.providers.meeting import get_meeting_provider

    link = get_meeting_provider().create_link(
        title=f"PlaceMate mock interview ({user.id})",
        starts_at=slot.starts_at.isoformat(),
    )
    booking = SessionBooking(
        college_id=user.college_id,
        slot_id=slot.id,
        student_id=user.id,
        mentor_id=slot.mentor_id,
        status="booked",
        meeting_url=link.url,
        timezone=payload.timezone,
        recording_consent=bool(payload.recording_consent),
    )
    db.add(booking)
    credit.credits -= 1
    db.commit()
    return booking


def mark_no_show(db: Session, booking: SessionBooking, *, by: str, actor: User) -> SessionBooking:
    credit = (
        db.query(SessionCredit).filter(SessionCredit.user_id == booking.student_id).one_or_none()
    )
    if by == "student":
        booking.status = "no_show_student"
        if credit is not None:
            credit.strikes += 1
    else:
        booking.status = "no_show_mentor"
        if credit is not None:
            credit.credits += 1
    audit.log(
        db,
        actor=actor,
        action="booking.no_show",
        subject_kind="booking",
        subject_id=booking.id,
        meta={"by": by},
    )
    db.commit()
    return booking


def cancel(
    db: Session, booking: SessionBooking, *, actor: User, reason: str, by_student: bool
) -> SessionBooking:
    booking.status = "cancelled"
    booking.cancellation_reason = reason[:1000]
    credit = (
        db.query(SessionCredit).filter(SessionCredit.user_id == booking.student_id).one_or_none()
    )
    if by_student and credit is not None:
        credit.credits += 1
    db.commit()
    return booking


def report_conduct(db: Session, user: User, payload: Any) -> ConductReport:
    row = ConductReport(
        college_id=user.college_id,
        reporter_id=user.id,
        reported_id=payload.reported_id,
        session_kind=payload.session_kind,
        session_id=payload.session_id,
        reason=payload.reason,
        detail=payload.detail,
    )
    db.add(row)
    audit.log(
        db,
        actor=user,
        action="conduct.report",
        subject_kind="user",
        subject_id=payload.reported_id,
        meta={"reason": payload.reason[:60]},
    )
    db.commit()
    return row


def block(db: Session, user: User, other_id: uuid.UUID) -> BlockedPair:
    row = BlockedPair(
        college_id=user.college_id,
        blocker_id=user.id,
        blocked_id=other_id,
    )
    db.add(row)
    db.commit()
    return row


# --------------------------------------------------------------------------- #
# Admin metrics
# --------------------------------------------------------------------------- #
def mentor_agreement(db: Session, mentor_id: uuid.UUID) -> dict[str, Any]:
    """Agreement with other mentors on double-scored reviews."""
    rows = (
        db.query(ReviewRequest)
        .filter(
            ReviewRequest.second_mentor_id.isnot(None),
            or_(ReviewRequest.mentor_id == mentor_id, ReviewRequest.second_mentor_id == mentor_id),
            ReviewRequest.status == ReviewRequestStatus.SUBMITTED.value,
        )
        .all()
    )
    deltas: list[float] = []
    for request in rows:
        scores = db.query(HumanScore).filter(HumanScore.review_request_id == request.id).all()
        if len(scores) >= 2:
            deltas.append(abs(float(scores[0].overall or 0) - float(scores[1].overall or 0)))
    if not deltas:
        return {"pairs": 0, "mean_delta": None, "agreement": None}
    mean_delta = sum(deltas) / len(deltas)
    return {
        "pairs": len(deltas),
        "mean_delta": round(mean_delta, 2),
        "agreement": round(max(0.0, 1 - mean_delta / 100), 3),
    }
