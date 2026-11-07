"""Branch tracks (Phase 2B) and the bridge resume builder."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.deps import CurrentUser, DbSession, Repo, require_roles
from app.core.errors import ApiError, NotFoundError
from app.core.flags import require_flag
from app.core.tenancy import TenantRepository
from app.models.enums import Role
from app.models.resume import Resume
from app.models.track import BridgeResumeDraft, Track
from app.models.user import User
from app.schemas.phase2 import (
    BridgeDraftOut,
    BridgeRequest,
    TrackCreate,
    TrackOut,
    TrackSelect,
)
from app.services import audit, tracks as tracks_service
from app.services.llm.client import LLMClient
from app.services.safety import check_suggestion_evidence

router = APIRouter(tags=["tracks"])
StaffUser = Annotated[User, Depends(require_roles(Role.OFFICER, Role.ADMIN, Role.FACULTY))]


def _out(track: Track, db: DbSession) -> TrackOut:
    return TrackOut(**tracks_service.serialise(track, db=db))


@router.get("/tracks", response_model=list[TrackOut])
def list_tracks(user: CurrentUser, db: DbSession) -> list[TrackOut]:
    require_flag("TRACKS_ENABLED")
    return [_out(track, db) for track in tracks_service.list_tracks(db, user.college_id)]


@router.get("/tracks/recommended", response_model=TrackOut | None)
def recommended(user: CurrentUser, db: DbSession) -> TrackOut | None:
    require_flag("TRACKS_ENABLED")
    track = tracks_service.recommend_track(db, user)
    return _out(track, db) if track else None


@router.get("/tracks/{slug}", response_model=TrackOut)
def get_track(slug: str, user: CurrentUser, db: DbSession) -> TrackOut:
    require_flag("TRACKS_ENABLED")
    return _out(tracks_service.get_track(db, user.college_id, slug), db)


@router.post("/tracks/select", response_model=TrackOut)
def select_track(payload: TrackSelect, user: CurrentUser, db: DbSession) -> TrackOut:
    require_flag("TRACKS_ENABLED")
    track = tracks_service.get_track(db, user.college_id, payload.slug)
    if user.role != Role.STUDENT.value:
        raise ApiError(403, "Only students choose a track", "forbidden")
    user.track_id = track.id
    user.branch_track = track.slug
    db.commit()
    return _out(track, db)


@router.post("/tracks", response_model=TrackOut, status_code=201)
def create_track(
    payload: TrackCreate, user: StaffUser, db: DbSession, repo: Repo
) -> TrackOut:
    require_flag("TRACKS_ENABLED")
    if user.role not in {Role.ADMIN.value, Role.FACULTY.value}:
        raise ApiError(403, "Only admins and faculty can edit tracks", "forbidden")
    existing = (
        repo.query(Track).filter(Track.slug == payload.slug).one_or_none()
    )
    if existing is not None:
        raise ApiError(409, "A track with that slug already exists", "track_exists")
    from app.services.defaults import DEFAULT_CRITERIA

    tracks_service.validate_rubric_weights(
        payload.rubric_weights, [str(c["key"]) for c in DEFAULT_CRITERIA]
    )
    track = Track(
        college_id=user.college_id,
        slug=payload.slug,
        name=payload.name,
        description=payload.description,
        branches=payload.branches,
        target_roles=payload.target_roles,
        dual_track=payload.dual_track,
        sub_tracks=payload.sub_tracks,
        round_plan=payload.round_plan,
        project_probe_mode=payload.project_probe_mode,
        roadmap_role_slug=payload.roadmap_role_slug,
        resume_rules=payload.resume_rules,
        is_active=True,
    )
    repo.add(track)
    db.flush()
    if payload.rubric_weights:
        from app.models.track import TrackRubric

        variant = TrackRubric(
            college_id=user.college_id,
            name=f"{payload.name} weights",
            base_version="v2",
            weights=payload.rubric_weights,
        )
        repo.add(variant)
        db.flush()
        track.rubric_id = variant.id
    db.commit()
    return _out(track, db)


@router.post("/tracks/bridge-resume", response_model=BridgeDraftOut)
def build_bridge(
    payload: BridgeRequest, user: CurrentUser, db: DbSession, repo: Repo
) -> BridgeResumeDraft:
    """Rephrase REAL core-engineering work in transferable terms.

    The evidence guard is the same one used for resume tailoring: any rewrite
    that introduces a skill, metric or company absent from the source is
    rejected and reported as a gap instead.
    """
    require_flag("TRACKS_ENABLED")
    if user.role != Role.STUDENT.value:
        raise ApiError(403, "Only students build a bridge resume", "forbidden")
    resume = repo.get_or_404(Resume, payload.resume_id, "Resume not found")
    if resume.user_id != user.id:
        raise NotFoundError("Resume not found")
    if not resume.raw_text.strip():
        raise ApiError(422, "This resume has no extractable text", "empty_resume")
    from app.prompts import prompt_version
    from app.schemas.ai import BridgeResumeAI
    from app.services.safety import fence_untrusted, sanitize_text

    variables = {
        "target_role": payload.target_role,
        "resume_block": fence_untrusted("RESUME", resume.raw_text, max_chars=18_000),
        "resume_text": sanitize_text(resume.raw_text, max_chars=18_000),
    }
    llm = LLMClient(db, user, feature="bridge_resume")
    parsed, meta = llm.structured("bridge_resume", variables, BridgeResumeAI, retries=1)

    known_skills = {
        str(s).lower() for s in (resume.parsed_data.get("skills") or []) if isinstance(s, str)
    }
    accepted: list[dict] = []
    gaps: list[dict] = [g.model_dump() for g in parsed.gaps]
    rejected = 0
    for section in parsed.sections:
        check = check_suggestion_evidence(
            original=section.original,
            improved=section.rewritten,
            resume_text=resume.raw_text,
            known_skills=known_skills,
        )
        if check.supported:
            accepted.append(section.model_dump())
        else:
            rejected += 1
            gaps.append(
                {
                    "item": f"Untraceable claim in {section.section}",
                    "reason": "Blocked: " + "; ".join(check.reasons[:3]),
                }
            )
    draft = BridgeResumeDraft(
        college_id=user.college_id,
        user_id=user.id,
        resume_id=resume.id,
        track_slug=payload.track_slug,
        target_role=payload.target_role,
        sections=accepted,
        gaps=gaps[:15],
        guard_report={"accepted": len(accepted), "rejected": rejected, "source": "verbatim-check"},
        model=meta.model,
        prompt_version=prompt_version("bridge_resume"),
    )
    repo.add(draft)
    db.commit()
    db.refresh(draft)
    return draft


@router.get("/tracks/bridge-resume", response_model=list[BridgeDraftOut])
def list_bridges(user: CurrentUser, db: DbSession) -> list[BridgeResumeDraft]:
    require_flag("TRACKS_ENABLED")
    return (
        db.query(BridgeResumeDraft)
        .filter(
            BridgeResumeDraft.user_id == user.id,
            BridgeResumeDraft.college_id == user.college_id,
        )
        .order_by(BridgeResumeDraft.created_at.desc())
        .all()
    )


@router.delete("/tracks/{track_id}", status_code=204, response_model=None)
def deactivate_track(
    track_id: uuid.UUID, user: StaffUser, db: DbSession, repo: Repo, request: Request
) -> None:
    require_flag("TRACKS_ENABLED")
    if user.role != Role.ADMIN.value:
        raise ApiError(403, "Only admins can retire a track", "forbidden")
    track = repo.get_or_404(Track, track_id, "Track not found")
    track.is_active = False
    audit.log(
        db,
        actor=user,
        action="track.retire",
        subject_kind="track",
        subject_id=track.id,
        request=request,
    )
    db.commit()
