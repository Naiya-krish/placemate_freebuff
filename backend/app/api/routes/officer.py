"""Officer analytics: aggregate-only cohort readiness, exports and review queues."""

from __future__ import annotations

import csv
import io
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.deps import DbSession, get_college, require_roles
from app.core.flags import is_enabled
from app.models.enums import Role
from app.models.user import User
from app.schemas.officer import OfficerOverview
from app.services import audit
from app.services.analytics import overview as build_overview
from app.services.report import build_overview_pdf

router = APIRouter(prefix="/officer", tags=["officer"])

OfficerUser = Annotated[User, Depends(require_roles(Role.OFFICER, Role.ADMIN))]


@router.get("/overview", response_model=OfficerOverview)
def overview(user: OfficerUser, db: DbSession, request: Request) -> OfficerOverview:
    college = get_college(db, user)
    data = build_overview(db, college)
    audit.log(
        db,
        actor=user,
        action="officer.view_overview",
        subject_kind="college",
        subject_id=college.id,
        request=request,
    )
    db.commit()
    return data


@router.get(
    "/report.pdf",
    responses={200: {"content": {"application/pdf": {}}}},
    status_code=status.HTTP_200_OK,
)
def report(user: OfficerUser, db: DbSession, request: Request) -> Response:
    college = get_college(db, user)
    data = build_overview(db, college)
    pdf = build_overview_pdf(data, college.name)
    audit.log(
        db,
        actor=user,
        action="officer.export_pdf",
        subject_kind="college",
        subject_id=college.id,
        request=request,
    )
    db.commit()
    filename = f"placemate-{college.code.lower()}-readiness.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/report.csv")
def report_csv(user: OfficerUser, db: DbSession, request: Request) -> Response:
    """Excel-friendly export. Suppression is applied identically to the API."""
    college = get_college(db, user)
    data = build_overview(db, college)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["PlaceMate cohort report", college.name])
    writer.writerow(["Aggregate only", f"min group size {data.min_group_size}"])
    writer.writerow([])
    writer.writerow(["Branch", "Students", "Readiness", "Interviews", "Resumes", "Suppressed"])
    for row in data.batch_comparison:
        writer.writerow(
            [
                row.branch,
                row.students,
                "" if row.suppressed else row.readiness,
                "" if row.suppressed else row.interviews,
                "" if row.suppressed else row.resumes,
                "yes" if row.suppressed else "no",
            ]
        )
    writer.writerow([])
    writer.writerow(["Branch", "Criterion", "Average (0-100)", "Students", "Suppressed"])
    for cell in data.heatmap:
        writer.writerow(
            [
                cell.branch,
                cell.criterion,
                "" if cell.suppressed else cell.value,
                cell.students,
                cell.suppressed,
            ]
        )
    writer.writerow([])
    writer.writerow(["KPI", "Value"])
    writer.writerow(["Total students", data.kpis.total_students])
    writer.writerow(["Active 30d", data.kpis.active_30d])
    writer.writerow(["Interviews completed", data.kpis.interviews_completed])
    writer.writerow(["Average readiness", data.kpis.avg_readiness])
    writer.writerow(["Readiness formula", data.readiness_formula])
    audit.log(
        db,
        actor=user,
        action="officer.export_csv",
        subject_kind="college",
        subject_id=college.id,
        request=request,
    )
    db.commit()
    filename = f"placemate-{college.code.lower()}-readiness.csv"
    return Response(
        content=buffer.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/student/{student_id}")
def student_drilldown(student_id: str, user: OfficerUser, db: DbSession, request: Request) -> dict:
    """Individual data ONLY for students who opted in through the consent ledger."""
    import uuid

    from app.core.errors import NotFoundError
    from app.services import consent as consent_service

    college = get_college(db, user)
    try:
        target_id = uuid.UUID(student_id)
    except ValueError as exc:
        raise NotFoundError("Student not found") from exc
    student = db.get(User, target_id)
    if student is None or student.college_id != college.id or student.role != Role.STUDENT.value:
        raise NotFoundError("Student not found")
    if not consent_service.college_visibility(db, student.id):
        raise NotFoundError("Student not found")
    from app.services import readiness
    from app.services.dashboard import build_student_dashboard

    dashboard = build_student_dashboard(db, student, college)
    audit.log(
        db,
        actor=user,
        action="officer.export_individual",
        subject_kind="user",
        subject_id=student.id,
        request=request,
    )
    db.commit()
    return {
        "id": str(student.id),
        "name": student.name,
        "branch": student.branch,
        "readiness": readiness.compute(db, student).as_dict(),
        "interview_score": dashboard.interview_score,
        "resume_score": dashboard.resume_score,
        "completed_interviews": dashboard.completed_interviews,
        "opt_in": True,
    }


@router.get("/engagement")
def engagement(user: OfficerUser, db: DbSession) -> dict:
    """Pseudonymous funnel counts. Empty when analytics is disabled."""
    college = get_college(db, user)
    if not is_enabled("ANALYTICS_ENABLED"):
        return {"enabled": False, "metrics": {}}
    from app.services.analytics_events import funnel_metric

    return {"enabled": True, "metrics": funnel_metric(db, college.id)}
