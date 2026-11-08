"""Roadmap persistence: proficiency estimation, plan storage and adaptation.

The planner (``roadmap_planner.py``) is pure. This module gathers evidence from
the database, calls the planner and stores the result. The LLM is only ever asked
for the "why this task" text, never for skills, resources or links.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.errors import AIOutputError, ApiError, NotFoundError
from app.models.enums import InterviewStatus
from app.models.interview import Interview
from app.models.resume import Resume
from app.models.roadmap import (
    LearningResource,
    RoadmapLog,
    RoadmapPlan,
    RoadmapTask,
    RoleProfile,
    RoleSkill,
    Skill,
    SkillPrerequisite,
    SkillProficiency,
)
from app.models.user import User
from app.services import roadmap_planner as planner
from app.services.llm.client import LLMClient


def _skills_for_role(db: Session, role: RoleProfile) -> dict[str, planner.SkillNode]:
    links = db.query(RoleSkill).filter(RoleSkill.role_id == role.id).all()
    skill_ids = [link.skill_id for link in links]
    rows = db.query(Skill).filter(Skill.id.in_(skill_ids or [uuid.uuid4()])).all()
    edges = (
        db.query(SkillPrerequisite)
        .filter(SkillPrerequisite.skill_id.in_(skill_ids or [uuid.uuid4()]))
        .all()
    )
    slug_by_id = {row.id: row.slug for row in rows}
    prereqs: dict[uuid.UUID, list[str]] = {}
    for edge in edges:
        if edge.prerequisite_skill_id in slug_by_id:
            prereqs.setdefault(edge.skill_id, []).append(slug_by_id[edge.prerequisite_skill_id])
    importance = {link.skill_id: link.importance for link in links}
    nodes: dict[str, planner.SkillNode] = {}
    for row in rows:
        nodes[row.slug] = planner.SkillNode(
            slug=row.slug,
            name=row.name,
            level=row.level,
            importance=importance.get(row.id, row.importance),
            prerequisites=prereqs.get(row.id, []),
        )
    return nodes


def _resume_skills(db: Session, user: User) -> set[str]:
    resume = (
        db.query(Resume)
        .filter(Resume.user_id == user.id, Resume.college_id == user.college_id)
        .order_by(Resume.created_at.desc())
        .first()
    )
    return {str(s).lower() for s in (resume.parsed_data.get("skills") or [])} if resume else set()


def _role_skills(db: Session, user: User, role: RoleProfile) -> set[str]:
    links = db.query(RoleSkill).filter(RoleSkill.role_id == role.id).all()
    rows = (
        db.query(Skill)
        .filter(Skill.id.in_([link.skill_id for link in links] or [uuid.uuid4()]))
        .all()
    )
    return {row.slug for row in rows}


def estimate_proficiency(
    db: Session,
    user: User,
    role: RoleProfile,
    *,
    self_assessment: dict[str, float] | None = None,
) -> dict[str, planner.Proficiency]:
    claim_set = _resume_skills(db, user)
    role_slugs = _role_skills(db, user, role)
    result: dict[str, planner.Proficiency] = {}
    for slug in role_slugs:
        claimed = slug in claim_set or role.name.lower() in claim_set
        result[slug] = planner.Proficiency(
            slug=slug,
            proficiency=0.35 if claimed else 0.0,
            confidence=0.15 if claimed else 0.0,
            claimed_only=True,
        )

    # Interview evidence: rubric criteria mapped to skills where explicit.
    interviews = (
        db.query(Interview)
        .filter(
            Interview.user_id == user.id,
            Interview.college_id == user.college_id,
            Interview.status == InterviewStatus.COMPLETED.value,
            Interview.overall_score.isnot(None),
        )
        .order_by(Interview.completed_at.desc())
        .limit(6)
        .all()
    )
    for interview in interviews:
        for item in interview.rubric_scores or []:
            key = str(item.get("key", ""))
            score = float(item.get("score", 0)) / 10
            mapped = _map_criterion(key, role)
            if mapped is None or mapped not in result:
                continue
            row = result[mapped]
            row.proficiency = round(max(row.proficiency, score), 2)
            row.confidence = round(max(row.confidence, 0.5), 2)
            row.claimed_only = False

    # Assessment evidence.
    from app.models.assessment import Assessment, AssessmentAttempt

    attempts = (
        db.query(AssessmentAttempt)
        .join(Assessment, Assessment.id == AssessmentAttempt.assessment_id)
        .filter(
            AssessmentAttempt.user_id == user.id,
            AssessmentAttempt.status == "graded",
        )
        .all()
    )
    for attempt in attempts:
        ratio = float(attempt.score or 0) / max(1.0, float(attempt.max_score or 1))
        for topic in attempt.per_topic or {}:
            mapped = _map_topic(str(topic), role)
            if mapped is None or mapped not in result:
                continue
            row = result[mapped]
            row.proficiency = round(max(row.proficiency, ratio), 2)
            row.confidence = round(max(row.confidence, 0.7), 2)
            row.claimed_only = False

    for slug, value in (self_assessment or {}).items():
        if slug in result and not result[slug].claimed_only:
            row = result[slug]
            row.proficiency = round(max(row.proficiency, min(1.0, max(0.0, value))), 2)
            row.confidence = round(max(row.confidence, 0.2), 2)
    return result


def _map_criterion(key: str, role: RoleProfile) -> str | None:
    if key in {"technical_correctness", "project_understanding"}:
        return "system-design" if role.role_code == "swe" else None
    if key == "communication":
        return "communication"
    if key == "problem_solving":
        return "algorithms" if role.role_code == "swe" else None
    return None


def _map_topic(topic: str, role: RoleProfile) -> str | None:
    mapping = {
        "percentages": "aptitude-quant",
        "averages": "aptitude-quant",
        "ratios": "aptitude-quant",
        "probability": "statistics",
        "sql": "sql",
        "arrays": "data-structures",
        "strings": "data-structures",
        "stacks": "data-structures",
        "dp": "algorithms",
        "series": "logical-reasoning",
        "syllogism": "logical-reasoning",
    }
    return mapping.get(topic.lower())


def resources_for(db: Session, college_id: uuid.UUID, slugs: list[str]) -> dict[str, str]:
    """Only resources that exist in the database; the planner never invents links."""
    rows = (
        db.query(LearningResource, Skill)
        .join(Skill, Skill.id == LearningResource.skill_id)
        .filter(
            LearningResource.college_id == college_id,
            LearningResource.is_active.is_(True),
            Skill.slug.in_(slugs or ["__none__"]),
        )
        .all()
    )
    return {skill.slug: resource.title for resource, skill in rows}


def default_role(db: Session, user: User) -> RoleProfile | None:
    role_code = _role_code(user.target_role)
    return (
        db.query(RoleProfile)
        .filter(
            RoleProfile.college_id == user.college_id,
            RoleProfile.is_active.is_(True),
            RoleProfile.role_code == role_code,
        )
        .order_by(RoleProfile.created_at.asc())
        .first()
    )


def _role_code(target_role: str | None) -> str:
    from app.services.defaults import role_code

    return role_code(target_role)


def generate(
    db: Session,
    user: User,
    *,
    role_slug: str | None = None,
    daily_minutes: int = 45,
    deadline: date | None = None,
    self_assessment: dict[str, float] | None = None,
    explain: bool = True,
) -> RoadmapPlan:
    if role_slug:
        role = (
            db.query(RoleProfile)
            .filter(RoleProfile.college_id == user.college_id, RoleProfile.slug == role_slug)
            .one_or_none()
        )
        if role is None:
            raise NotFoundError("Role profile not found")
    else:
        role = default_role(db, user)
    if role is None:
        raise ApiError(
            422,
            "No role profile is available yet. Ask your placement cell to publish one.",
            "no_role_profile",
        )
    nodes = _skills_for_role(db, role)
    proficiency = estimate_proficiency(db, user, role, self_assessment=self_assessment)
    resources = resources_for(db, user.college_id, list(nodes))
    result = planner.plan(
        nodes=nodes,
        proficiency=proficiency,
        deadline=deadline,
        daily_minutes=daily_minutes,
        resources=resources,
    )

    # Supersede the previous active plan.
    db.query(RoadmapPlan).filter(
        RoadmapPlan.user_id == user.id, RoadmapPlan.status == "active"
    ).update({"status": "superseded", "superseded_at": datetime.now(UTC)})

    plan_row = RoadmapPlan(
        college_id=user.college_id,
        user_id=user.id,
        role_id=role.id,
        role_slug=role.slug,
        deadline=deadline,
        daily_minutes=daily_minutes,
        planner_version=result.planner_version,
        inputs_hash=result.inputs_hash,
        status="active",
        plan=result.as_dict(),
        readiness=result.readiness,
        confidence=result.confidence,
    )
    db.add(plan_row)
    db.flush()

    for task in result.tasks:
        resource = (
            db.query(LearningResource)
            .join(Skill, Skill.id == LearningResource.skill_id)
            .filter(
                LearningResource.college_id == user.college_id,
                Skill.slug == task.skill_slug,
                LearningResource.is_active.is_(True),
            )
            .first()
        )
        db.add(
            RoadmapTask(
                college_id=user.college_id,
                plan_id=plan_row.id,
                user_id=user.id,
                ord=task.ord,
                phase=task.phase,
                kind=task.kind,
                skill_slug=task.skill_slug,
                title=task.title,
                detail=task.detail,
                resource_id=resource.id if resource else None,
                minutes=task.minutes,
                due_date=task.due_date,
                why=task.why,
            )
        )
    _upsert_proficiency(db, user, proficiency)
    db.add(
        RoadmapLog(
            college_id=user.college_id,
            user_id=user.id,
            plan_id=plan_row.id,
            event="plan_generated",
            payload={"tasks": len(result.tasks), "dropped": result.dropped},
        )
    )
    db.flush()
    if explain:
        try:
            _explain_tasks(db, user, plan_row)
        except (AIOutputError, ApiError):
            db.rollback()
    db.commit()
    db.refresh(plan_row)
    return plan_row


def _upsert_proficiency(
    db: Session, user: User, proficiency: dict[str, planner.Proficiency]
) -> None:
    rows = {
        row.skill_slug: row
        for row in db.query(SkillProficiency).filter(SkillProficiency.user_id == user.id).all()
    }
    for slug, value in proficiency.items():
        row = rows.get(slug)
        if row is None:
            row = SkillProficiency(
                college_id=user.college_id,
                user_id=user.id,
                skill_slug=slug,
            )
            db.add(row)
        row.proficiency = value.proficiency
        row.confidence = value.confidence
        row.claimed_only = value.claimed_only
    db.flush()


def _explain_tasks(db: Session, user: User, plan: RoadmapPlan) -> None:
    """LLM writes one short 'why' line per task. It may not add skills or links."""
    from app.schemas.ai import RoadmapSummaryAI

    tasks = (
        db.query(RoadmapTask)
        .filter(RoadmapTask.plan_id == plan.id)
        .order_by(RoadmapTask.ord.asc())
        .limit(5)
        .all()
    )
    if not tasks:
        return
    llm = LLMClient(db, user, feature="roadmap_explanation")
    for task in tasks:
        variables = {
            "task_id": str(task.id),
            "task_title": task.title,
            "phase": task.phase,
            "role": plan.role_slug,
            "skill": task.skill_slug,
        }
        try:
            result, _ = llm.structured("roadmap_explanation", variables, _RoadmapWhy, retries=0)
        except AIOutputError:
            continue
        if result.why and "http" not in result.why:
            task.why = result.why[:500]
    summary_variables = {
        "role": plan.role_slug,
        "readiness": plan.readiness,
        "task_count": len(tasks),
        "dropped": len(plan.plan.get("dropped", []) or []),
    }
    summary, _ = llm.structured("roadmap_summary", summary_variables, RoadmapSummaryAI, retries=0)
    payload = dict(plan.plan or {})
    payload["summary"] = summary.summary
    payload["encouragements"] = summary.encouragements
    plan.plan = payload
    db.flush()


class _RoadmapWhy(BaseModel):  # noqa: D101 - internal schema
    task_id: str = Field(default="", max_length=64)
    why: str = Field(default="", max_length=500)


def tasks_for(db: Session, plan: RoadmapPlan) -> list[RoadmapTask]:
    return (
        db.query(RoadmapTask)
        .filter(RoadmapTask.plan_id == plan.id)
        .order_by(RoadmapTask.ord.asc())
        .all()
    )


def active_plan(db: Session, user: User) -> RoadmapPlan | None:
    return (
        db.query(RoadmapPlan)
        .filter(RoadmapPlan.user_id == user.id, RoadmapPlan.status == "active")
        .order_by(RoadmapPlan.created_at.desc())
        .first()
    )


def update_task(
    db: Session, user: User, task_id: uuid.UUID, status: str, *, snooze_days: int = 1
) -> RoadmapTask:
    task = (
        db.query(RoadmapTask)
        .filter(RoadmapTask.id == task_id, RoadmapTask.user_id == user.id)
        .one_or_none()
    )
    if task is None:
        raise NotFoundError("Task not found")
    task.status = status
    if status == "done":
        task.completed_at = datetime.now(UTC)
    elif status == "snoozed":
        base = task.due_date or date.today()
        task.snoozed_until = base.fromordinal(base.toordinal() + snooze_days)
    db.commit()
    return task


def replan(db: Session, user: User, *, daily_minutes: int | None = None) -> RoadmapPlan:
    current = active_plan(db, user)
    if current is None:
        return generate(db, user)
    return generate(
        db,
        user,
        role_slug=current.role_slug,
        daily_minutes=daily_minutes or current.daily_minutes,
        deadline=current.deadline,
    )


def skill_summary(db: Session, user: User) -> list[dict[str, Any]]:
    rows = (
        db.query(SkillProficiency)
        .filter(SkillProficiency.user_id == user.id)
        .order_by(SkillProficiency.skill_slug.asc())
        .all()
    )
    return [
        {
            "slug": row.skill_slug,
            "proficiency": row.proficiency,
            "confidence": row.confidence,
            "claimed_only": row.claimed_only,
        }
        for row in rows
    ]


def officer_gap_view(db: Session, college_id: uuid.UUID) -> list[dict[str, Any]]:
    """Aggregate only: the most common skill gaps, suppressed below MIN_GROUP_SIZE."""
    from app.models.enums import Role
    from app.services.aggregation import min_group_size

    students = (
        db.query(User.id)
        .filter(User.college_id == college_id, User.role == Role.STUDENT.value)
        .all()
    )
    total = len(students)
    if total < min_group_size():
        return []
    counts: dict[str, int] = {}
    for row in (
        db.query(SkillProficiency)
        .filter(
            SkillProficiency.college_id == college_id,
            SkillProficiency.claimed_only.is_(True),
        )
        .all()
    ):
        counts[row.skill_slug] = counts.get(row.skill_slug, 0) + 1
    out = [
        {"skill": slug, "students_affected": count, "percent": round(count / total * 100)}
        for slug, count in counts.items()
        if count >= min_group_size()
    ]
    return sorted(out, key=lambda item: int(str(item["students_affected"])), reverse=True)[:8]


def serialise_plan(db: Session, plan: RoadmapPlan) -> dict[str, Any]:
    from app.schemas.phase2 import RoadmapTaskOut

    tasks = tasks_for(db, plan)
    return {
        "id": plan.id,
        "role_slug": plan.role_slug,
        "deadline": plan.deadline,
        "daily_minutes": plan.daily_minutes,
        "planner_version": plan.planner_version,
        "readiness": plan.readiness,
        "confidence": plan.confidence,
        "plan": plan.plan,
        "tasks": [RoadmapTaskOut.model_validate(task) for task in tasks],
        "skills": _skills_for_user(db, plan.user_id),
    }


def _skills_for_user(db: Session, user_id: uuid.UUID) -> list[dict[str, Any]]:
    rows = (
        db.query(SkillProficiency)
        .filter(SkillProficiency.user_id == user_id)
        .order_by(SkillProficiency.skill_slug.asc())
        .all()
    )
    return [
        {
            "slug": row.skill_slug,
            "proficiency": row.proficiency,
            "confidence": row.confidence,
            "claimed_only": row.claimed_only,
        }
        for row in rows
    ]
