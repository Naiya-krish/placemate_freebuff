"""Readiness formula (launch L3).

Readiness is an explicitly versioned, componentised coaching signal:

```
components = {
    resume:   latest resume score (0-100),
    interview: mean of the last N interview content scores,
    trend:    change between the first and latest interview,
    aptitude: latest aptitude percentage (Phase 2F),
    coding:   latest coding percentage (Phase 2F),
}
readiness = round(sum(component_value * weight for present components)
                  / sum(weight for present components))
```

Weights live in ``WEIGHTS`` and changing them requires a new
``READINESS_VERSION`` so every stored value stays explainable.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.models.assessment import Assessment, AssessmentAttempt
from app.models.compliance import ReadinessSnapshot
from app.models.enums import InterviewStatus
from app.models.interview import Interview
from app.models.resume import ResumeAnalysis
from app.models.user import User

READINESS_VERSION = "readiness-v2"
WEIGHTS: dict[str, float] = {
    "resume": 0.25,
    "interview": 0.55,
    "aptitude": 0.12,
    "coding": 0.08,
}
TREND_WEIGHT = 0.05  # folded into the interview component, not a separate summand
READY_THRESHOLD = 70
BANDS = [
    (85, "exceptional"),
    (70, "interview-ready"),
    (55, "building"),
    (35, "warming-up"),
    (0, "starting"),
]


@dataclass
class ReadinessResult:
    value: int
    band: str
    components: dict[str, Any] = field(default_factory=dict)
    formula_version: str = READINESS_VERSION
    used_weights: dict[str, float] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "band": self.band,
            "components": self.components,
            "formula_version": self.formula_version,
            "weights": self.used_weights,
            "ready_threshold": READY_THRESHOLD,
        }


def band_for(value: int) -> str:
    for threshold, name in BANDS:
        if value >= threshold:
            return name
    return "starting"


def _interview_component(db: Session, user: User) -> tuple[float | None, list[float]]:
    rows = (
        db.query(Interview)
        .filter(
            Interview.user_id == user.id,
            Interview.college_id == user.college_id,
            Interview.status == InterviewStatus.COMPLETED.value,
            Interview.overall_score.isnot(None),
            Interview.integrity_level != "low_confidence",
        )
        .order_by(Interview.completed_at.asc())
        .all()
    )
    scores = [float(row.overall_score) for row in rows if row.overall_score is not None]
    if not scores:
        return None, []
    recent = scores[-3:]
    return sum(recent) / len(recent), scores


def _resume_component(db: Session, user: User) -> float | None:
    row = (
        db.query(ResumeAnalysis)
        .filter(ResumeAnalysis.user_id == user.id, ResumeAnalysis.college_id == user.college_id)
        .order_by(ResumeAnalysis.created_at.desc())
        .first()
    )
    return float(row.score) if row else None


def _assessment_component(db: Session, user: User, kind: str) -> float | None:
    row = (
        db.query(AssessmentAttempt)
        .join(Assessment, Assessment.id == AssessmentAttempt.assessment_id)
        .filter(
            AssessmentAttempt.user_id == user.id,
            AssessmentAttempt.college_id == user.college_id,
            AssessmentAttempt.status == "graded",
            Assessment.kind == kind,
        )
        .order_by(AssessmentAttempt.submitted_at.desc())
        .first()
    )
    if row is None or not row.max_score:
        return None
    return round(float(row.score or 0) / float(row.max_score) * 100, 1)


def compute(db: Session, user: User, *, record_snapshot: bool = False) -> ReadinessResult:
    interview, scores = _interview_component(db, user)
    resume = _resume_component(db, user)
    aptitude = _assessment_component(db, user, "aptitude")
    coding = _assessment_component(db, user, "coding")
    trend = 0.0
    if len(scores) >= 2:
        trend = round(scores[-1] - scores[0], 1)

    components: dict[str, Any] = {
        "resume": resume,
        "interview": round(interview, 1) if interview is not None else None,
        "interview_attempts": len(scores),
        "trend": trend,
        "aptitude": aptitude,
        "coding": coding,
        "integrity_excluded": _excluded_count(db, user),
    }
    contributions: list[tuple[float, float]] = []
    weights_used: dict[str, float] = {}
    if resume is not None:
        contributions.append((resume, WEIGHTS["resume"]))
        weights_used["resume"] = WEIGHTS["resume"]
    if interview is not None:
        interview_value = interview + trend * TREND_WEIGHT
        interview_value = max(0.0, min(100.0, interview_value))
        contributions.append((interview_value, WEIGHTS["interview"]))
        weights_used["interview"] = WEIGHTS["interview"]
    if aptitude is not None:
        contributions.append((aptitude, WEIGHTS["aptitude"]))
        weights_used["aptitude"] = WEIGHTS["aptitude"]
    if coding is not None:
        contributions.append((coding, WEIGHTS["coding"]))
        weights_used["coding"] = WEIGHTS["coding"]

    if contributions:
        total_weight = sum(weight for _, weight in contributions)
        value = int(round(sum(score * weight for score, weight in contributions) / total_weight))
    else:
        value = 0
    value = max(0, min(100, value))
    result = ReadinessResult(
        value=value,
        band=band_for(value),
        components=components,
        used_weights=weights_used,
    )
    if record_snapshot:
        db.add(
            ReadinessSnapshot(
                college_id=user.college_id,
                user_id=user.id,
                value=value,
                formula_version=READINESS_VERSION,
                components=components,
            )
        )
        db.flush()
    return result


def _excluded_count(db: Session, user: User) -> int:
    return (
        db.query(Interview)
        .filter(
            Interview.user_id == user.id,
            Interview.college_id == user.college_id,
            Interview.integrity_level == "low_confidence",
        )
        .count()
    )


def for_snapshot(db: Session, user_id: uuid.UUID) -> int | None:
    row = (
        db.query(ReadinessSnapshot)
        .filter(ReadinessSnapshot.user_id == user_id)
        .order_by(ReadinessSnapshot.created_at.desc())
        .first()
    )
    return row.value if row else None
