"""Default rubrics, role mappings, languages and shared constants."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.rubric import RubricVersion

DEFAULT_RUBRIC_VERSION = "v2"
DEFAULT_RUBRIC_LABEL = "PlaceMate standard rubric v2"

# v1 is kept for historical scores. Existing rows keep their ``rubric_version``.
RUBRIC_V1_CRITERIA: list[dict[str, object]] = [
    {
        "key": "clarity",
        "label": "Clarity",
        "weight": 0.18,
        "description": "Answers are structured, concise and easy to follow; claims are understandable without jargon.",
    },
    {
        "key": "technical_depth",
        "label": "Technical depth",
        "weight": 0.24,
        "description": "Explains mechanisms, constraints and trade-offs at the right level for the target role.",
    },
    {
        "key": "problem_solving",
        "label": "Problem solving",
        "weight": 0.22,
        "description": "Shows a reasoned approach, considers alternatives and validates the outcome with evidence.",
    },
    {
        "key": "communication",
        "label": "Communication",
        "weight": 0.16,
        "description": "Listens, answers the question asked and adapts explanations to the interviewer.",
    },
    {
        "key": "role_fit",
        "label": "Role fit",
        "weight": 0.20,
        "description": "Examples and motivations match the target role and its expected responsibilities.",
    },
]

# Launch L0b: "Project ownership" became "Project understanding". A text answer
# cannot prove who wrote the code, so the criterion now scores whether the
# candidate understands the design, trade-offs and metrics of the work.
DEFAULT_CRITERIA: list[dict[str, object]] = [
    {
        "key": "technical_correctness",
        "label": "Technical correctness",
        "weight": 0.30,
        "description": (
            "Facts, definitions, mechanisms and complexity statements are correct and "
            "consistent with how the technology actually works."
        ),
    },
    {
        "key": "project_understanding",
        "label": "Project understanding",
        "weight": 0.25,
        "description": (
            "Explains the design choices, constraints, data and measured outcomes of their own "
            "projects, and stays consistent when probed. Describes understanding, not authorship."
        ),
    },
    {
        "key": "problem_solving",
        "label": "Problem solving",
        "weight": 0.20,
        "description": (
            "Reasons from symptoms to causes, weighs alternatives, validates a fix and names the "
            "trade-off."
        ),
    },
    {
        "key": "communication",
        "label": "Communication",
        "weight": 0.15,
        "description": (
            "Answers the question asked, structures the answer and adapts the explanation to the "
            "interviewer. Content only; accent and register are not scored."
        ),
    },
    {
        "key": "role_fit",
        "label": "Role fit and professionalism",
        "weight": 0.10,
        "description": (
            "Motivation, examples and conduct match the target role and its professional "
            "expectations."
        ),
    },
]

GD_RUBRIC_VERSION = "gd-v1"
GD_CRITERIA: list[dict[str, object]] = [
    {
        "key": "participation",
        "label": "Participation",
        "weight": 0.20,
        "description": "Contributes early, regularly and substantively without dominating.",
    },
    {
        "key": "structure",
        "label": "Structure",
        "weight": 0.20,
        "description": "Points are organised: claim, evidence, conclusion. Builds a line of argument.",
    },
    {
        "key": "listening_relevance",
        "label": "Listening and relevance",
        "weight": 0.25,
        "description": "Responds to what others actually said, stays on topic and builds on points.",
    },
    {
        "key": "balance_of_views",
        "label": "Balance of views",
        "weight": 0.20,
        "description": "Considers counter-arguments fairly and disagrees respectfully.",
    },
    {
        "key": "conclusion",
        "label": "Conclusion",
        "weight": 0.15,
        "description": "Summarises the discussion and helps the group agree on a direction.",
    },
]

ROLE_CODE_MAP = {
    "software engineer": "swe",
    "software developer": "swe",
    "sde": "swe",
    "backend": "swe",
    "frontend": "swe",
    "full stack": "swe",
    "data analyst": "data",
    "data scientist": "data",
    "data engineer": "data",
    "machine learning": "data",
    "ai/ml": "data",
    "product manager": "product",
    "product": "product",
    "business analyst": "product",
    "core electronics": "core",
    "electronics": "core",
    "vlsi": "core",
    "embedded": "core",
    "mechanical": "core",
    "civil": "core",
    "chemical": "core",
    "it services": "swe",
}

SUPPORTED_LANGUAGES = {"en": "English", "hi": "Hindi", "bn": "Bengali"}


def role_code(target_role: str | None) -> str:
    if not target_role:
        return "swe"
    lowered = target_role.lower()
    for key, code in ROLE_CODE_MAP.items():
        if key in lowered:
            return code
    return "swe"


def _criteria_for_version(version: str) -> list[dict[str, object]]:
    return RUBRIC_V1_CRITERIA if version == "v1" else DEFAULT_CRITERIA


def ensure_default_rubric(db: Session, college_id: uuid.UUID) -> RubricVersion:
    existing = (
        db.query(RubricVersion)
        .filter(RubricVersion.college_id == college_id, RubricVersion.is_active.is_(True))
        .order_by(RubricVersion.created_at.desc())
        .first()
    )
    if existing:
        return existing
    return ensure_rubric_version(db, college_id, DEFAULT_RUBRIC_VERSION)


def ensure_rubric_version(
    db: Session, college_id: uuid.UUID, version: str, *, activate: bool = True
) -> RubricVersion:
    existing = (
        db.query(RubricVersion)
        .filter(RubricVersion.college_id == college_id, RubricVersion.version == version)
        .one_or_none()
    )
    if existing:
        if activate and not existing.is_active:
            db.query(RubricVersion).filter(
                RubricVersion.college_id == college_id, RubricVersion.is_active.is_(True)
            ).update({"is_active": False})
            existing.is_active = True
        return existing
    if activate:
        db.query(RubricVersion).filter(
            RubricVersion.college_id == college_id, RubricVersion.is_active.is_(True)
        ).update({"is_active": False})
    rubric = RubricVersion(
        college_id=college_id,
        version=version,
        label=DEFAULT_RUBRIC_LABEL if version != "v1" else "PlaceMate standard rubric v1",
        criteria=_criteria_for_version(version),
        is_active=activate,
    )
    db.add(rubric)
    db.flush()
    return rubric


def active_rubric(db: Session, college_id: uuid.UUID) -> RubricVersion:
    return ensure_default_rubric(db, college_id)


def rubric_for_version(db: Session, college_id: uuid.UUID, version: str) -> RubricVersion:
    row = (
        db.query(RubricVersion)
        .filter(RubricVersion.college_id == college_id, RubricVersion.version == version)
        .one_or_none()
    )
    return row or active_rubric(db, college_id)


def rubric_weights(criteria: list[dict[str, object]]) -> dict[str, float]:
    weights = {str(c["key"]): float(str(c["weight"])) for c in criteria}
    total = sum(weights.values()) or 1.0
    return {key: weight / total for key, weight in weights.items()}


def apply_track_weights(
    criteria: list[dict[str, object]], weights: dict[str, float] | None
) -> list[dict[str, object]]:
    """Keep the rubric structure identical and only swap weights.

    Keys missing from the track variant keep their default weight; the result is
    normalised by :func:`rubric_weights` when the score is computed.
    """
    if not weights:
        return criteria
    out: list[dict[str, object]] = []
    for criterion in criteria:
        item = dict(criterion)
        key = str(item["key"])
        if key in weights and float(weights[key]) >= 0:
            item["weight"] = float(weights[key])
        out.append(item)
    return out
