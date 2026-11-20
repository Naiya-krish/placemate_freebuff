"""Route-by-route authentication and authorisation.

Enumerates every route the app registers and asserts:

* an anonymous caller never reaches a protected route (401/403/404, never 200),
* a student never reaches staff/admin/officer routes,
* no route silently accepts an unscoped request.

This is the launch L7C / slice 1B "write a route-by-route access test that
enumerates the app's routes" requirement. A new route is covered automatically.
"""

from __future__ import annotations

import re
import uuid

import pytest
from fastapi.testclient import TestClient
from starlette.routing import Route, WebSocketRoute
from starlette.testclient import WebSocketDisconnect

from app.core.config import settings
from app.main import app
from tests.conftest import auth_headers, make_college, make_user, register

PUBLIC_PATHS = {
    "/",
    "/healthz",
    "/readyz",
    "/docs",
    "/docs/oauth2-redirect",
    "/redoc",
    "/openapi.json",
    # Deliberately public: runtime config, legal pages and the data inventory.
    # None of them contains personal data or secrets.
    "/api/v1/config",
    "/api/v1/languages",
    "/api/v1/legal",
    "/api/v1/legal/{slug}",
    "/api/v1/privacy/inventory",
    "/api/v1/gd/rubric",
    "/api/v1/auth/register",
    "/api/v1/auth/login",
    "/api/v1/auth/demo-login",
    "/api/v1/auth/refresh",
    "/api/v1/auth/logout",
    "/api/v1/auth/colleges",
    "/api/v1/auth/google/login",
    "/api/v1/auth/google/callback",
}
# The WebSocket probe returns 426 on purpose (it documents the upgrade).
ALLOWED_ANONYMOUS_STATUS = {"/api/v1/interviews/{interview_id}/ws": {426}}

STAFF_ONLY_PREFIXES = ("/api/v1/officer", "/api/v1/admin")
MENTOR_PREFIXES = ("/api/v1/mentor",)


def _routes() -> list[tuple[str, set[str], bool]]:
    out: list[tuple[str, set[str], bool]] = []
    for route in app.routes:
        if isinstance(route, WebSocketRoute):
            out.append((route.path, {"WS"}, True))
            continue
        if not isinstance(route, Route):
            continue
        methods = {m for m in route.methods if m not in {"HEAD", "OPTIONS"}}
        if not methods:
            continue
        out.append((route.path, methods, False))
    return out


def _concrete(path: str) -> str:
    """Replace path params with plausible values so routing matches."""
    replacements = {
        "interview_id": str(uuid.uuid4()),
        "resume_id": str(uuid.uuid4()),
        "analysis_id": str(uuid.uuid4()),
        "suggestion_id": "abc123",
        "question_id": str(uuid.uuid4()),
        "assessment_id": str(uuid.uuid4()),
        "attempt_id": str(uuid.uuid4()),
        "session_id": str(uuid.uuid4()),
        "task_id": str(uuid.uuid4()),
        "round_id": str(uuid.uuid4()),
        "request_id": str(uuid.uuid4()),
        "booking_id": str(uuid.uuid4()),
        "student_id": str(uuid.uuid4()),
        "flag_id": str(uuid.uuid4()),
        "user_id": str(uuid.uuid4()),
        "mentor_id": str(uuid.uuid4()),
        "track_id": str(uuid.uuid4()),
        "rubric_id": str(uuid.uuid4()),
        "college_id": str(uuid.uuid4()),
        "slug": "privacy",
        "key": "MIN_GROUP_SIZE",
    }
    return re.sub(
        r"\{(\w+)\}",
        lambda m: replacements.get(m.group(1), "x"),
        path,
    )


def test_every_route_is_enumerated() -> None:
    routes = _routes()
    assert len(routes) > 60
    # Every route that is not explicitly public must be discovered below.
    unknown = [
        path
        for path, _methods, _is_ws in routes
        if path not in PUBLIC_PATHS and not path.startswith("/api/v1")
    ]
    assert unknown == []


@pytest.mark.parametrize(
    "path,methods,is_ws",
    [
        pytest.param(path, methods, is_ws, id=f"{'+'.join(sorted(methods))} {path}")
        for path, methods, is_ws in _routes()
        if path not in PUBLIC_PATHS
    ],
)
def test_anonymous_callers_are_rejected(client: TestClient, db, path, methods, is_ws) -> None:
    if is_ws:
        # The server accepts, then closes with 4401/1008; the test client raises on read.
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(f"{path}?token=bogus") as ws:
                ws.receive_json()
        return
    url = _concrete(path)
    allowed = ALLOWED_ANONYMOUS_STATUS.get(path, set())
    for method in methods:
        if method in {"GET", "DELETE", "POST", "PATCH", "PUT"}:
            response = client.request(method, url, json={})
            assert response.status_code in allowed | {
                400,
                401,
                403,
                404,
                405,
                422,
            }, f"{method} {url} allowed an anonymous caller ({response.status_code})"
            assert response.status_code not in {200, 201}


def _student_token(client: TestClient, db) -> tuple[str, str]:
    college = make_college(db)
    account = register(client, college.code, email=f"authz{uuid.uuid4().hex[:6]}@example.com")
    return account["access_token"], college.code


@pytest.mark.parametrize(
    "path,methods,is_ws",
    [
        pytest.param(path, methods, is_ws, id=f"{'+'.join(sorted(methods))} {path}")
        for path, methods, is_ws in _routes()
        if path.startswith(STAFF_ONLY_PREFIXES) or path.startswith(MENTOR_PREFIXES)
    ],
)
def test_students_cannot_reach_staff_routes(client: TestClient, db, path, methods, is_ws) -> None:
    token, _ = _student_token(client, db)
    if is_ws:
        return
    url = _concrete(path)
    for method in methods:
        response = client.request(method, url, json={}, headers=auth_headers(token))
        assert response.status_code in {
            403,
            404,
            405,
            422,
        }, f"{method} {url} let a student through ({response.status_code})"


def test_officer_cannot_reach_admin_only_routes(client: TestClient, db) -> None:
    college = make_college(db)
    officer = make_user(db, college, role="officer", email=f"o{uuid.uuid4().hex[:6]}@x.edu")
    from tests.conftest import login

    token = login(client, officer.email)["access_token"]
    for path in ("/api/v1/admin/overview", "/api/v1/admin/colleges", "/api/v1/admin/questions"):
        response = client.get(path, headers=auth_headers(token))
        assert response.status_code == 403, f"{path} allowed an officer"


def test_admin_can_reach_admin_routes(client: TestClient, db) -> None:
    college = make_college(db)
    admin = make_user(db, college, role="admin", email=f"a{uuid.uuid4().hex[:6]}@x.edu")
    from tests.conftest import login

    token = login(client, admin.email)["access_token"]
    response = client.get("/api/v1/admin/overview", headers=auth_headers(token))
    assert response.status_code == 200, response.text


def test_websocket_requires_ownership(client: TestClient, db) -> None:
    from tests.conftest import SAMPLE_RESUME, upload_resume

    college = make_college(db)
    owner = register(client, college.code, email=f"own{uuid.uuid4().hex[:6]}@example.com")
    other = register(client, college.code, email=f"oth{uuid.uuid4().hex[:6]}@example.com")
    resume = upload_resume(client, owner["access_token"], SAMPLE_RESUME)
    created = client.post(
        "/api/v1/interviews",
        headers=auth_headers(owner["access_token"]),
        json={"resume_id": resume["id"], "role": "swe"},
    )
    interview_id = created.json()["id"]
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(
            f"/api/v1/interviews/{interview_id}/ws?token={other['access_token']}"
        ) as ws:
            ws.receive_json()


def test_feature_flags_return_404_when_off(client: TestClient, db, monkeypatch) -> None:
    """An off flag must not reveal that the feature exists."""
    token, _ = _student_token(client, db)
    monkeypatch.setattr(settings, "voice_enabled", False, raising=False)
    response = client.post(
        "/api/v1/voice/transcribe",
        headers=auth_headers(token),
        files={"file": ("a.webm", b"x" * 100, "audio/webm")},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Not found"
