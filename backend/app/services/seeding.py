"""Idempotent Phase 2 seed content: tracks, roadmap roles, resources, questions,
aptitude, coding, GD topics and a mentor account.

Every seeded question is ``status="draft"`` with ``source="seed-placeholder"``
so the content gate can list it. Nothing here is presented as mentor-reviewed.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.assessment import AptitudeQuestion, CodingProblem, GDTopic, TestCase
from app.models.enums import QuestionStatus, Role
from app.models.human import MentorCalibrationSet, MentorProfile
from app.models.question import QuestionBank
from app.models.roadmap import (
    LearningResource,
    RoleProfile,
    RoleSkill,
    Skill,
    SkillPrerequisite,
)
from app.models.track import Track, TrackQuestionSet, TrackRubric
from app.models.user import College, User
from app.services.content import (
    SEED_APTITUDE,
    SEED_CODING,
    SEED_GD_TOPICS,
    SEED_QUESTIONS,
    SEED_RESOURCES,
    SEED_ROLES,
)
from app.services.embeddings import embed_text
from app.services.tracks import SEED_TRACKS

MENTOR_PASSWORD = "Demo@1234"


def seed_questions(db: Session, college: College | None = None) -> int:
    """Insert global questions if they are missing. Returns rows created."""
    existing = {q.prompt for q in db.query(QuestionBank.prompt).all()}
    created = 0
    for item in SEED_QUESTIONS:
        if item["prompt"] in existing:
            continue
        db.add(
            QuestionBank(
                college_id=None,
                role=item["role"],
                topic=item["topic"],
                difficulty=item["difficulty"],
                prompt=item["prompt"],
                ideal_answer=item["ideal_answer"],
                key_points=item["key_points"],
                reference_key_points=item.get("reference_key_points", item["key_points"]),
                status=QuestionStatus.DRAFT.value,
                source="seed-placeholder",
                embedding=embed_text(item["prompt"] + " " + " ".join(item["key_points"])),
            )
        )
        created += 1
    db.flush()
    return created


def seed_tracks(db: Session, college: College) -> list[Track]:
    tracks: list[Track] = []
    for spec in SEED_TRACKS:
        track = (
            db.query(Track)
            .filter(Track.college_id == college.id, Track.slug == spec["slug"])
            .one_or_none()
        )
        if track is None:
            track = Track(
                college_id=college.id,
                slug=spec["slug"],
                name=spec["name"],
                description=spec["description"],
                branches=spec["branches"],
                target_roles=spec["target_roles"],
                dual_track=spec.get("dual_track", False),
                sub_tracks=spec.get("sub_tracks", []),
                round_plan=spec["round_plan"],
                project_probe_mode=spec.get("project_probe_mode", "general"),
                roadmap_role_slug=spec.get("roadmap_role_slug"),
                resume_rules=spec.get("resume_rules", []),
                is_active=True,
            )
            db.add(track)
            db.flush()
        # Question set per track (technical + hr prompts become college-scoped rows)
        if not track.question_set_id:
            question_set = TrackQuestionSet(
                college_id=college.id,
                name=f"{spec['name']} question set",
                description="Placement-practice questions for this track.",
                source_note="Seeded placeholder. Mentors must review before assessment use.",
                items={
                    section: prompts for section, prompts in (spec.get("questions") or {}).items()
                },
            )
            db.add(question_set)
            db.flush()
            track.question_set_id = question_set.id
        if not track.rubric_id and spec.get("rubric_weights"):
            variant = TrackRubric(
                college_id=college.id,
                name=f"{spec['name']} weights",
                base_version="v2",
                weights=spec["rubric_weights"],
                notes="Structure is identical to the standard rubric; only weights change.",
            )
            db.add(variant)
            db.flush()
            track.rubric_id = variant.id
        tracks.append(track)
    db.commit()
    return tracks


def seed_roadmap(db: Session, college: College) -> dict[str, int]:
    skills_by_slug: dict[str, Skill] = {
        s.slug: s for s in db.query(Skill).filter(Skill.college_id == college.id).all()
    }
    role_by_slug: dict[str, RoleProfile] = {
        r.slug: r for r in db.query(RoleProfile).filter(RoleProfile.college_id == college.id).all()
    }
    resource_count = 0
    for spec in SEED_ROLES:
        # Create skills first (global definitions for this college).
        for skill_spec in spec["skills"]:
            if skill_spec["slug"] not in skills_by_slug:
                skill = Skill(
                    college_id=college.id,
                    slug=skill_spec["slug"],
                    name=skill_spec["name"],
                    level=int(skill_spec["level"]),
                    importance=float(skill_spec["importance"]),
                    question_bank_topics=[spec["role_code"], "general"],
                )
                db.add(skill)
                db.flush()
                skills_by_slug[skill_spec["slug"]] = skill
        role = role_by_slug.get(spec["slug"])
        if role is None:
            role = RoleProfile(
                college_id=college.id,
                slug=spec["slug"],
                name=spec["name"],
                role_code=spec["role_code"],
                summary=spec["summary"],
                branches=spec["branches"],
                is_active=True,
            )
            db.add(role)
            db.flush()
            role_by_slug[spec["slug"]] = role
        for skill_spec in spec["skills"]:
            skill = skills_by_slug[skill_spec["slug"]]
            exists = (
                db.query(RoleSkill)
                .filter(RoleSkill.role_id == role.id, RoleSkill.skill_id == skill.id)
                .one_or_none()
            )
            if exists is None:
                db.add(
                    RoleSkill(
                        college_id=college.id,
                        role_id=role.id,
                        skill_id=skill.id,
                        target_level=skill.level,
                        importance=float(skill_spec["importance"]),
                    )
                )
            for prereq in skill_spec.get("prereqs", []):
                if prereq not in skills_by_slug:
                    continue
                edge = (
                    db.query(SkillPrerequisite)
                    .filter(
                        SkillPrerequisite.skill_id == skill.id,
                        SkillPrerequisite.prerequisite_skill_id == skills_by_slug[prereq].id,
                    )
                    .one_or_none()
                )
                if edge is None:
                    db.add(
                        SkillPrerequisite(
                            college_id=college.id,
                            skill_id=skill.id,
                            prerequisite_skill_id=skills_by_slug[prereq].id,
                        )
                    )
    # Resources
    for spec in SEED_RESOURCES:
        skill_row = skills_by_slug.get(spec["skill"])
        resource_exists = (
            db.query(LearningResource)
            .filter(
                LearningResource.college_id == college.id,
                LearningResource.url == spec["url"],
            )
            .one_or_none()
        )
        if resource_exists is None:
            db.add(
                LearningResource(
                    college_id=college.id,
                    skill_id=skill_row.id if skill_row else None,
                    title=spec["title"],
                    url=spec["url"],
                    kind=spec["kind"],
                    minutes=spec["minutes"],
                    source_note=spec["source_note"],
                    last_reviewed=date.today(),
                )
            )
            resource_count += 1
    db.commit()
    return {
        "roles": len(role_by_slug),
        "skills": len(skills_by_slug),
        "resources": resource_count,
    }


def seed_assessments(db: Session, college: College) -> dict[str, int]:
    created_q = 0
    for spec in SEED_APTITUDE:
        aptitude_exists = (
            db.query(AptitudeQuestion)
            .filter(
                AptitudeQuestion.college_id == college.id,
                AptitudeQuestion.stem == spec["stem"],
            )
            .one_or_none()
        )
        if aptitude_exists is not None:
            continue
        db.add(
            AptitudeQuestion(
                college_id=college.id,
                section=spec["section"],
                topic=spec["topic"],
                difficulty=spec["difficulty"],
                stem=spec["stem"],
                options=spec["options"],
                answer_index=spec["answer_index"],
                explanation=spec["explanation"],
            )
        )
        created_q += 1
    created_p = 0
    for spec in SEED_CODING:
        problem_exists = (
            db.query(CodingProblem)
            .filter(CodingProblem.slug == spec["slug"], CodingProblem.college_id == college.id)
            .one_or_none()
        )
        if problem_exists is not None:
            continue
        problem_row = CodingProblem(
            college_id=college.id,
            slug=spec["slug"],
            title=spec["title"],
            statement=spec["statement"],
            topic=spec["topic"],
            difficulty=spec["difficulty"],
            starter_code=spec["starter_code"],
        )
        db.add(problem_row)
        db.flush()
        for case in spec["tests"]:
            db.add(
                TestCase(
                    college_id=college.id,
                    problem_id=problem_row.id,
                    stdin=case["stdin"],
                    expected_stdout=case["expected_stdout"],
                    hidden=case["hidden"],
                )
            )
        created_p += 1
    db.commit()
    return {"aptitude_questions": created_q, "coding_problems": created_p}


def seed_gd_topics(db: Session, college: College) -> int:
    created = 0
    for spec in SEED_GD_TOPICS:
        exists = (
            db.query(GDTopic)
            .filter(GDTopic.college_id == college.id, GDTopic.title == spec["title"])
            .one_or_none()
        )
        if exists:
            continue
        db.add(
            GDTopic(
                college_id=college.id,
                title=spec["title"],
                prompt=spec["prompt"],
                category=spec["category"],
                stances=spec["stances"],
            )
        )
        created += 1
    db.commit()
    return created


def seed_mentor(db: Session, college: College, *, email: str = "mentor@placemate.dev") -> User:
    user = db.query(User).filter(User.college_id == college.id, User.email == email).one_or_none()
    if user is not None:
        return user
    user = User(
        college_id=college.id,
        email=email,
        name="Dr. Sunita Iyer",
        hashed_password=hash_password(MENTOR_PASSWORD),
        role=Role.MENTOR.value,
        branch="CSE",
        target_role="Industry mentor",
        onboarding_complete=True,
        is_mentor_verified=False,
    )
    db.add(user)
    db.flush()
    profile = MentorProfile(
        college_id=college.id,
        user_id=user.id,
        kind="faculty",
        headline="Faculty mentor: backend systems and interviews",
        languages=["en", "hi"],
        branches=["CSE", "IT"],
        topics=["technical", "hr"],
        weekly_cap=5,
        verification_status="pending",
    )
    db.add(profile)
    # Calibration set: five pre-scored sample interviews referenced by id slots.
    if not (
        db.query(MentorCalibrationSet).filter(MentorCalibrationSet.college_id == college.id).first()
    ):
        db.add(
            MentorCalibrationSet(
                college_id=college.id,
                name="Mentor onboarding calibration (5 samples)",
                rubric_version="v2",
                items=[
                    {
                        "slot": index,
                        "expected_overall": 40 + index * 10,
                        "transcript_ref": f"sample-{index + 1}",
                    }
                    for index in range(5)
                ],
                pass_threshold=0.6,
            )
        )
    db.commit()
    return user


def seed_phase2_content(
    db: Session, college: College, students: list[User], *, staff: list[User] | None = None
) -> dict[str, Any]:
    """Seed everything Phase 2 needs. Safe to call more than once."""
    questions = seed_questions(db, college)
    tracks = seed_tracks(db, college)
    roadmap = seed_roadmap(db, college)
    assessments = seed_assessments(db, college)
    topics = seed_gd_topics(db, college)
    mentor = seed_mentor(db, college)
    # Default plan track: branch recommendation is computed on demand, so no
    # per-student row is needed here. Placement dates guide the planner.
    if college.placement_date is None:
        college.placement_date = date.today() + timedelta(days=60)
    db.commit()
    return {
        "questions": questions,
        "tracks": len(tracks),
        "roadmap": roadmap,
        "assessments": assessments,
        "gd_topics": topics,
        "mentor": mentor.email,
        "seeded_at": datetime.now(UTC).isoformat(),
    }


def placeholder_question_report(db: Session) -> list[dict[str, Any]]:
    """Content-gate report: every unreviewed question, skill or resource."""
    items: list[dict[str, Any]] = []
    for question in (
        db.query(QuestionBank).filter(QuestionBank.status != QuestionStatus.REVIEWED.value).all()
    ):
        items.append(
            {
                "kind": "question",
                "id": str(question.id),
                "status": question.status,
                "source": question.source,
                "summary": question.prompt[:120],
                "college_id": str(question.college_id) if question.college_id else None,
            }
        )
    for resource in db.query(LearningResource).filter(LearningResource.reviewer_id.is_(None)).all():
        items.append(
            {
                "kind": "resource",
                "id": str(resource.id),
                "status": "unreviewed",
                "source": resource.source_note,
                "summary": resource.title,
                "college_id": str(resource.college_id),
            }
        )
    for role in db.query(RoleProfile).filter(RoleProfile.reviewed_at.is_(None)).all():
        items.append(
            {
                "kind": "role_profile",
                "id": str(role.id),
                "status": "unreviewed",
                "source": "seed",
                "summary": role.name,
                "college_id": str(role.college_id) if role.college_id else None,
            }
        )
    return items


def new_uuid() -> uuid.UUID:
    return uuid.uuid4()
