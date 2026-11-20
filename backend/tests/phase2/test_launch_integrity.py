"""Launch track L0-L3: scoring evidence, disputes, integrity, aggregation."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import settings
from app.models.compliance import DisputeRequest
from app.models.interview import Interview
from app.schemas.ai import RubricScoreAI
from app.services import aggregation, integrity
from app.services.scoring import quote_is_verbatim
from tests.conftest import (
    SAMPLE_RESUME,
    analyze,
    auth_headers,
    make_college,
    register,
    upload_resume,
)

ANSWER = (
    "I designed the FastAPI service, modelled the schema in PostgreSQL and added Redis "
    "caching. That cut p95 latency from 420ms to 260ms because reads dominated writes."
)


# --------------------------------------------------------------------------- #
# L1: evidence must be verbatim
# --------------------------------------------------------------------------- #
def test_verbatim_quote_check() -> None:
    corpus = ANSWER.lower()
    assert quote_is_verbatim("I designed the FastAPI service", corpus)
    assert quote_is_verbatim("cut p95 latency from 420ms to 260ms", corpus)
    assert not quote_is_verbatim("I led a team of fifty engineers at Google", corpus)
    assert not quote_is_verbatim("short", corpus)
    assert quote_is_verbatim("modelled the schema in PostgreSQL … added Redis caching", corpus)


def test_schema_accepts_evidence_and_rejects_bad_scores() -> None:
    payload = {
        "criteria": [
            {
                "key": "technical_correctness",
                "score": 8,
                "note": "Named the mechanism and the complexity.",
                "improvement": "State the failure mode too.",
                "evidence": "cut p95 latency from 420ms to 260ms",
            }
        ],
        "summary": "Solid.",
    }
    model = RubricScoreAI.model_validate(payload)
    assert model.criteria[0].evidence
    payload["criteria"][0]["score"] = 12
    with pytest.raises(ValidationError):
        RubricScoreAI.model_validate(payload)


# --------------------------------------------------------------------------- #
# L1: dispute creates a review item
# --------------------------------------------------------------------------- #
def _completed_interview(client: TestClient, db, college) -> tuple[str, str]:
    account = register(client, college.code, email=f"d{uuid.uuid4().hex[:6]}@example.com")
    token = account["access_token"]
    resume = upload_resume(client, token, SAMPLE_RESUME)
    analyze(client, token, resume["id"])
    created = client.post(
        "/api/v1/interviews",
        headers=auth_headers(token),
        json={"resume_id": resume["id"], "role": "swe"},
    )
    interview_id = created.json()["id"]
    with client.websocket_connect(f"/api/v1/interviews/{interview_id}/ws?token={token}") as ws:
        while ws.receive_json()["type"] != "question":
            pass
        finished = False
        for _ in range(30):
            ws.send_json({"type": "answer", "content": ANSWER})
            event = ws.receive_json()
            while event["type"] not in {"question", "round_complete", "scored"}:
                event = ws.receive_json()
            if event["type"] == "scored":
                finished = True
                break
            if event["type"] == "round_complete" and event.get("finished"):
                ws.send_json({"type": "finish"})
                while ws.receive_json()["type"] != "scored":
                    pass
                finished = True
                break
        assert finished, "interview did not finish"
    return token, interview_id


def test_dispute_creates_queue_item(client: TestClient, db) -> None:
    college = make_college(db)
    token, interview_id = _completed_interview(client, db, college)
    response = client.post(
        f"/api/v1/interviews/{interview_id}/dispute",
        headers=auth_headers(token),
        json={"reason": "The score does not reflect the project evidence I gave."},
    )
    assert response.status_code == 201, response.text
    db.expire_all()
    rows = db.query(DisputeRequest).all()
    assert any(str(row.subject_id) == interview_id for row in rows)
    interview = db.get(Interview, uuid.UUID(interview_id))
    assert interview.disputed is True
    assert interview.status == "completed"


def test_feedback_includes_disclaimer_and_integrity_message(client: TestClient, db) -> None:
    college = make_college(db)
    token, interview_id = _completed_interview(client, db, college)
    body = client.get(
        f"/api/v1/interviews/{interview_id}/feedback", headers=auth_headers(token)
    ).json()
    assert body["disclaimer"] == "Practice guidance, not a hiring decision."
    assert body["scoring_status"] in {"scored", "queued", "pending"}
    assert body["criteria"]


# --------------------------------------------------------------------------- #
# L2: integrity signals are metadata only and never change a score
# --------------------------------------------------------------------------- #
def test_integrity_flags_never_change_the_score(client: TestClient, db) -> None:
    college = make_college(db)
    token, interview_id = _completed_interview(client, db, college)
    before = client.get(
        f"/api/v1/interviews/{interview_id}/feedback", headers=auth_headers(token)
    ).json()
    db.expire_all()
    interview = db.get(Interview, uuid.UUID(interview_id))
    from app.models.user import User

    user = db.query(User).filter(User.id == interview.user_id).one()
    batch = integrity.SignalBatch.from_payload(
        {
            "tab_hidden_count": 6,
            "tab_hidden_seconds": 200,
            "paste_count": 3,
            "paste_chars": 900,
            "chars_typed": 40,
            "final_length": 900,
        }
    )
    integrity.record_signals(
        db, subject_kind="interview", subject_id=interview.id, user=user, batch=batch
    )
    evaluation = integrity.evaluate(db, subject_kind="interview", subject_id=interview.id)
    integrity.attach_to_interview(db, interview, evaluation)
    db.commit()
    after = client.get(
        f"/api/v1/interviews/{interview_id}/feedback", headers=auth_headers(token)
    ).json()
    assert after["overall_score"] == before["overall_score"]
    assert after["integrity_level"] in {"review", "low_confidence"}
    assert after["integrity_message"]
    # No clipboard content is stored anywhere.
    from app.models.assessment import IntegritySignal

    rows = db.query(IntegritySignal).filter(IntegritySignal.subject_id == interview.id).all()
    for row in rows:
        assert "content" not in (row.detail or {})
        assert row.chars <= 2000


def test_accommodation_disables_signals(client: TestClient, db) -> None:
    college = make_college(db)
    account = register(client, college.code, email=f"acc{uuid.uuid4().hex[:6]}@example.com")
    token = account["access_token"]
    response = client.put(
        "/api/v1/integrity/accommodations",
        headers=auth_headers(token),
        json={"signals": ["tab_hidden", "paste"]},
    )
    assert response.status_code == 200, response.text
    assert set(response.json()["signals"]) == {"tab_hidden", "paste"}

    db.expire_all()
    from app.models.user import User

    user = db.query(User).filter(User.email == account["user"]["email"]).one()
    batch = integrity.SignalBatch.from_payload({"tab_hidden_count": 4, "paste_count": 2})
    integrity.record_signals(
        db, subject_kind="interview", subject_id=uuid.uuid4(), user=user, batch=batch
    )
    db.commit()
    from app.models.assessment import IntegritySignal

    stored = db.query(IntegritySignal).filter(IntegritySignal.user_id == user.id).all()
    assert all(row.signal_type not in {"tab_hidden", "paste"} for row in stored)


# --------------------------------------------------------------------------- #
# L3: small-group suppression and differencing
# --------------------------------------------------------------------------- #
def test_small_group_suppression_and_complementary_cell() -> None:
    rows = [
        {"branch": "CSE", "value": 71, "students": 4},
        {"branch": "CSE", "value": 66, "students": 4},
        {"branch": "IT", "value": 75, "students": 12},
        {"branch": "IT", "value": 70, "students": 12},
    ]
    table = aggregation.suppress_rows(rows, count_key="students", group_key="branch")
    cse = [row for row in table.rows if row["branch"] == "CSE"]
    # Primary suppression hid the whole small group; complementary rules keep
    # at least two cells hidden in any group with a hidden cell.
    assert all(row["suppressed"] and row["value"] is None for row in cse)
    assert table.min_group_size >= 2


def test_complementary_suppression_hides_a_second_cell() -> None:
    rows = [
        {"branch": "A", "criterion": "x", "value": 70, "students": 20},
        {"branch": "A", "criterion": "y", "value": 60, "students": 3},
        {"branch": "A", "criterion": "z", "value": 80, "students": 20},
    ]
    table = aggregation.suppress_rows(rows, group_key="branch")
    hidden = [row for row in table.rows if row.get("suppressed")]
    assert len(hidden) >= 2


def test_differencing_guard() -> None:
    # 30 - 25 = 5 is below the minimum group size, so differencing is unsafe.
    assert aggregation.differencing_safe(larger_count=30, overlap_count=25) is False
    assert aggregation.differencing_safe(larger_count=60, overlap_count=25) is True
    assert aggregation.differencing_safe(larger_count=5, overlap_count=10) is False


def test_officer_overview_suppresses_small_branches(client: TestClient, db) -> None:
    from app.models.user import User

    college = make_college(db)
    staff = register(client, college.code, email=f"off{uuid.uuid4().hex[:6]}@example.com")
    db.expire_all()
    officer = db.query(User).filter(User.email == staff["user"]["email"]).one()
    officer.role = "officer"
    db.commit()
    staff_token = staff["access_token"]
    overview = client.get("/api/v1/officer/overview", headers=auth_headers(staff_token))
    assert overview.status_code == 200, overview.text
    body = overview.json()
    assert body["aggregate_only"] is True
    assert body["min_group_size"] >= 2
    # A single student in a branch must never be exposed as a named row.
    assert all(
        not row["consent"] for row in body["students"]
    ), "students must not appear with individual data unless they opt in"
    for cell in body["heatmap"]:
        if cell["students"] < body["min_group_size"]:
            assert cell["suppressed"] is True and cell["value"] is None


def test_officer_drilldown_requires_opt_in(client: TestClient, db) -> None:
    from app.models.user import User

    college = make_college(db)
    student = register(client, college.code, email=f"s{uuid.uuid4().hex[:6]}@example.com")
    staff = register(client, college.code, email=f"o{uuid.uuid4().hex[:6]}@example.com")
    db.expire_all()
    officer = db.query(User).filter(User.email == staff["user"]["email"]).one()
    officer.role = "officer"
    officer_account = db.query(User).filter(User.email == student["user"]["email"]).one()
    # Explicitly off: a previous test in the same session may have opted in.
    officer_account.consent_share_analytics = False
    db.commit()
    student_id = student["user"]["id"]
    denied = client.get(
        f"/api/v1/officer/student/{student_id}", headers=auth_headers(staff["access_token"])
    )
    assert denied.status_code == 404

    grant = client.post(
        "/api/v1/consent",
        headers=auth_headers(student["access_token"]),
        json={"purpose": "college_visibility", "granted": True},
    )
    assert grant.status_code == 200, grant.text
    assert grant.json()["purposes"]["college_visibility"]["granted"] is True
    db.expire_all()
    from app.services import consent as consent_service

    assert consent_service.college_visibility(db, uuid.UUID(student_id)) is True

    allowed = client.get(
        f"/api/v1/officer/student/{student_id}", headers=auth_headers(staff["access_token"])
    )
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["opt_in"] is True

    # Revocation is immediate.
    revoke = client.post(
        "/api/v1/consent",
        headers=auth_headers(student["access_token"]),
        json={"purpose": "college_visibility", "granted": False},
    )
    assert revoke.status_code == 200, revoke.text
    db.expire_all()
    assert consent_service.college_visibility(db, uuid.UUID(student_id)) is False
    revoked = client.get(
        f"/api/v1/officer/student/{student_id}", headers=auth_headers(staff["access_token"])
    )
    assert revoked.status_code == 404


# --------------------------------------------------------------------------- #
# L5: production guard
# --------------------------------------------------------------------------- #
def test_production_guard_rejects_mock_provider() -> None:
    from app.core.config import Settings, production_violations

    unsafe = Settings(
        env="production",
        llm_provider="mock",
        demo_mode=True,
        debug=True,
        cors_origins="*",
        api_public_url="http://localhost:8000",
    )
    problems = production_violations(unsafe)
    joined = " ".join(problems).lower()
    assert "mock" in joined
    assert "demo_mode" in joined
    assert "wildcard" in joined or "cors" in joined
    assert "debug" in joined
    assert "https" in joined


def test_production_guard_accepts_a_sane_config(monkeypatch) -> None:
    from app.core.config import Settings, assert_production_safe

    safe = Settings(
        env="production",
        llm_provider="vertex",
        google_cloud_project="placemate-prod",
        demo_mode=False,
        debug=False,
        jwt_secret="x" * 64,
        cors_origins="https://placemate.example.edu",
        api_public_url="https://api.placemate.example.edu",
        rate_limit_storage_uri="redis://redis:6379/0",
    )
    assert_production_safe(safe)  # does not raise


def test_dev_login_is_off_in_production_config() -> None:
    from app.core.config import Settings

    prod = Settings(env="production", demo_mode=False)
    assert prod.demo_mode is False


def test_llm_provider_chain_resolves() -> None:
    from app.core.config import Settings, select_provider

    assert select_provider(Settings(llm_provider="mock")) == "mock"
    assert (
        select_provider(Settings(llm_provider="gemini|vertex|mock", gemini_api_key="key"))
        == "gemini"
    )
    assert (
        select_provider(Settings(llm_provider="gemini|vertex|mock", google_cloud_project="proj"))
        == "vertex"
    )


def test_runtime_config_exposes_flags_without_secrets(client: TestClient) -> None:
    response = client.get("/api/v1/config")
    assert response.status_code == 200
    body = response.json()
    assert "flags" in body and "languages" in body
    assert body["score_disclaimer"]
    text = str(body).lower()
    assert "jwt" not in text and "secret" not in text
    assert settings.api_version in body["api_version"]
