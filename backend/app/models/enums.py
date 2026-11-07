from __future__ import annotations

from enum import Enum


class Role(str, Enum):
    STUDENT = "student"
    OFFICER = "officer"
    ADMIN = "admin"
    MENTOR = "mentor"
    FACULTY = "faculty"


class ResumeStatus(str, Enum):
    PARSED = "parsed"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"


class InterviewStatus(str, Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class Round(str, Enum):
    PROJECT = "project"
    TECHNICAL = "technical"
    HR = "hr"


class Speaker(str, Enum):
    INTERVIEWER = "interviewer"
    CANDIDATE = "candidate"
    SYSTEM = "system"


ROUND_ORDER: list[Round] = [Round.PROJECT, Round.TECHNICAL, Round.HR]
ROUND_TITLES: dict[str, str] = {
    Round.PROJECT.value: "Project deep-dive",
    Round.TECHNICAL.value: "Technical basics",
    Round.HR.value: "HR & behavioural",
}


class InterviewMode(str, Enum):
    TEXT = "text"
    VOICE = "voice"


class QuestionStatus(str, Enum):
    DRAFT = "draft"
    REVIEWED = "reviewed"
    FLAGGED = "flagged"
    RETIRED = "retired"


class ReviewRequestStatus(str, Enum):
    QUEUED = "queued"
    ASSIGNED = "assigned"
    SUBMITTED = "submitted"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class ReviewReason(str, Enum):
    FLAGGED = "flagged"
    MILESTONE = "milestone"
    REQUESTED = "requested"
    DISPUTE = "dispute"
    LIVE_SESSION = "live_session"


class HumanScoreSource(str, Enum):
    MENTOR = "mentor"
    PEER = "peer"
    FACULTY = "faculty"
    LIVE_SESSION = "live_session"


class IntegrityLevel(str, Enum):
    CLEAN = "clean"
    REVIEW = "review"
    LOW_CONFIDENCE = "low_confidence"


class AssessmentMode(str, Enum):
    PRACTICE = "practice"
    ASSESSMENT = "assessment"


class AttemptStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    GRADED = "graded"
    ABANDONED = "abandoned"


class BookingStatus(str, Enum):
    BOOKED = "booked"
    RESCHEDULED = "rescheduled"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    NO_SHOW_STUDENT = "no_show_student"
    NO_SHOW_MENTOR = "no_show_mentor"


class PeerRoundStatus(str, Enum):
    INVITED = "invited"
    MATCHED = "matched"
    CARD_READY = "card_ready"
    IN_PROGRESS = "in_progress"
    FEEDBACK_PENDING = "feedback_pending"
    COMPLETED = "completed"
    DECLINED = "declined"
    EXPIRED = "expired"


class RoadmapTaskKind(str, Enum):
    LEARN = "learn"
    PRACTISE = "practise"
    TEST = "test"
    BUILD = "build"
    MOCK = "mock"
    REVIEW = "review"


class RoadmapPhase(str, Enum):
    FOUNDATIONS = "foundations"
    CORE = "core"
    PROJECTS = "projects"
    PRACTICE = "practice"
    POLISH = "polish"


LANGUAGES: dict[str, str] = {
    "en": "English",
    "hi": "Hindi",
    "bn": "Bengali",
}
