"""Project profiles: structured evidence for the projects on a resume (slice B2).

Every route here requires ``PROJECT_INTERVIEW_ENABLED``. With the flag off the API
returns 404 (not 403) so the feature cannot be enumerated, matching the convention
every other gated router uses.

Security posture:

* **Tenant isolated.** Every query filters ``college_id`` *and* ``user_id``. A profile
  belonging to another student (same college or not) is a 404, not a 403.
* **Ownership is not assumed.** The resume is evidence of *claims*. Only
  ``POST /projects/{id}/confirm`` sets ``confirmed_at``, and only the owning student
  may call it. Only confirmed profiles reach an interview.
* **Untrusted text.** Claim text is extracted from an uploaded file. It is stored as
  data and rendered to the interviewer inside a fenced block; it never becomes an
  instruction. Unknown claim keys are rejected so the text cannot grow a new field.
* **Fail closed.** If the profile table is missing (migrations not run) the route
  returns a 503 with a clear message rather than a 500 stack trace.
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.api.deps import CurrentUser, DbSession
from app.core.errors import ApiError, NotFoundError
from app.core.flags import require_flag
from app.models.enums import Role
from app.models.project import ARTEFACTS, ProjectProfile
from app.models.resume import Resume
from app.services import project_evidence as evidence

logger = logging.getLogger(__name__)

router = APIRouter(tags=["projects"])

MAX_PROFILE_TEXT = 600


class ClaimIn(BaseModel):
    text: str = Field(default="", max_length=MAX_PROFILE_TEXT)


class ProfileConfirm(BaseModel):
    """Student confirmation. Only the fields sent are changed."""

    claims: dict[str, ClaimIn] = Field(default_factory=dict)
    confirm: bool = True


def _student(user: CurrentUser) -> None:
    if user.role != Role.STUDENT.value:
        raise ApiError(403, "Projects are a student feature", "forbidden")


def _table_ready(db: DbSession) -> None:
    """503 when the table does not exist yet: a missing migration is an ops issue.

    Sqlite and Postgres raise different exceptions for a missing relation, so both
    are caught; anything else is a genuine defect and must still surface.
    """
    try:
        db.query(ProjectProfile.id).limit(1).all()
    except (OperationalError, ProgrammingError) as exc:
        logger.warning("project_profiles table unavailable: %s", type(exc).__name__)
        raise ApiError(
            503,
            "Project profiles are not available yet. Run the database migrations.",
            "migrations_pending",
        ) from exc


def _owned(db: DbSession, user: CurrentUser, profile_id: uuid.UUID) -> ProjectProfile:
    profile = (
        db.query(ProjectProfile)
        .filter(
            ProjectProfile.id == profile_id,
            ProjectProfile.college_id == user.college_id,
            ProjectProfile.user_id == user.id,
        )
        .one_or_none()
    )
    if profile is None:
        raise NotFoundError("Project not found")
    return profile


def _out(profile: ProjectProfile) -> dict[str, Any]:
    claims = profile.claims or {}
    return {
        "id": str(profile.id),
        "name": profile.name,
        "ordinal": profile.ordinal,
        "claims": {a: claims[a] for a in ARTEFACTS if a in claims},
        "artefacts": [a for a in ARTEFACTS if (claims.get(a) or {}).get("text")],
        "missing": [a for a in ARTEFACTS if not (claims.get(a) or {}).get("text")],
        "completeness": evidence.completeness(claims),
        "unverified": evidence.unverified_claims(claims),
        "confirmed": profile.confirmed,
        "confirmed_at": profile.confirmed_at.isoformat() if profile.confirmed_at else None,
        "source": profile.source,
        "disclaimer": "Practice guidance, not a hiring decision.",
    }


def _latest_resume(db: DbSession, user: CurrentUser, resume_id: uuid.UUID | None) -> Resume:
    """The student's own resume, newest first when no id is given.

    An explicit ``resume_id`` that belongs to somebody else is a 404 - the same
    answer as "does not exist" - so the id space cannot be probed.
    """
    query = db.query(Resume).filter(Resume.college_id == user.college_id, Resume.user_id == user.id)
    if resume_id is not None:
        resume = query.filter(Resume.id == resume_id).one_or_none()
        if resume is None:
            raise NotFoundError("Resume not found")
        return resume
    resume = query.order_by(Resume.created_at.desc()).first()
    if resume is None:
        raise NotFoundError("Upload a resume first")
    return resume


def _owned_profiles(db: DbSession, user: CurrentUser, resume: Resume) -> list[ProjectProfile]:
    return (
        db.query(ProjectProfile)
        .filter(
            ProjectProfile.college_id == user.college_id,
            ProjectProfile.user_id == user.id,
            ProjectProfile.resume_id == resume.id,
        )
        .order_by(ProjectProfile.ordinal.asc())
        .all()
    )


def _sync(db: DbSession, user: CurrentUser, resume: Resume) -> list[ProjectProfile]:
    """Create or refresh profiles for the projects currently on a resume.

    Idempotent. A project the student has confirmed is **never overwritten**, and a
    student-edited claim is preserved even if the resume text changes — otherwise
    re-parsing a resume would silently discard the confirmation, which is the one
    piece of information the resume cannot supply.

    A project that has disappeared from the resume is left alone (it stays in the
    student's list) rather than deleted: deleting would also discard a confirmation
    the student may still want, and hiding is an explicit action.
    """
    if not isinstance(resume.parsed_data, dict):
        return _owned_profiles(db, user, resume)
    extracted = evidence.extract_projects(resume.parsed_data)
    existing = _owned_profiles(db, user, resume)
    by_name = {row.name: row for row in existing}

    for item in extracted:
        row = by_name.get(item["name"])
        if row is None:
            db.add(
                ProjectProfile(
                    college_id=user.college_id,
                    user_id=user.id,
                    resume_id=resume.id,
                    name=item["name"],
                    ordinal=item["ordinal"],
                    claims=item["claims"],
                    confirmed=False,
                    source="resume",
                )
            )
            continue
        row.ordinal = item["ordinal"]
        if not row.confirmed and row.source != "student":
            # Unconfirmed, untouched profiles track the resume; confirmed or edited
            # ones are the student's and are never rewritten.
            row.claims = item["claims"]
    db.commit()
    return _owned_profiles(db, user, resume)


@router.get("/projects")
def list_projects(
    user: CurrentUser, db: DbSession, resume_id: uuid.UUID | None = None
) -> list[dict[str, Any]]:
    """Every project on the student's resume, with claim status."""
    require_flag("PROJECT_INTERVIEW_ENABLED")
    _student(user)
    _table_ready(db)
    resume = _latest_resume(db, user, resume_id)
    return [_out(row) for row in _sync(db, user, resume)]


@router.post("/projects/sync")
def sync_projects(
    user: CurrentUser, db: DbSession, resume_id: uuid.UUID | None = None
) -> list[dict[str, Any]]:
    """Re-read the resume and refresh unconfirmed profiles."""
    require_flag("PROJECT_INTERVIEW_ENABLED")
    _student(user)
    _table_ready(db)
    resume = _latest_resume(db, user, resume_id)
    return [_out(row) for row in _sync(db, user, resume)]


@router.post("/projects/{profile_id}/confirm")
def confirm_project(
    profile_id: uuid.UUID, payload: ProfileConfirm, user: CurrentUser, db: DbSession
) -> dict[str, Any]:
    """The student confirms or edits their claims. This is the ownership signal.

    Claims sent here become ``source: "student"``. Anything omitted keeps whatever
    the resume said, so a partial confirmation is still honest about its origin.
    ``confirm=false`` withdraws a confirmation: the project stops being usable in
    an interview immediately.
    """
    require_flag("PROJECT_INTERVIEW_ENABLED")
    _student(user)
    _table_ready(db)
    profile = _owned(db, user, profile_id)

    claims = dict(profile.claims or {})
    for artefact, claim in payload.claims.items():
        if artefact not in ARTEFACTS:
            # Unknown keys are rejected rather than stored: they would be an
            # instruction channel into the prompt.
            raise ApiError(422, f"Unknown artefact: {artefact}", "unknown_artefact")
        text = claim.text.strip()
        claims[artefact] = {
            "text": text[:MAX_PROFILE_TEXT],
            "source": "student" if text else "empty",
            "confidence": "high" if text else "none",
            "instruction_like": evidence.is_instruction_like(text),
        }

    profile.claims = claims
    profile.source = "student"
    if payload.confirm:
        profile.confirmed = True
        profile.confirmed_at = datetime.now(UTC)
    else:
        profile.confirmed = False
        profile.confirmed_at = None
    db.commit()
    db.refresh(profile)
    return _out(profile)


@router.delete("/projects/{profile_id}")
def hide_project(profile_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict[str, str]:
    """Remove a project the student does not want to be interviewed on.

    A hard delete of *our* profile row only; the resume itself is untouched. A
    project the student deletes can no longer be asked about, which is the point.
    A later ``GET /projects`` recreates it unconfirmed from the resume.
    """
    require_flag("PROJECT_INTERVIEW_ENABLED")
    _student(user)
    _table_ready(db)
    profile = _owned(db, user, profile_id)
    db.delete(profile)
    db.commit()
    return {"status": "deleted"}


@router.get("/projects/{profile_id}")
def get_project(profile_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict[str, Any]:
    require_flag("PROJECT_INTERVIEW_ENABLED")
    _student(user)
    _table_ready(db)
    return _out(_owned(db, user, profile_id))
