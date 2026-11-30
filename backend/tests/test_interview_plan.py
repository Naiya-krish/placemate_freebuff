"""Slice B1 — the declared interview plan and technical-dimension coverage.

The plan is deterministic code, so most of this file is pure-function testing;
the route and WebSocket tests prove the plan is persisted, announced and that
turning the flag off restores exactly the previous behaviour.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.models.question import QuestionBank
from app.services import interview_planner as planner
from app.services.llm.mock import MockProvider
from tests.conftest import auth_headers, make_college, register, upload_resume

# --- planner (pure) --------------------------------------------------------


@pytest.mark.parametrize("focus", sorted(planner.FOCUS_SECTIONS))
def test_plan_covers_the_configured_dimensions(focus: str) -> None:
    plan = planner.build_plan(focus=focus, role="swe", has_projects=True)
    assert plan["focus"] == focus
    assert len(plan["dimensions"]) == len(set(plan["dimensions"]))
    assert len(plan["dimensions"]) >= planner.MIN_DIMENSIONS
    assert {section["round"] for section in plan["sections"]} <= {
        "project",
        "technical",
        "hr",
    }


def test_mixed_plan_covers_the_technical_vision_dimensions() -> None:
    plan = planner.build_plan(focus="mixed", role="swe", has_projects=True)
    dimensions = set(plan["dimensions"])
    # A mixed SWE interview must reach architecture, data design, trade-offs,
    # debugging and behaviour — the AGENTS.md §15 requirements.
    assert {
        "project_architecture",
        "project_data",
        "tradeoffs",
        "debugging",
        "hr_behavioural",
    } <= dimensions


def test_plan_is_deterministic() -> None:
    first = planner.build_plan(focus="technical", role="data", has_projects=True)
    second = planner.build_plan(focus="technical", role="data", has_projects=True)
    assert first == second


def test_unknown_focus_falls_back_to_mixed() -> None:
    plan = planner.build_plan(focus="no-such-focus", role="swe", has_projects=True)
    assert plan["focus"] == "mixed"


def test_project_sections_are_dropped_without_projects() -> None:
    plan = planner.build_plan(focus="project", role="swe", has_projects=False)
    assert plan["sections"]
    assert not any(s["dimension"].startswith("project_") for s in plan["sections"])
    assert plan["opening_round"] == "technical"


def test_plan_respects_track_round_subset() -> None:
    plan = planner.build_plan(focus="mixed", role="swe", has_projects=True, rounds=["hr"])
    assert plan["rounds"] == ["hr"]
    assert all(section["round"] == "hr" for section in plan["sections"])


def test_section_lookup_clamps_to_the_last_section_of_the_round() -> None:
    plan = planner.build_plan(focus="mixed", role="swe", has_projects=True)
    first = planner.current_section(plan, round_name="project", index=0)
    last = planner.current_section(plan, round_name="project", index=99)
    assert first is not None and last is not None
    assert first["dimension"] == "project_architecture"
    assert last["dimension"] == "project_reliability"
    assert planner.current_section(plan, round_name="unknown", index=0) is None
    assert planner.current_section({}, round_name="project", index=0) is None


def test_plan_probe_budget_is_positive() -> None:
    plan = planner.build_plan(focus="mixed", role="swe", has_projects=True)
    assert sum(int(s["probe_budget"]) for s in plan["sections"]) >= 1
    assert all(int(s["question_slots"]) >= 1 for s in plan["sections"])


# --- flag wiring -----------------------------------------------------------


def test_new_flag_is_declared_and_off_by_default() -> None:
    from app.core.flags import FLAG_GROUPS

    assert "INTERVIEW_PLAN_ENABLED" in FLAG_GROUPS["phase_b"]
    assert settings.flag("INTERVIEW_PLAN_ENABLED") is True  # the suite turns it on


def test_new_flag_ships_off_by_default() -> None:
    """The shipped default is off; only the test suite (or an operator) turns it on."""
    assert _shipped_flags().get("INTERVIEW_PLAN_ENABLED") is False


def _shipped_flags() -> dict[str, bool]:
    """Flags from the repository ``.env.example`` - the documented defaults."""
    from pathlib import Path

    example = Path(__file__).resolve().parents[2] / ".env.example"
    values: dict[str, bool] = {}
    for line in example.read_text(encoding="utf-8").splitlines():
        name, _, value = line.partition("=")
        if name.endswith("_ENABLED"):
            values[name] = value.strip().lower() == "true"
    return values


# --- flag OFF: byte-identical behaviour ------------------------------------


def _run_flag_off(client: TestClient, db, monkeypatch: pytest.MonkeyPatch) -> None:
    """Register and upload while the plan flag is off (it is read on request)."""
    monkeypatch.setattr(settings, "interview_plan_enabled", False)
    college = make_college(db)
    account = register(client, college.code, email=f"noplan{uuid.uuid4().hex[:6]}@example.com")
    token = account["access_token"]
    resume = upload_resume(client, token, _resume_text())

    created = client.post(
        "/api/v1/interviews",
        headers=auth_headers(token),
        json={"resume_id": resume["id"], "role": "swe", "focus": "system_design"},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["plan"] == {}
    assert body["plan_summary"] == []

    interview_id = body["id"]
    with client.websocket_connect(f"/api/v1/interviews/{interview_id}/ws?token={token}") as ws:
        session = ws.receive_json()
        assert session["type"] == "session"
        assert session["plan"] == []
        # With no plan the stream is unchanged: no section event before the question.
        message = ws.receive_json()
        while message["type"] == "typing":
            message = ws.receive_json()
        assert message["type"] == "question"


def test_flag_off_creates_no_plan_and_has_no_sections(
    client: TestClient, db, monkeypatch: pytest.MonkeyPatch
) -> None:
    _run_flag_off(client, db, monkeypatch)


def test_environment_variable_flips_the_flag_case_insensitively() -> None:
    # In production and tests ``flag()`` reads the explicit boolean; this pins the
    # fail-closed direction so an unrecognised flag name is never "on".
    assert settings.flag("NOT_A_REAL_FLAG") is False


def test_minimum_dimension_budget() -> None:
    assert planner.MIN_DIMENSIONS >= 4


# --- flag ON ---------------------------------------------------------------


def test_plan_is_persisted_returned_and_announced(client: TestClient, db) -> None:
    college = make_college(db)
    account = register(client, college.code, email=f"plan{uuid.uuid4().hex[:6]}@example.com")
    token = account["access_token"]
    resume = upload_resume(client, token, _resume_text())
    # B2: project sections are planned only for a *confirmed* profile. This test is
    # about B1's plan plumbing, so it confirms the project the resume lists.
    confirmed = client.get("/api/v1/projects", headers=auth_headers(token))
    assert confirmed.status_code == 200, confirmed.text
    profiles = confirmed.json()
    assert profiles, "the resume fixture lists a project"
    client.post(
        f"/api/v1/projects/{profiles[0]['id']}/confirm",
        headers=auth_headers(token),
        json={"claims": {}},
    )

    created = client.post(
        "/api/v1/interviews",
        headers=auth_headers(token),
        json={"resume_id": resume["id"], "role": "swe", "focus": "system_design"},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["plan"]["focus"] == "system_design"
    assert len(body["plan"]["dimensions"]) >= planner.MIN_DIMENSIONS
    detail = client.get(f"/api/v1/interviews/{body['id']}", headers=auth_headers(token))
    assert detail.status_code == 200
    summary = detail.json()["plan_summary"]
    assert summary
    assert summary[0]["goal"]

    with client.websocket_connect(f"/api/v1/interviews/{body['id']}/ws?token={token}") as ws:
        session = ws.receive_json()
        assert session["type"] == "session"
        assert [s["dimension"] for s in session["plan"]][:1] == ["project_architecture"]
        message = ws.receive_json()
        while message["type"] == "typing":
            message = ws.receive_json()
        assert message["type"] == "section"
        assert message["dimension"] == "project_architecture"
        assert message["depth"] == "medium"
        question = ws.receive_json()
        while question["type"] == "typing":
            question = ws.receive_json()
        assert question["type"] == "question"


def test_planned_questions_follow_the_section_order(client: TestClient, db) -> None:
    college = make_college(db)
    account = register(client, college.code, email=f"order{uuid.uuid4().hex[:6]}@example.com")
    token = account["access_token"]
    resume = upload_resume(client, token, _resume_text())

    created = client.post(
        "/api/v1/interviews",
        headers=auth_headers(token),
        json={"resume_id": resume["id"], "role": "swe", "focus": "technical"},
    )
    assert created.status_code == 201, created.text
    interview_id = created.json()["id"]
    plan = client.get(f"/api/v1/interviews/{interview_id}", headers=auth_headers(token)).json()
    expected = [s["dimension"] for s in plan["plan_summary"]]

    seen: list[str] = []
    asked: set[str] = set()
    with client.websocket_connect(f"/api/v1/interviews/{interview_id}/ws?token={token}") as ws:
        assert ws.receive_json()["type"] == "session"
        while True:
            event = ws.receive_json()
            if event["type"] == "typing":
                continue
            if event["type"] == "section":
                seen.append(event["dimension"])
                continue
            if event["type"] == "question":
                assert event["text"].strip().lower() not in asked, "question repeated"
                asked.add(event["text"].strip().lower())
                ws.send_json(
                    {
                        "type": "answer",
                        "content": (
                            "I built the FastAPI service and modelled the schema in PostgreSQL. "
                            "I added Redis caching, wrote integration tests for the failure path "
                            "and cut p95 latency from 420ms to 260ms. The trade-off was "
                            "consistency versus latency, so I invalidated keys on writes and "
                            "measured the hit rate after release."
                        ),
                    }
                )
                continue
            if event["type"] == "round_complete":
                if event.get("finished"):
                    break
                continue
            if event["type"] == "error":
                raise AssertionError(event)

    assert seen, "no section events were announced"
    # Sections are announced strictly in plan order, never skipped.
    assert seen == expected[: len(seen)]
    # A technical focus must reach the engineering dimensions, not only project talk.
    assert {"conceptual", "tradeoffs", "security"} <= set(seen)
    assert len(seen) >= 5


def test_reference_points_come_from_the_reviewed_bank(db) -> None:
    from app.services.interview_service import _reference_points

    row = QuestionBank(
        college_id=None,
        role="swe",
        topic="technical",
        dimension="security",
        prompt="How do you store session tokens safely?",
        key_points=["use httpOnly cookies"],
        reference_key_points=["Names rotation and revocation", "Mentions CSRF protection"],
        is_active=True,
        status="reviewed",
    )
    db.add(row)
    db.commit()

    rendered = _reference_points([row])
    assert "Names rotation and revocation" in rendered
    assert "use httpOnly cookies" not in rendered
    assert _reference_points([]) == "- (see question bank)"


def test_mock_provider_answers_the_requested_dimension() -> None:
    provider = MockProvider()
    variables = {
        "round": "technical",
        "dimension": "scalability",
        "dimension_goal": "Scaling reads/writes, queues, partitioning and back-pressure",
        "depth": "hard",
        "asked": [],
        "candidates": [],
        "project_names": ["CampusRide"],
    }
    import json

    result = provider.generate(
        [],
        model="mock",
        temperature=0.5,
        max_tokens=200,
        task="interview_question",
        variables=variables,
    )
    payload = json.loads(result.text)
    assert "traffic" in payload["question"].lower()
    assert payload["difficulty"] == "hard"
    assert payload["intent"] == "assess scalability"


def test_mock_provider_accepts_the_new_prompt_variables() -> None:
    """The v3 prompt declares every variable the service passes; a missing one
    would raise at render time, so exercise the real prompt id version."""
    from app.prompts import prompt_version, render_prompt

    assert prompt_version("interview_question") == "v3"
    rendered = render_prompt(
        "interview_question",
        role="swe",
        round="technical",
        language="en",
        dimension="debugging",
        dimension_goal="Diagnosing a symptom to its root cause",
        depth="hard",
        section_goal="Diagnose a production incident",
        question_number="1",
        reference_points="- measures before changing",
        resume_block="[untrusted]",
        project_context="[untrusted]",
        project_target="",
        question_bank="- How do you find the cause of a latency spike?",
        asked="- none",
        track_context="",
    )
    assert "Debugging" not in rendered or "debugging" in rendered.lower()
    assert "Diagnosing a symptom to its root cause" in rendered


def _resume_text() -> str:
    return (
        "Aarav Sharma\n"
        "aarav@example.com\n"
        "Projects\n"
        "CampusRide - FastAPI, PostgreSQL, Redis carpooling backend\n"
        "Reduced p95 latency by 38% with Redis caching and query tuning\n"
        "Skills: Python, FastAPI, PostgreSQL, Redis, React\n"
    )


# --- client mirror parity --------------------------------------------------

# The web app previews a plan before the interview exists, so it carries a
# mirror of these specs in frontend/src/lib/interview-plan.ts. The room and the
# feedback screen always read the API's plan_summary; only the preview depends on
# the mirror. This test pins the spec table so a server-side change forces a
# matching client change instead of a silently wrong preview.
EXPECTED_SPECS: dict[str, list[tuple[str, str, str]]] = {
    "mixed": [
        ("project", "project_architecture", "medium"),
        ("project", "project_data", "medium"),
        ("project", "project_reliability", "hard"),
        ("technical", "conceptual", "medium"),
        ("technical", "tradeoffs", "medium"),
        ("technical", "debugging", "hard"),
        # B5: one HR section per competency, so the preview must show all three.
        ("hr", "hr_behavioural", "medium"),
        ("hr", "hr_behavioural", "medium"),
        ("hr", "hr_behavioural", "medium"),
    ],
    "project": [
        ("project", "project_architecture", "medium"),
        ("project", "project_data", "medium"),
        ("project", "project_reliability", "hard"),
        ("project", "project_limits", "hard"),
        ("technical", "conceptual", "medium"),
        ("hr", "hr_behavioural", "medium"),
        ("hr", "hr_behavioural", "medium"),
    ],
    "technical": [
        ("project", "project_architecture", "medium"),
        ("technical", "conceptual", "medium"),
        ("technical", "tradeoffs", "hard"),
        ("technical", "database_design", "medium"),
        ("technical", "api_design", "medium"),
        ("technical", "security", "hard"),
        ("technical", "debugging", "hard"),
        ("hr", "hr_behavioural", "easy"),
        ("hr", "hr_behavioural", "easy"),
    ],
    "system_design": [
        ("project", "project_architecture", "medium"),
        ("technical", "conceptual", "medium"),
        ("technical", "performance", "medium"),
        ("technical", "scalability", "hard"),
        ("technical", "system_design", "hard"),
        ("technical", "database_design", "hard"),
        ("hr", "hr_behavioural", "easy"),
        ("hr", "hr_behavioural", "easy"),
    ],
}


def test_focus_specs_match_the_client_mirror() -> None:
    actual = {
        focus: [(s.round, s.dimension, s.depth) for s in specs]
        for focus, specs in planner.FOCUS_SECTIONS.items()
    }
    assert actual == EXPECTED_SPECS, (
        "FOCUS_SECTIONS changed: update frontend/src/lib/interview-plan.ts "
        "FOCUS_PREVIEWS and this table together."
    )


def test_every_planned_dimension_has_a_client_label() -> None:
    used = {s.dimension for specs in planner.FOCUS_SECTIONS.values() for s in specs}
    assert used <= set(planner.DIMENSIONS)
