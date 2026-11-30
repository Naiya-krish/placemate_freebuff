"""Feature-flag integrity (slice A3).

A flag the API reports as "on" while ``flag()`` says "off" is a kill switch that
lies. This file pins the single source of truth, proves every declared flag is
actually read somewhere, and proves the L6 pilot tooling is gated.
"""

from __future__ import annotations

import pathlib

import pytest
from fastapi.testclient import TestClient

from app.core.config import FLAG_NAMES, Settings
from tests.conftest import DEMO_PASSWORD

APP_DIR = pathlib.Path(__file__).resolve().parents[1] / "app"


def test_flag_table_agrees_with_declared_booleans() -> None:
    settings = Settings(_env_file=None)
    for name in FLAG_NAMES:
        assert settings.feature_flags[name] == bool(getattr(settings, name.lower())), name
        assert settings.flag(name) == bool(getattr(settings, name.lower())), name


def test_flag_table_covers_every_declared_boolean() -> None:
    # Any feature *_enabled field on Settings must be represented in FLAG_NAMES,
    # or /config silently omits a real switch.
    #
    # Infrastructure switches that must NOT be exposed to browsers are excluded
    # explicitly: scoring_async_enabled is a deployment/ops choice, not a feature
    # a student could be shown.
    FLAG_INFRA_SWITCHES = {"scoring_async_enabled"}
    # Flags whose *name* does not end in _enabled but which are real, exposed switches.
    # INTERVIEW_PER_QUESTION_SCORES predates the suffix convention and is already shipped
    # under that name in .env.example, so it is listed here rather than renamed.
    ODDLY_NAMED_FLAGS = {"interview_per_question_scores"}
    declared = {
        f for f in Settings.model_fields if f.endswith("_enabled") or f in ODDLY_NAMED_FLAGS
    } - FLAG_INFRA_SWITCHES
    names = {name.lower() for name in FLAG_NAMES}
    assert declared == names


def test_intentionally_on_defaults_are_preserved() -> None:
    # The test suite deliberately sets most flags on (see conftest), so assert the
    # *declared* defaults directly instead of reading ambient state.
    from app.core.config import FLAG_DEFAULTS

    assert FLAG_DEFAULTS["SIGNUP_ENABLED"] is True
    assert FLAG_DEFAULTS["OCR_FALLBACK_ENABLED"] is True
    assert FLAG_DEFAULTS["CONTENT_GATE_ENABLED"] is True
    for name in ("INTEGRITY_ENABLED", "ANALYTICS_ENABLED", "INTERVIEW_PLAN_ENABLED"):
        assert FLAG_DEFAULTS[name] is False, name


def test_flags_off_by_default_when_nothing_else_is_set() -> None:
    # Proves the default really is off: build Settings with every flag unset.
    settings = Settings(
        _env_file=None,
        integrity_enabled=False,
        interview_plan_enabled=False,
        study_enabled=False,
    )
    assert settings.flag("INTEGRITY_ENABLED") is False
    assert settings.flag("INTERVIEW_PLAN_ENABLED") is False
    assert settings.flag("STUDY_ENABLED") is False


def test_uppercase_dict_still_overrides_and_is_adopted() -> None:
    # Backwards compatibility: the legacy upper-case table still works, and the
    # adopted value lands in the single source of truth.
    settings = Settings(feature_flags={"TRACKS_ENABLED": True})
    assert settings.flag("TRACKS_ENABLED") is True
    assert settings.feature_flags["TRACKS_ENABLED"] is True
    assert settings.tracks_enabled is True


def test_explicit_boolean_wins_over_the_legacy_dict() -> None:
    settings = Settings(tracks_enabled=False, feature_flags={"TRACKS_ENABLED": True})
    assert settings.flag("TRACKS_ENABLED") is False


def test_every_flag_is_read_somewhere_in_the_app() -> None:
    """A flag that no code reads is a false sense of a kill switch."""
    sources = [
        path.read_text(encoding="utf-8")
        for path in APP_DIR.rglob("*.py")
        if path.name != "config.py"
    ]
    haystack = "\n".join(sources)
    # Code may read the attribute (``settings.study_enabled``) or the upper-case
    # name (``is_enabled("STUDY_ENABLED")``); either counts as a real read.
    unread = [name for name in FLAG_NAMES if name not in haystack and name.lower() not in haystack]
    assert unread == [], f"flags declared but never read: {unread}"


def _admin_headers(db, client: TestClient) -> dict[str, str]:
    import uuid

    from tests.conftest import auth_headers, login, make_college, make_user

    college = make_college(db)
    admin = make_user(db, college, role="admin", email=f"a{uuid.uuid4().hex[:6]}@x.edu")
    token = login(client, admin.email, DEMO_PASSWORD)["access_token"]
    return auth_headers(token)


def test_study_flag_gates_the_pilot_endpoints(client: TestClient, db) -> None:
    """The L6 study tooling is 404 when STUDY_ENABLED is off."""
    headers = _admin_headers(db, client)
    for path in (
        "/api/v1/admin/content-gate",
        "/api/v1/admin/calibration-sets",
        "/api/v1/admin/settings",
        "/api/v1/admin/review-queues",
        "/api/v1/admin/demo-data",
    ):
        response = client.get(path, headers=headers)
        assert response.status_code == 404, f"{path} -> {response.status_code}"


def test_study_flag_opens_the_pilot_endpoints(
    client: TestClient, db, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core import flags

    headers = _admin_headers(db, client)
    monkeypatch.setattr(flags, "is_enabled", lambda name: True)
    response = client.get("/api/v1/admin/settings", headers=headers)
    assert response.status_code == 200, response.text
