"""Domain roadmap engine (Phase 2B2)."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, DbSession, require_roles
from app.core.flags import require_flag
from app.models.enums import Role
from app.models.roadmap import RoleProfile
from app.models.user import User
from app.schemas.phase2 import RoadmapGenerate, RoadmapOut, TaskAction
from app.services import analytics_events, roadmap

router = APIRouter(tags=["roadmap"])
StaffUser = Annotated[User, Depends(require_roles(Role.OFFICER, Role.ADMIN, Role.FACULTY))]


def _student_only(user: User) -> None:
    if user.role != Role.STUDENT.value:
        from app.core.errors import ForbiddenError

        raise ForbiddenError("The roadmap is for student accounts")


@router.get("/roadmap/roles")
def list_roles(user: CurrentUser, db: DbSession) -> list[dict]:
    require_flag("ROADMAP_ENABLED")
    rows = (
        db.query(RoleProfile)
        .filter(
            RoleProfile.college_id == user.college_id,
            RoleProfile.is_active.is_(True),
        )
        .order_by(RoleProfile.name.asc())
        .all()
    )
    return [
        {
            "slug": row.slug,
            "name": row.name,
            "summary": row.summary,
            "role_code": row.role_code,
            "branches": row.branches,
            "reviewed": row.reviewed_at is not None,
        }
        for row in rows
    ]


@router.get("/roadmap", response_model=RoadmapOut | None)
def current(user: CurrentUser, db: DbSession) -> dict | None:
    require_flag("ROADMAP_ENABLED")
    _student_only(user)
    plan = roadmap.active_plan(db, user)
    if plan is None:
        return None
    return roadmap.serialise_plan(db, plan)


@router.post("/roadmap", response_model=RoadmapOut)
def generate(payload: RoadmapGenerate, user: CurrentUser, db: DbSession) -> dict:
    require_flag("ROADMAP_ENABLED")
    _student_only(user)
    plan = roadmap.generate(
        db,
        user,
        role_slug=payload.role_slug,
        daily_minutes=payload.daily_minutes,
        deadline=payload.deadline or None,
        self_assessment=payload.self_assessment,
    )
    analytics_events.track(db, user, "roadmap_generated", {"role": plan.role_slug})
    db.commit()
    return roadmap.serialise_plan(db, plan)


@router.post("/roadmap/replan", response_model=RoadmapOut)
def replan(user: CurrentUser, db: DbSession) -> dict:
    require_flag("ROADMAP_ENABLED")
    _student_only(user)
    plan = roadmap.replan(db, user)
    return roadmap.serialise_plan(db, plan)


@router.patch("/roadmap/tasks/{task_id}")
def update_task(task_id: uuid.UUID, payload: TaskAction, user: CurrentUser, db: DbSession) -> dict:
    require_flag("ROADMAP_ENABLED")
    _student_only(user)
    task = roadmap.update_task(
        db, user, task_id, payload.status, snooze_days=payload.snooze_days
    )
    return {
        "id": str(task.id),
        "status": task.status,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "snoozed_until": task.snoozed_until.isoformat() if task.snoozed_until else None,
    }


@router.get("/roadmap/skills")
def skills(user: CurrentUser, db: DbSession) -> list[dict]:
    require_flag("ROADMAP_ENABLED")
    _student_only(user)
    return roadmap.skill_summary(db, user)


@router.get("/roadmap/officer-gaps")
def officer_gaps(user: StaffUser, db: DbSession) -> list[dict]:
    """Aggregate-only skill gaps with small-group suppression."""
    require_flag("ROADMAP_ENABLED")
    return roadmap.officer_gap_view(db, user.college_id)
