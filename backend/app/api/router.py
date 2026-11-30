from fastapi import APIRouter

from app.api.routes import (
    account,
    admin,
    assessments,
    auth,
    config,
    dashboard,
    gd,
    hr,
    integrity,
    interviews,
    officer,
    privacy,
    projects,
    resumes,
    reviews,
    roadmap,
    tracks,
    voice,
)

api_router = APIRouter()
api_router.include_router(config.router)
api_router.include_router(auth.router)
api_router.include_router(privacy.router)
api_router.include_router(resumes.router)
api_router.include_router(interviews.router)
# B2: structured project evidence. Every route is gated by
# ``PROJECT_INTERVIEW_ENABLED`` (404 when off), like every other Phase B surface.
api_router.include_router(projects.router)
# B5: the behavioural answer library. Gated by ``HR_DEPTH_ENABLED`` (404 when off).
api_router.include_router(hr.router)
api_router.include_router(voice.router)
api_router.include_router(dashboard.router)
api_router.include_router(officer.router)
api_router.include_router(admin.router)
api_router.include_router(account.router)
api_router.include_router(tracks.router)
api_router.include_router(roadmap.router)
api_router.include_router(reviews.router)
api_router.include_router(assessments.router)
api_router.include_router(integrity.router)
api_router.include_router(gd.router)
