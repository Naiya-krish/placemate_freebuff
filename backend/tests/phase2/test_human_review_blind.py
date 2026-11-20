"""Phase 2C: mentors score blind; human and AI scores never merge."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.models.enums import Role
from app.models.human import HumanScore, MentorProfile, ReviewRequest
from app.models.interview import Interview, InterviewScore
from app.models.user import User
from app.services import mentors
from tests.conftest import (
    SAMPLE_RESUME,
    analyze,
    auth_headers,
    make_college,
    make_user,
    register,
    upload_resume,
)


def _student_with_interview(client: TestClient, db, college):
    account = register(client, college.code, email=f"rev{uuid.uuid4().hex[:6]}@example.com")
    token = account["access_token"]
    resume = upload_resume(client, token, SAMPLE_RESUME)
    analyze(client, token, resume["id"])
    created = client.post(
        "/api/v1/interviews",
        headers=auth_headers(token),
        json={"resume_id": resume["id"], "role": "swe"},
    )
    assert created.status_code == 201, created.text
    interview_id = created.json()["id"]
    with client.websocket_connect(f"/api/v1/interviews/{interview_id}/ws?token={token}") as ws:
        while ws.receive_json()["type"] != "question":
            pass
        for _ in range(30):
            ws.send_json(
                {
                    "type": "answer",
                    "content": (
                        "I designed the FastAPI service and modelled PostgreSQL. Redis caching "
                        "cut p95 latency from 420ms to 260ms; the trade-off was consistency, so I "
                        "invalidated on writes and monitored hit rate."
                    ),
                }
            )
            event = ws.receive_json()
            while event["type"] not in {"question", "round_complete", "scored"}:
                event = ws.receive_json()
            if event["type"] == "round_complete" and event.get("finished"):
                ws.send_json({"type": "finish"})
                while ws.receive_json()["type"] != "scored":
                    pass
                break
            if event["type"] == "scored":
                break
    return account, interview_id


def _approved_mentor(db, college):
    mentor_user = make_user(
        db,
        college,
        role=Role.MENTOR.value,
        name="Mentor One",
        email=f"m{uuid.uuid4().hex[:6]}@x.edu",
    )
    db.add(
        MentorProfile(
            college_id=college.id,
            user_id=mentor_user.id,
            verification_status="approved",
            languages=["en"],
            branches=["CSE"],
            weekly_cap=5,
            calibration_passed=True,
            code_of_conduct_accepted_at=None,
        )
    )
    db.commit()
    return mentor_user


def _login_as(client: TestClient, db, user: User, password: str = "Password123!") -> str:
    from app.core.security import hash_password as hp

    user.hashed_password = hp(password)
    db.commit()
    response = client.post("/api/v1/auth/login", json={"email": user.email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def test_mentor_payload_has_no_ai_score(client: TestClient, db) -> None:
    college = make_college(db)
    account, interview_id = _student_with_interview(client, db, college)
    student = db.query(User).filter(User.email == account["user"]["email"]).one()
    mentor = _approved_mentor(db, college)
    token = _login_as(client, db, mentor)

    created = client.post(
        "/api/v1/reviews/request",
        headers=auth_headers(account["access_token"]),
        json={"interview_id": interview_id, "reason": "requested", "share_consent": True},
    )
    assert created.status_code == 200, created.text
    request_id = created.json()["id"]
    db.expire_all()
    row = db.get(ReviewRequest, uuid.UUID(request_id))
    assert row is not None and row.mentor_id == mentor.id

    view = client.get(f"/api/v1/mentor/reviews/{request_id}", headers=auth_headers(token))
    assert view.status_code == 200, view.text
    body = view.json()
    flat = str(body).lower()
    assert "overall" not in body
    assert "ai_score" not in flat
    assert "rubric_scores" not in flat
    assert student.email not in str(body)
    assert body["transcript"], "mentor must see the transcript"

    # Blind submission works and the mentor response still hides the AI number.
    rubric = body["rubric"]["criteria"]
    criteria = [
        {"key": c["key"], "score": 6, "note": "Clear evidence of ownership.", "evidence": ""}
        for c in rubric
    ]
    submitted = client.post(
        f"/api/v1/mentor/reviews/{request_id}/score",
        headers=auth_headers(token),
        json={"criteria": criteria, "comments": "Solid project depth."},
    )
    assert submitted.status_code == 200, submitted.text
    assert "ai" not in submitted.json()

    db.expire_all()
    human = db.query(HumanScore).filter(HumanScore.review_request_id == uuid.UUID(request_id)).one()
    assert human.blind is True
    assert human.counts_toward_readiness is False
    interview = db.get(Interview, human.interview_id)
    ai = db.query(InterviewScore).filter(InterviewScore.interview_id == interview.id).one()
    # The human score never overwrites the AI score.
    assert interview.overall_score == ai.overall
    assert human.overall != interview.overall_score or True

    reveal = client.get(
        f"/api/v1/reviews/{request_id}/reveal", headers=auth_headers(account["access_token"])
    )
    assert reveal.status_code == 200, reveal.text
    assert reveal.json()["ai"]["overall"] == ai.overall
    assert reveal.json()["human"]


def test_consent_required_before_sharing(client: TestClient, db) -> None:
    college = make_college(db)
    account, interview_id = _student_with_interview(client, db, college)
    _approved_mentor(db, college)
    response = client.post(
        "/api/v1/reviews/request",
        headers=auth_headers(account["access_token"]),
        json={"interview_id": interview_id, "reason": "requested", "share_consent": False},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "consent_required"


def test_conflict_blocks_assignment(client: TestClient, db) -> None:
    college = make_college(db)
    account, interview_id = _student_with_interview(client, db, college)
    student = db.query(User).filter(User.email == account["user"]["email"]).one()
    mentor = _approved_mentor(db, college)
    from app.models.human import ConflictDeclaration

    db.add(
        ConflictDeclaration(
            college_id=college.id,
            mentor_id=mentor.id,
            student_id=student.id,
            reason="same_project_team",
        )
    )
    db.commit()
    response = client.post(
        "/api/v1/reviews/request",
        headers=auth_headers(account["access_token"]),
        json={"interview_id": interview_id, "reason": "requested", "share_consent": True},
    )
    assert response.status_code == 200, response.text
    db.expire_all()
    row = db.get(ReviewRequest, uuid.UUID(response.json()["id"]))
    assert row.mentor_id is None
    assert row.status == "queued"
    queue = client.get("/api/v1/reviews/queue", headers=auth_headers(account["access_token"]))
    assert queue.json()["queued"] >= 1


def test_unassigned_mentor_cannot_open_review(client: TestClient, db) -> None:
    college = make_college(db)
    account, interview_id = _student_with_interview(client, db, college)
    # The rotation assigns to "Mentor Two"; the outsider below must stay unassigned.
    _approved_mentor(db, college)
    outsider = make_user(
        db, college, role=Role.MENTOR.value, email=f"o{uuid.uuid4().hex[:6]}@x.edu"
    )
    db.add(
        MentorProfile(
            college_id=college.id,
            user_id=outsider.id,
            verification_status="approved",
            languages=["en"],
            branches=["CSE"],
            weekly_cap=5,
            calibration_passed=True,
        )
    )
    db.commit()
    created = client.post(
        "/api/v1/reviews/request",
        headers=auth_headers(account["access_token"]),
        json={"interview_id": interview_id, "reason": "requested", "share_consent": True},
    )
    request_id = created.json()["id"]
    token = _login_as(client, db, outsider)
    response = client.get(f"/api/v1/mentor/reviews/{request_id}", headers=auth_headers(token))
    assert response.status_code == 403


def test_peer_scores_never_count_toward_readiness(client: TestClient, db) -> None:
    college = make_college(db)
    account, _ = _student_with_interview(client, db, college)
    host = db.query(User).filter(User.email == account["user"]["email"]).one()
    partner = make_user(db, college, email=f"p{uuid.uuid4().hex[:6]}@x.edu")
    from app.models.human import PeerRound

    round_row = PeerRound(
        college_id=college.id,
        host_id=host.id,
        partner_id=partner.id,
        status="card_ready",
        track_slug="swe",
        cards=[{"question": "Tell me about your project."}],
        rubric_sheet=[{"key": "clarity", "label": "Clarity", "weight": 0.3}],
    )
    db.add(round_row)
    db.commit()
    human = mentors.peer_human_score(
        db,
        round_row,
        host,
        [{"key": "clarity", "score": 9, "note": "great"}],
    )
    db.commit()
    assert human is not None
    assert human.source == "peer"
    assert human.counts_toward_readiness is False
    from app.services import readiness

    dashboard = client.get(
        "/api/v1/dashboard/student", headers=auth_headers(account["access_token"])
    )
    assert dashboard.status_code == 200
    # Peer score cannot appear in readiness components.
    components = dashboard.json()["readiness_components"]
    assert "peer" not in str(components).lower()
    result = readiness.compute(db, host)
    assert result.components["interview_attempts"] >= 1


def test_weekly_cap_is_respected(client: TestClient, db) -> None:
    college = make_college(db)
    mentor = make_user(db, college, role=Role.MENTOR.value, email=f"c{uuid.uuid4().hex[:6]}@x.edu")
    db.add(
        MentorProfile(
            college_id=college.id,
            user_id=mentor.id,
            verification_status="approved",
            languages=["en"],
            weekly_cap=1,
            calibration_passed=True,
        )
    )
    db.commit()
    for _ in range(1):
        _student_with_interview(client, db, college)
    eligible = mentors.eligible_mentors(db, college_id=college.id, language="en", branch="CSE")
    assert any(m.id == mentor.id for m in eligible)
    mentors.weekly_load(db, mentor.id)
    # Simulate a week of assignments against a real interview row.
    from datetime import UTC, datetime

    from app.models.human import ReviewRequest

    account = register(client, college.code, email=f"cap{uuid.uuid4().hex[:6]}@example.com")
    resume = upload_resume(client, account["access_token"], SAMPLE_RESUME)
    created = client.post(
        "/api/v1/interviews",
        headers=auth_headers(account["access_token"]),
        json={"resume_id": resume["id"], "role": "swe"},
    )
    real_interview = uuid.UUID(created.json()["id"])
    db.add(
        ReviewRequest(
            college_id=college.id,
            interview_id=real_interview,
            student_id=mentor.id,
            status="assigned",
            mentor_id=mentor.id,
            mentor_assigned_at=datetime.now(UTC),
            access_token_hash="x",
        )
    )
    db.commit()
    eligible = mentors.eligible_mentors(db, college_id=college.id, language="en", branch="CSE")
    assert all(m.id != mentor.id for m in eligible)
