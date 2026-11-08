"""Branch tracks (Phase 2B): config-driven, never hard-coded per branch.

A track binds a branch + target role to a question set, a rubric *weight
variant* (structure never changes), extra project-probe depth, resume rules
and, for core branches, a bridge-resume builder.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.errors import ApiError, NotFoundError
from app.models.track import Track, TrackQuestionSet, TrackResumeRule, TrackRubric
from app.models.user import User
from app.services.defaults import role_code

# Seed tracks. Real content is curated by mentors later; these are placeholders
# that are clearly labelled as such in the UI and in the content-gate report.
SEED_TRACKS: list[dict[str, Any]] = [
    {
        "slug": "swe",
        "name": "Software engineering",
        "description": "SDE roles: data structures, system design, project depth.",
        "branches": ["CSE", "IT", "ISE", "MCA", "BCA", "all"],
        "target_roles": ["software engineer", "sde", "backend", "frontend", "full stack"],
        "round_plan": [{"key": "software", "rounds": ["project", "technical", "hr"]}],
        "project_probe_mode": "general",
        "roadmap_role_slug": "software-developer",
        "questions": {
            "technical": [
                "Explain how a hash map handles collisions and what that costs you in practice.",
                "How would you design a rate limiter for a public API? Name the data structures.",
                "Walk me through what happens between typing a URL and seeing the page.",
                "When would you choose a message queue over a direct call, and what breaks first?",
            ],
            "hr": [
                "Tell me about a time you disagreed with a teammate. How did you resolve it?",
                "Describe a deadline you nearly missed. What changed in how you work?",
            ],
        },
        "rubric_weights": {},
        "resume_rules": [
            {"kind": "require", "target": "Projects with a measurable outcome", "detail": ""},
            {"kind": "boost", "target": "Testing or CI evidence", "detail": ""},
        ],
    },
    {
        "slug": "ece-vlsi",
        "name": "ECE — VLSI",
        "description": "VLSI design roles: digital design, timing, verification.",
        "branches": ["ECE", "EEE"],
        "target_roles": ["vlsi", "physical design", "verification", "asic"],
        "dual_track": True,
        "sub_tracks": [
            {"slug": "vlsi", "name": "VLSI", "rounds": ["project", "technical", "hr"]},
            {"slug": "embedded", "name": "Embedded", "rounds": ["project", "technical", "hr"]},
        ],
        "round_plan": [{"key": "vlsi", "rounds": ["project", "technical", "hr"]}],
        "project_probe_mode": "vlsi_embedded",
        "roadmap_role_slug": "vlsi-engineer",
        "questions": {
            "technical": [
                "What is setup and hold time, and what happens when either is violated?",
                "Compare static and dynamic power. Which dominates in a modern SoC, and why?",
                "How does a flip-flop differ from a latch, and where would you use each?",
            ],
            "hr": ["Why VLSI, and what did you do last month to learn more about it?"],
        },
        "rubric_weights": {"technical_correctness": 0.35, "role_fit": 0.10},
        "resume_rules": [
            {"kind": "require", "target": "A design or verification project", "detail": ""}
        ],
    },
    {
        "slug": "ece-embedded",
        "name": "ECE — Embedded",
        "description": "Embedded and firmware roles: C, RTOS, hardware bring-up.",
        "branches": ["ECE", "EEE", "Mechatronics"],
        "target_roles": ["embedded", "firmware", "iot"],
        "round_plan": [{"key": "embedded", "rounds": ["project", "technical", "hr"]}],
        "project_probe_mode": "vlsi_embedded",
        "roadmap_role_slug": "embedded-engineer",
        "questions": {
            "technical": [
                "What is a race condition in firmware, and how do you prevent one?",
                "Compare interrupt-driven and polling designs for a sensor loop.",
                "How do you debug a board that boots but hangs after ten seconds?",
            ],
            "hr": ["Describe a hardware bug you found; how did you isolate it?"],
        },
        "rubric_weights": {"technical_correctness": 0.35},
        "resume_rules": [
            {"kind": "require", "target": "Microcontroller or Linux device project", "detail": ""}
        ],
    },
    {
        "slug": "ai-ds",
        "name": "AI / Data Science",
        "description": "ML and data roles: cleaning, leakage, baselines, metrics, deployment.",
        "branches": ["CSE", "IT", "AIML", "DS", "Maths"],
        "target_roles": ["data scientist", "data analyst", "machine learning", "ml engineer"],
        "round_plan": [{"key": "data", "rounds": ["project", "technical", "hr"]}],
        "project_probe_mode": "ai_ds",
        "roadmap_role_slug": "data-analyst",
        "questions": {
            "technical": [
                "How do you detect data leakage in a machine-learning pipeline?",
                "Why is an accuracy metric misleading on an imbalanced dataset, and what would you use?",
                "Explain bias and variance with an example from your own model.",
                "What does a p-value actually tell you, and what does it not?",
                "How do you validate a model before deploying it?",
            ],
            "hr": ["Describe a model that failed. What did you learn from the data?"],
        },
        "rubric_weights": {"technical_correctness": 0.32, "project_understanding": 0.28},
        "resume_rules": [
            {"kind": "require", "target": "A model with a baseline comparison", "detail": ""}
        ],
    },
    {
        "slug": "core-to-it",
        "name": "Core to IT pivot",
        "description": "Mechanical, civil and chemical graduates moving into IT services.",
        "branches": ["MECH", "CIVIL", "CHEM", "Mechanical", "Civil", "Chemical"],
        "target_roles": ["it services", "software engineer", "graduate engineer trainee"],
        "round_plan": [{"key": "pivot", "rounds": ["project", "technical", "hr"]}],
        "project_probe_mode": "core_to_it",
        "roadmap_role_slug": "it-services-fresher",
        "questions": {
            "technical": [
                "Write the SQL to list the top 5 students by average interview score.",
                "What is a Python function? Show one you have written.",
                "How do you approach an aptitude problem with ratios and percentages?",
            ],
            "hr": [
                "Why are you moving from core engineering into IT?",
                "Which of your core-engineering skills transfers best, and how?",
            ],
        },
        "rubric_weights": {"role_fit": 0.15, "technical_correctness": 0.25},
        "resume_rules": [
            {"kind": "bridge", "target": "Rephrase core work in transferable terms", "detail": ""},
            {"kind": "flag", "target": "Any new IT skill without evidence", "detail": ""},
        ],
    },
]

GD_SEED_TRACK = "general-hr"


def _visible_tracks_query(db: Session, college_id: uuid.UUID) -> Any:
    return db.query(Track).filter(
        Track.is_active.is_(True),
        or_(Track.college_id == college_id, Track.college_id.is_(None)),
    )


def list_tracks(db: Session, college_id: uuid.UUID) -> list[Track]:
    return (
        _visible_tracks_query(db, college_id).order_by(Track.recommendation_priority.desc()).all()
    )


def get_track(db: Session, college_id: uuid.UUID, slug: str) -> Track:
    track = (
        _visible_tracks_query(db, college_id)
        .filter(Track.slug == slug)
        .order_by(Track.college_id.desc())
        .first()
    )
    if track is None:
        raise NotFoundError("Track not found")
    return track


def recommend_track(db: Session, user: User) -> Track | None:
    tracks = list_tracks(db, user.college_id)
    branch = (user.branch or "").strip().lower()
    role = role_code(user.target_role)
    role_text = (user.target_role or "").strip().lower()

    def score(track: Track) -> int:
        branches = [b.lower() for b in (track.branches or [])]
        value = 0
        if branch and branch in branches:
            value += 3
        if "all" in branches:
            value += 1
        if role_text and any(role_text in str(r).lower() for r in (track.target_roles or [])):
            value += 3
        if role and track.roadmap_role_slug and role in track.roadmap_role_slug:
            value += 1
        return value + track.recommendation_priority

    if not tracks:
        return None
    ranked = sorted(tracks, key=score, reverse=True)
    return ranked[0] if score(ranked[0]) > 0 else None


def resolve_track_for_user(db: Session, user: User) -> Track | None:
    if user.track_id:
        track = db.get(Track, user.track_id)
        if track is not None and track.is_active:
            return track
    if user.branch_track:
        try:
            return get_track(db, user.college_id, user.branch_track)
        except NotFoundError:
            pass
    return recommend_track(db, user)


def track_question_set(db: Session, track: Track) -> TrackQuestionSet | None:
    if not track.question_set_id:
        return None
    return db.get(TrackQuestionSet, track.question_set_id)


def track_rubric_variant(db: Session, track: Track) -> TrackRubric | None:
    if not track.rubric_id:
        return None
    return db.get(TrackRubric, track.rubric_id)


def track_rules(db: Session, track: Track) -> list[TrackResumeRule]:
    return (
        db.query(TrackResumeRule)
        .filter(TrackResumeRule.track_id == track.id)
        .order_by(TrackResumeRule.kind.asc())
        .all()
    )


def serialise(track: Track, *, db: Session | None = None) -> dict[str, Any]:
    payload = {
        "id": str(track.id),
        "slug": track.slug,
        "name": track.name,
        "description": track.description,
        "branches": track.branches,
        "target_roles": track.target_roles,
        "dual_track": track.dual_track,
        "sub_tracks": track.sub_tracks,
        "round_plan": track.round_plan,
        "project_probe_mode": track.project_probe_mode,
        "roadmap_role_slug": track.roadmap_role_slug,
        "resume_rules": track.resume_rules,
        "is_active": track.is_active,
    }
    if db is not None:
        variant = track_rubric_variant(db, track)
        payload["rubric_weights"] = variant.weights if variant else {}
        payload["rubric_variant"] = variant.name if variant else ""
        question_set = track_question_set(db, track)
        payload["question_set"] = question_set.name if question_set else ""
    return payload


def validate_rubric_weights(weights: dict[str, float], base_keys: list[str]) -> None:
    unknown = [k for k in weights if k not in base_keys]
    if unknown:
        raise ApiError(422, f"Unknown rubric criteria in weights: {unknown}", "invalid_rubric")
    for key, value in weights.items():
        if not (0 <= float(value) <= 1):
            raise ApiError(422, f"Weight for {key} must be between 0 and 1", "invalid_rubric")


def app_rounds(track: Track) -> list[str]:
    for entry in track.round_plan or []:
        rounds = entry.get("rounds") if isinstance(entry, dict) else None
        if rounds:
            return [str(r) for r in rounds]
    return ["project", "technical", "hr"]


def new_id() -> uuid.UUID:
    return uuid.uuid4()
