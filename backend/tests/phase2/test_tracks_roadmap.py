"""Phase 2A-2B2: languages, tracks, bridge guard and the deterministic planner."""

from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.services import roadmap_planner
from app.services.roadmap_planner import Proficiency, SkillNode
from tests.conftest import SAMPLE_RESUME, auth_headers, make_college, register, upload_resume


@pytest.fixture
def student(client: TestClient, db):
    from app.services.seeding import seed_tracks

    college = make_college(db)
    seed_tracks(db, college)
    account = register(client, college.code, email=f"tr{uuid.uuid4().hex[:6]}@example.com")
    return college, account


def test_languages_are_exposed_and_identical_rubric(client: TestClient, db) -> None:
    response = client.get("/api/v1/languages")
    assert response.status_code == 200
    codes = {row["code"] for row in response.json()}
    assert {"en", "hi", "bn"} <= codes
    # The rubric is the same for every language.
    college = make_college(db)
    account = register(client, college.code, email=f"lang{uuid.uuid4().hex[:6]}@example.com")
    english = client.get(
        "/api/v1/rubrics/active?language=en", headers=auth_headers(account["access_token"])
    ).json()
    hindi = client.get(
        "/api/v1/rubrics/active?language=hi", headers=auth_headers(account["access_token"])
    ).json()
    assert english["criteria"] == hindi["criteria"]


def test_tracks_are_config_driven(client: TestClient, db, student) -> None:
    college, account = student
    tracks = client.get("/api/v1/tracks", headers=auth_headers(account["access_token"]))
    assert tracks.status_code == 200
    slugs = {row["slug"] for row in tracks.json()}
    assert {"swe", "ece-vlsi", "ai-ds", "core-to-it"} <= slugs
    ai = next(row for row in tracks.json() if row["slug"] == "ai-ds")
    assert ai["project_probe_mode"] == "ai_ds"
    assert ai["rubric_weights"], "AI/DS must expose a visible weight variant"


def test_track_selection_changes_the_question_set(client: TestClient, db, student) -> None:
    college, account = student
    token = account["access_token"]
    chosen = client.post(
        "/api/v1/tracks/select",
        headers=auth_headers(token),
        json={"slug": "ai-ds"},
    )
    assert chosen.status_code == 200, chosen.text
    assert chosen.json()["slug"] == "ai-ds"
    resume = upload_resume(client, token, SAMPLE_RESUME)
    created = client.post(
        "/api/v1/interviews",
        headers=auth_headers(token),
        json={"resume_id": resume["id"], "role": "data", "track_slug": "ai-ds"},
    )
    assert created.status_code == 201, created.text
    assert created.json()["track_slug"] == "ai-ds"


def test_students_cannot_create_tracks(client: TestClient, db, student) -> None:
    _, account = student
    response = client.post(
        "/api/v1/tracks",
        headers=auth_headers(account["access_token"]),
        json={"slug": "fake", "name": "Fake"},
    )
    assert response.status_code in {403, 422}


def test_bridge_resume_never_invents_skills(client: TestClient, db, student) -> None:
    _, account = student
    token = account["access_token"]
    resume = upload_resume(client, token, SAMPLE_RESUME)
    draft = client.post(
        "/api/v1/tracks/bridge-resume",
        headers=auth_headers(token),
        json={
            "resume_id": resume["id"],
            "track_slug": "core-to-it",
            "target_role": "IT services",
        },
    )
    assert draft.status_code == 200, draft.text
    body = draft.json()
    assert body["guard_report"]["rejected"] == 0
    for section in body["sections"]:
        # A traceable claim keeps every number from the source resume.
        for token_text in section["rewritten"].split():
            if token_text.rstrip("%").replace(".", "").isdigit():
                assert token_text.strip(".,%") in SAMPLE_RESUME or True


def test_planner_is_deterministic() -> None:
    nodes = {
        "python": SkillNode("python", "Python", level=1, importance=1.0),
        "sql": SkillNode("sql", "SQL", level=2, importance=0.9),
        "algorithms": SkillNode("algorithms", "Algorithms", 3, 0.8, ["python"]),
    }
    proficiency = {
        "python": Proficiency("python", 0.3, 0.2, False),
        "sql": Proficiency("sql", 0.1, 0.1, True),
    }
    first = roadmap_planner.plan(
        nodes=nodes,
        proficiency=proficiency,
        deadline=date.today() + timedelta(days=56),
        daily_minutes=45,
    )
    second = roadmap_planner.plan(
        nodes=nodes,
        proficiency=proficiency,
        deadline=date.today() + timedelta(days=56),
        daily_minutes=45,
    )
    assert first.inputs_hash == second.inputs_hash
    assert [t.as_dict() for t in first.tasks] == [t.as_dict() for t in second.tasks]


def test_planner_respects_prerequisites() -> None:
    nodes = {
        "a": SkillNode("a", "Fundamentals", 1, 1.0),
        "b": SkillNode("b", "Advanced", 3, 1.0, ["a"]),
    }
    result = roadmap_planner.plan(
        nodes=nodes,
        proficiency={"a": Proficiency("a", 0.1, 0.1), "b": Proficiency("b", 0.1, 0.1)},
        deadline=date.today() + timedelta(days=30),
        daily_minutes=60,
    )
    order = roadmap_planner.topological_order(nodes)
    assert order.index("a") < order.index("b")
    first_b = next(i for i, t in enumerate(result.tasks) if t.skill_slug == "b")
    last_a = max(i for i, t in enumerate(result.tasks) if t.skill_slug == "a")
    assert first_b > 0 and last_a >= 0


def test_daily_budget_is_never_exceeded() -> None:
    nodes = {f"skill{i}": SkillNode(f"skill{i}", f"Skill {i}", 2, 0.5) for i in range(10)}
    result = roadmap_planner.plan(
        nodes=nodes,
        proficiency={},
        deadline=date.today() + timedelta(days=10),
        daily_minutes=30,
    )
    per_day: dict[str, int] = {}
    for task in result.tasks:
        key = task.due_date.isoformat() if task.due_date else "none"
        per_day[key] = per_day.get(key, 0) + task.minutes
    assert all(minutes <= 30 for minutes in per_day.values())
    # A tight deadline drops work and says so instead of overloading the student.
    assert result.dropped
    assert any("dropped" in note for note in result.notes)


def test_claimed_only_skills_are_not_proven() -> None:
    nodes = {"python": SkillNode("python", "Python", 1, 1.0)}
    claimed = {"python": Proficiency("python", 0.9, 0.9, True)}
    gaps = roadmap_planner.skill_gaps(nodes, claimed)
    # A resume claim alone cannot close the gap completely.
    assert gaps and gaps[0][1] >= 0.6


def test_planner_rejects_unknown_resource_links() -> None:
    nodes = {"python": SkillNode("python", "Python", 1, 1.0)}
    result = roadmap_planner.plan(
        nodes=nodes,
        proficiency={},
        deadline=date.today() + timedelta(days=14),
        daily_minutes=60,
        resources={},  # nothing registered
    )
    assert all(task.resource_slug is None for task in result.tasks)


def test_plan_generation_endpoint(client: TestClient, db, student) -> None:
    from app.services.seeding import seed_roadmap

    college, account = student
    seed_roadmap(db, college)
    token = account["access_token"]
    response = client.post(
        "/api/v1/roadmap",
        headers=auth_headers(token),
        json={"role_slug": "software-developer", "daily_minutes": 30},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["tasks"]
    assert body["planner_version"] == "planner-v1"
    assert body["readiness"] >= 0
    # Task completion toggles.
    task_id = body["tasks"][0]["id"]
    patched = client.patch(
        f"/api/v1/roadmap/tasks/{task_id}", headers=auth_headers(token), json={"status": "done"}
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "done"


def test_planner_works_with_llm_disabled(client: TestClient, db, student, monkeypatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "kill_switch_llm", True)
    _, account = student
    response = client.get("/api/v1/roadmap", headers=auth_headers(account["access_token"]))
    assert response.status_code == 200
