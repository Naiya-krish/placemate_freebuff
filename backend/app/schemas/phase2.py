"""Request/response contracts for the Phase 2 and launch-track features."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


# --------------------------------------------------------------------------- #
# Consent, privacy, legal
# --------------------------------------------------------------------------- #
class ConsentToggle(BaseModel):
    purpose: str = Field(min_length=3, max_length=60)
    granted: bool
    version: str | None = Field(default=None, max_length=20)
    detail: dict[str, Any] = Field(default_factory=dict)


class ConsentState(BaseModel):
    purposes: dict[str, dict[str, Any]]


class AgeDeclaration(BaseModel):
    date_of_birth: date
    guardian_consent: bool = False


class LegalDocumentOut(ORMModel):
    slug: str
    title: str
    version: str
    body_markdown: str
    draft: bool
    requires_legal_review: bool


class FeedbackCreate(BaseModel):
    kind: Literal["feedback", "bug", "help"] = "feedback"
    page: str = Field(default="", max_length=200)
    message: str = Field(min_length=3, max_length=4000)


# --------------------------------------------------------------------------- #
# Tracks
# --------------------------------------------------------------------------- #
class TrackOut(BaseModel):
    id: str
    slug: str
    name: str
    description: str
    branches: list[str]
    target_roles: list[str]
    dual_track: bool
    sub_tracks: list[dict[str, Any]]
    round_plan: list[dict[str, Any]]
    project_probe_mode: str
    roadmap_role_slug: str | None = None
    resume_rules: list[dict[str, Any]]
    is_active: bool
    rubric_weights: dict[str, float] = Field(default_factory=dict)
    rubric_variant: str = ""
    question_set: str = ""


class TrackCreate(BaseModel):
    slug: str = Field(min_length=2, max_length=60)
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=1000)
    branches: list[str] = Field(default_factory=list)
    target_roles: list[str] = Field(default_factory=list)
    dual_track: bool = False
    sub_tracks: list[dict[str, Any]] = Field(default_factory=list)
    round_plan: list[dict[str, Any]] = Field(
        default_factory=lambda: [{"key": "main", "rounds": ["project", "technical", "hr"]}]
    )
    project_probe_mode: str = "general"
    roadmap_role_slug: str | None = None
    resume_rules: list[dict[str, Any]] = Field(default_factory=list)
    rubric_weights: dict[str, float] = Field(default_factory=dict)


class TrackSelect(BaseModel):
    slug: str = Field(min_length=2, max_length=60)
    sub_track: str | None = Field(default=None, max_length=40)


class BridgeRequest(BaseModel):
    resume_id: uuid.UUID
    track_slug: str = Field(default="core-to-it", max_length=60)
    target_role: str = Field(default="IT services", max_length=80)


class BridgeDraftOut(ORMModel):
    id: uuid.UUID
    resume_id: uuid.UUID
    track_slug: str
    target_role: str
    sections: list[dict[str, Any]]
    gaps: list[dict[str, Any]]
    guard_report: dict[str, Any]
    prompt_version: str
    model: str


# --------------------------------------------------------------------------- #
# Roadmap
# --------------------------------------------------------------------------- #
class RoadmapGenerate(BaseModel):
    role_slug: str | None = Field(default=None, max_length=60)
    daily_minutes: int = Field(default=45, ge=15, le=240)
    deadline: date | None = None
    self_assessment: dict[str, float] = Field(default_factory=dict)


class RoadmapTaskOut(ORMModel):
    id: uuid.UUID
    college_id: uuid.UUID | None = None
    ord: int
    phase: str
    kind: str
    skill_slug: str
    title: str
    detail: str
    minutes: int
    due_date: date | None
    why: str
    ai_generated: bool
    status: str
    completed_at: datetime | None


class RoadmapOut(BaseModel):
    id: uuid.UUID
    role_slug: str
    deadline: date | None
    daily_minutes: int
    planner_version: str
    readiness: int
    confidence: float
    plan: dict[str, Any]
    tasks: list[RoadmapTaskOut]
    skills: list[dict[str, Any]]


class TaskAction(BaseModel):
    status: Literal["pending", "done", "snoozed", "skipped"]
    snooze_days: int = Field(default=1, ge=1, le=30)


# --------------------------------------------------------------------------- #
# Human mock interviews (2C/2D)
# --------------------------------------------------------------------------- #
class MentorProfileOut(ORMModel):
    id: uuid.UUID
    user_id: uuid.UUID
    college_id: uuid.UUID | None = None
    kind: str
    headline: str
    languages: list[str]
    branches: list[str]
    topics: list[str]
    weekly_cap: int
    timezone: str
    verification_status: str
    calibration_passed: bool
    rating_avg: float
    rating_count: int


class MentorApply(BaseModel):
    headline: str = Field(default="", max_length=200)
    kind: Literal["faculty", "senior", "alumnus"] = "faculty"
    languages: list[str] = Field(default_factory=lambda: ["en"])
    branches: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    weekly_cap: int = Field(default=5, ge=1, le=20)
    timezone: str = Field(default="Asia/Kolkata", max_length=64)


class CodeOfConductAccept(BaseModel):
    version: str = Field(default="2026-01", max_length=20)


class CalibrationSubmit(BaseModel):
    answers: list[dict[str, Any]] = Field(min_length=1)


class ReviewRequestCreate(BaseModel):
    interview_id: uuid.UUID
    reason: Literal["requested", "flagged"] = "requested"
    share_consent: bool = True


class ReviewRequestOut(ORMModel):
    id: uuid.UUID
    college_id: uuid.UUID | None = None
    interview_id: uuid.UUID
    student_id: uuid.UUID
    reason: str
    status: str
    mentor_id: uuid.UUID | None
    language: str
    branch: str | None
    expires_at: datetime | None
    submitted_at: datetime | None
    student_consent_at: datetime | None
    disagreement_flag: bool
    student_rating: int | None


class ReviewView(BaseModel):
    """What a mentor sees: transcript + resume only, never the AI score."""

    request_id: uuid.UUID
    interview_id: uuid.UUID
    student_name: str
    branch: str | None
    role: str
    language: str
    rubric: dict[str, Any]
    transcript: list[dict[str, Any]]
    resume_excerpt: str
    expires_at: datetime | None


class BlindScoreSubmit(BaseModel):
    criteria: list[dict[str, Any]] = Field(min_length=1)
    comments: str = Field(default="", max_length=4000)


class RevealOut(BaseModel):
    ai: dict[str, Any]
    human: list[dict[str, Any]]
    disagreement: bool


class MentorRatingIn(BaseModel):
    usefulness: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1000)


class ConflictIn(BaseModel):
    student_id: uuid.UUID | None = None
    branch: str | None = Field(default=None, max_length=60)
    reason: str = Field(default="close_contact", max_length=40)
    note: str = Field(default="", max_length=500)


class PeerInvite(BaseModel):
    partner_email: str
    track_slug: str = "swe"
    language: str = "en"


class PeerMatch(BaseModel):
    track_slug: str = "swe"
    language: str = "en"


class PeerOut(ORMModel):
    id: uuid.UUID
    college_id: uuid.UUID | None = None
    host_id: uuid.UUID
    partner_id: uuid.UUID | None
    status: str
    track_slug: str
    language: str
    cards: list[dict[str, Any]]
    rubric_sheet: list[dict[str, Any]]
    host_feedback: dict[str, Any]
    partner_feedback: dict[str, Any]
    completed_at: datetime | None


class PeerFeedback(BaseModel):
    ratings: list[dict[str, Any]] = Field(default_factory=list)
    comment: str = Field(default="", max_length=2000)


class SlotCreate(BaseModel):
    starts_at: datetime
    minutes: int = Field(default=45, ge=15, le=120)
    languages: list[str] = Field(default_factory=lambda: ["en"])
    branches: list[str] = Field(default_factory=list)


class SlotOut(ORMModel):
    id: uuid.UUID
    college_id: uuid.UUID | None = None
    mentor_id: uuid.UUID
    starts_at: datetime
    ends_at: datetime
    languages: list[str]
    branches: list[str]
    is_open: bool


class BookingCreate(BaseModel):
    slot_id: uuid.UUID
    timezone: str = "Asia/Kolkata"
    interview_id: uuid.UUID | None = None
    recording_consent: bool = False


class BookingOut(ORMModel):
    id: uuid.UUID
    college_id: uuid.UUID | None = None
    slot_id: uuid.UUID
    student_id: uuid.UUID
    mentor_id: uuid.UUID
    status: str
    meeting_url: str
    timezone: str
    recording_consent: bool


class ReportIn(BaseModel):
    reported_id: uuid.UUID
    session_kind: Literal["peer", "live", "mentor"] = "peer"
    session_id: uuid.UUID | None = None
    reason: str = Field(min_length=2, max_length=60)
    detail: str = Field(default="", max_length=2000)


# --------------------------------------------------------------------------- #
# Voice (2E)
# --------------------------------------------------------------------------- #
class VoiceTranscribeIn(BaseModel):
    language: str = "en"
    duration_seconds: float = Field(default=0, ge=0, le=300)
    delivery: dict[str, Any] = Field(default_factory=dict)


class VoiceTranscribeOut(BaseModel):
    text: str
    confidence: float
    low_confidence_spans: list[str]
    language: str
    audio_retained: bool = False


class VoiceSpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    language: str = "en"


# --------------------------------------------------------------------------- #
# Aptitude and coding (2F)
# --------------------------------------------------------------------------- #
class AssessmentCreate(BaseModel):
    kind: Literal["aptitude", "coding"] = "aptitude"
    mode: Literal["practice", "assessment"] = "practice"
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=2000)
    duration_minutes: int = Field(default=30, ge=5, le=180)
    opens_at: datetime | None = None
    closes_at: datetime | None = None
    negative_marking: float = Field(default=0.0, ge=0.0, le=1.0)
    sections: list[dict[str, Any]] = Field(default_factory=list)
    one_at_a_time: bool = False
    allow_back: bool = True
    integrity_enabled: bool = False
    integrity_disclosure: str = Field(default="", max_length=4000)
    student_ids: list[uuid.UUID] = Field(default_factory=list)


class AssessmentOut(BaseModel):
    id: uuid.UUID
    kind: str
    mode: str
    title: str
    description: str
    duration_minutes: int
    opens_at: datetime | None
    closes_at: datetime | None
    negative_marking: float
    one_at_a_time: bool
    allow_back: bool
    integrity_enabled: bool
    integrity_disclosure: str
    is_active: bool


class AttemptQuestion(BaseModel):
    id: str
    section: str
    topic: str
    stem: str
    options: list[str]
    kind: str = "aptitude"


class AttemptOut(BaseModel):
    attempt_id: uuid.UUID
    assessment_id: uuid.UUID
    status: str
    deadline_at: datetime | None
    questions: list[AttemptQuestion]
    answers: dict[str, Any]
    integrity_level: str
    integrity_disclosure: str


class AnswerSubmit(BaseModel):
    question_id: str
    answer: Any
    signals: dict[str, Any] | None = None


class AttemptResultOut(BaseModel):
    attempt_id: uuid.UUID
    status: str
    score: float
    max_score: float
    percent: float
    per_topic: dict[str, Any]
    integrity_level: str
    review: list[dict[str, Any]] = Field(default_factory=list)
    needs_review: bool = False
    disclaimer: str = "Practice guidance, not a hiring decision."


class RunCodeIn(BaseModel):
    problem_id: uuid.UUID
    language: Literal["python", "java", "cpp"] = "python"
    source: str = Field(min_length=1, max_length=60000)
    is_submission: bool = False
    attempt_id: uuid.UUID | None = None


class RunCodeOut(BaseModel):
    verdict: str
    passed: int
    total: int
    runtime_ms: int
    output: str
    error: str
    visible_cases: list[dict[str, Any]] = Field(default_factory=list)


class ExplainIn(BaseModel):
    question: str = Field(max_length=2000)
    answer: str = Field(max_length=6000)
    code: str = Field(default="", max_length=20000)
    language: str = "en"


class ExplainOut(BaseModel):
    questions: list[str]


# --------------------------------------------------------------------------- #
# Integrity (2F2)
# --------------------------------------------------------------------------- #
class IntegritySummary(BaseModel):
    level: str
    reasons: list[str]
    counts: dict[str, int]
    message: str
    contested: bool = False


class ContestIn(BaseModel):
    explanation: str = Field(min_length=3, max_length=2000)


class ReviewDecisionIn(BaseModel):
    decision: Literal["no_concern", "retake", "invalid"]
    reason: str = Field(default="", max_length=2000)


class AccommodationIn(BaseModel):
    signals: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Group discussion (2G)
# --------------------------------------------------------------------------- #
class GDStart(BaseModel):
    topic_id: uuid.UUID | None = None
    language: str = "en"


class GDTurnIn(BaseModel):
    message: str = Field(min_length=1, max_length=1200)


class GDOut(ORMModel):
    id: uuid.UUID
    topic_id: uuid.UUID | None
    status: str
    language: str
    max_turns: int
    turn_count: int
    time_limit_seconds: int
    rubric_scores: list[dict[str, Any]]
    overall_score: float | None
    feedback: dict[str, Any]
    transcript: list[dict[str, Any]]


# --------------------------------------------------------------------------- #
# Dashboards / admin additions (2F, 2H)
# --------------------------------------------------------------------------- #
class ContentReviewAction(BaseModel):
    kind: Literal["question", "resource", "role_profile"]
    subject_id: uuid.UUID
    decision: Literal["approve", "reject", "retire"] = "approve"
    notes: str = Field(default="", max_length=2000)


class CalibrationSetIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    rubric_version: str = Field(default="v2", max_length=32)
    items: list[dict[str, Any]] = Field(default_factory=list)
    pass_threshold: float = Field(default=0.6, ge=0.0, le=1.0)
