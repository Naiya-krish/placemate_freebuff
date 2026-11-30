"""Slice B5 - competency-based HR depth.

Grouped by the promise each test defends:

* **Coverage** - an HR round asks *different* competencies, and the plan says which, so
  ">= 3 competencies" is a property of the plan document rather than a hope.
* **STAR** - a behavioural answer missing its Result or Action earns a probe, and a
  complete one does not. Checked by the same deterministic detector the UI uses.
* **No repeated opener** - "tell me about yourself" is never asked twice.
* **Flag** - off is the pre-B5 plan, byte for byte in shape.
* **Library** - the student's own stories are tenant isolated, and only they can read them.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, settings
from app.services import competencies, interview_planner
from app.services.competencies import detect_star, is_opener, star_trigger
from tests.conftest import auth_headers, make_college, register

# --- STAR fixtures ----------------------------------------------------------

STAR_FULL = (
    "When I was in my second-year project we had a deadline in two weeks. My task was to own "
    "the database migration. So I wrote a rollback script first, then I ran the migration on a "
    "copy. As a result we cut the migration risk from a full day to twenty minutes."
)
STAR_NO_RESULT = (
    "When I was in my second-year project we had a deadline, and I was responsible for the "
    "database migration, so I wrote a rollback script and ran it on a copy."
)
STAR_NO_ACTION = (
    "When I was in my second-year project we had a deadline and my task was the migration. "
    "As a result we shipped on time."
)
NON_BEHAVIOURAL = "Kubernetes schedules pods onto nodes using a control plane with an etcd store."


# --- taxonomy and coverage --------------------------------------------------


def test_the_taxonomy_has_enough_competencies_to_cover_a_round() -> None:
    assert len(competencies.COMPETENCY_KEYS) >= competencies.MIN_COMPETENCIES
    assert len(set(competencies.COMPETENCY_KEYS)) == len(competencies.COMPETENCY_KEYS)
    # Every competency must have reviewed prompts, or its slot could not be grounded.
    for key in competencies.COMPETENCY_KEYS:
        assert competencies.prompts_for(key), key


@pytest.mark.parametrize("focus", ["mixed", "project", "technical", "system_design"])
def test_every_focus_has_at_least_two_distinct_competencies(focus: str) -> None:
    """Two HR slots is the floor; only ``mixed`` schedules three."""
    plan = interview_planner.build_plan(focus=focus, hr_depth=True)
    covered = competencies.covered_competencies(plan)
    assert len(covered) >= 2, (focus, covered)
    assert len(covered) == len(set(covered)), (focus, covered)


def test_the_mixed_focus_meets_the_three_competency_acceptance_bar() -> None:
    """B5's acceptance criterion, stated against the default (mixed) round."""
    plan = interview_planner.build_plan(focus="mixed", hr_depth=True)
    assert len(competencies.covered_competencies(plan)) >= competencies.MIN_COMPETENCIES


def test_hr_slots_never_repeat_a_competency_in_one_plan() -> None:
    plan = interview_planner.build_plan(focus="mixed", hr_depth=True)
    slots = [s["competency"] for s in plan["sections"] if s["round"] == "hr"]
    assert len(slots) == len(set(slots)), slots


def test_hr_sections_carry_their_competency_goal() -> None:
    """The plan must be self-describing: the goal names the competency, not 'hr_behavioural'."""
    plan = interview_planner.build_plan(focus="mixed", hr_depth=True)
    hr = [s for s in plan["sections"] if s["round"] == "hr"]
    assert hr
    for section in hr:
        entry = competencies.COMPETENCY_BY_KEY[section["competency"]]
        assert entry.label in section["goal"]


def test_next_competency_skips_ones_already_asked() -> None:
    plan = interview_planner.build_plan(focus="mixed", hr_depth=True)
    first = plan["sections"][-3]["competency"]
    assert competencies.next_competency(plan, []) == first
    assert competencies.next_competency(plan, [first]) != first


def test_no_plan_schedules_the_generic_opener_twice() -> None:
    """B5's acceptance criterion, on the plan's own prompts."""
    for focus in ("mixed", "project", "technical", "system_design"):
        plan = interview_planner.build_plan(focus=focus, hr_depth=True)
        openers = [
            prompt
            for section in plan["sections"]
            for prompt in competencies.prompts_for(section.get("competency", ""))
            if is_opener(prompt)
        ]
        assert len(openers) <= 1, (focus, openers)


def test_the_opener_detector_finds_the_real_phrasing() -> None:
    assert is_opener("Tell me about yourself in under two minutes.")
    assert is_opener("  tell me about YOURSELF, briefly")
    assert not is_opener("Tell me about a deadline you nearly missed.")


def test_flag_off_collapses_hr_back_to_the_pre_b5_shape() -> None:
    plan = interview_planner.build_plan(focus="mixed", hr_depth=False)
    hr = [s for s in plan["sections"] if s["round"] == "hr"]
    assert len(hr) == 1
    assert hr[0]["dimension"] == "hr_behavioural"
    assert hr[0]["competency"] == ""
    assert hr[0]["question_slots"] == 3  # the three B5 slots, summed


def test_the_flag_ships_off(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.flags import FLAG_GROUPS

    assert "HR_DEPTH_ENABLED" in FLAG_GROUPS["phase_b"]
    assert settings.flag("HR_DEPTH_ENABLED") is True  # conftest turns it on
    monkeypatch.delenv("HR_DEPTH_ENABLED", raising=False)
    assert Settings().hr_depth_enabled is False


# --- STAR detection and the probe trigger -----------------------------------


def test_a_complete_star_answer_is_detected() -> None:
    found = detect_star(STAR_FULL)
    assert all(found.values()), found
    assert competencies.missing_star(STAR_FULL) == []


def test_a_missing_result_is_named_first() -> None:
    found = detect_star(STAR_NO_RESULT)
    assert found["situation"] and found["task"] and found["action"]
    assert not found["result"]
    assert competencies.missing_star(STAR_NO_RESULT)[0] == "result"


def test_a_missing_action_is_detected() -> None:
    found = detect_star(STAR_NO_ACTION)
    assert not found["action"], found
    # It does state an outcome, which is why the trigger is missing_action not missing_result.
    assert found["result"], found
    assert star_trigger(STAR_NO_ACTION, competency="ownership") == "missing_action"


def test_a_complete_answer_earns_no_star_trigger() -> None:
    assert star_trigger(STAR_FULL, competency="ownership") is None


def test_a_missing_result_earns_a_missing_result_trigger() -> None:
    assert star_trigger(STAR_NO_RESULT, competency="ownership") == "missing_result"


def test_a_missing_action_earns_a_missing_action_trigger() -> None:
    assert star_trigger(STAR_NO_ACTION, competency="ownership") == "missing_action"


def test_the_star_rule_only_applies_to_a_named_competency() -> None:
    """A technical answer is not judged as a story: no competency, no STAR rule."""
    assert star_trigger(STAR_NO_RESULT, competency=None) is None
    assert star_trigger(STAR_NO_RESULT, competency="") is None
    assert star_trigger(NON_BEHAVIOURAL, competency="not_a_competency") is None


def test_the_missing_result_reason_is_human_readable() -> None:
    from app.services.probing import TRIGGER_REASONS

    for trigger in ("missing_result", "missing_action"):
        assert TRIGGER_REASONS[trigger], trigger


# --- detector coverage on real wording (found in the B5 live check) ---------


def test_the_detector_reads_ordinary_story_wording() -> None:
    """The first detector missed everyday phrasings; the live UI check found it.

    "I split the work", "I traced it", "our final-year project was..." are all real
    stories written in plain English. A detector that calls them incomplete tells a
    student their complete answer is missing a Result, which is worse than silence.
    """
    story = (
        "Our final-year project demo was two days away and one teammate fell ill. "
        "I split the remaining work, took the deployment myself and ran a rehearsal."
    )
    found = detect_star(story)
    assert found["situation"] and found["action"], found
    assert not found["result"], found
    assert competencies.missing_star(story) == ["result"]

    complete = story + " We shipped on time and the panel scored us 9/10."
    assert detect_star(complete)["result"]
    assert competencies.missing_star(complete) == []


def test_missing_star_reports_situation_and_task_as_one_gap() -> None:
    """The docstring promises situation+task are reported together; now the code agrees.

    Telling a candidate they missed "task" when they opened with "our project was..."
    is noise. A story with a Result and an Action but no scene has exactly one gap.
    """
    no_scene = "So I wrote a rollback script and ran it on a copy. As a result we shipped on time."
    missing = competencies.missing_star(no_scene)
    assert "task" not in missing, missing
    assert missing == ["situation"], missing


def test_a_star_probe_is_never_written_as_a_technical_one() -> None:
    """A behavioural gap must not ask for "the mechanism" or "the code".

    The mock repeated a trigger-agnostic second clause; in a live HR round that produced
    "Two concrete details, please: ... one example from the code" on a teamwork story.
    The real prompt carries the same rule (interview_probe.md rule 4a).
    """
    from app.services.llm.mock import _mock_probe

    answer = (
        "When I was on the robotics team we had a disagreement about the motor controller. "
        "I set up a small benchmark and showed the numbers to the team."
    )
    for index in range(6):
        body = _mock_probe(
            {
                "trigger": "missing_result",
                "last_answer": answer,
                "probe_index": index,
                "asked_all": [answer],
            }
        )
        text = body["question"].lower()
        for wrong in (
            "mechanism",
            "from the code",
            "trade-off",
            "tradeoff",
            "rebuilt it",
            "a reviewer",
            "weakest part",
        ):
            assert wrong not in text, text

    prompt = (
        __import__("pathlib")
        .Path(__file__)
        .resolve()
        .parents[1]
        .joinpath("app/prompts/v3/interview_probe.md")
        .read_text(encoding="utf-8")
    )
    assert "never ask for the" in prompt and "mechanism" in prompt


def test_a_behavioural_answer_missing_a_result_gets_a_probe_in_a_live_round(
    client: TestClient, db
) -> None:
    """End to end: the HR round asks a STAR follow-up when the story has no outcome.

    The interview has to be played into the HR round; answering once never leaves the
    first section.
    """
    from tests.test_probing import _confirmed_interview, _play

    interview_id, token, _college = _confirmed_interview(client, db)
    events = _play(client, interview_id, token, [STAR_NO_RESULT] * 14)
    hr_questions = [e for e in events if e["type"] == "question" and e.get("round") == "hr"]
    assert hr_questions, "the round should reach the HR section"
    probes = [e for e in hr_questions if e.get("probe")]
    assert probes, "a story with no Result must earn a follow-up"
    # At least one HR probe must be a STAR probe, not a relabelled length-gate one.
    triggers = {e["probe"]["trigger"] for e in probes}
    assert triggers & {"missing_result", "missing_action"}, triggers


def test_a_behavioural_probe_never_reads_like_a_technical_one(client: TestClient, db) -> None:
    """An HR question must never ask for a 'mechanism' or a 'trade-off' of the decision.

    A follow-up to a probe is not itself probed (B3's ``probing_a_probe``), so when the
    legacy length gate still fires, the follow-up used to inherit the technical
    ``shallow`` wording. In an HR section that asks about the wrong subject entirely.
    """
    from tests.test_probing import _confirmed_interview, _play

    interview_id, token, _college = _confirmed_interview(client, db)
    events = _play(client, interview_id, token, [STAR_NO_RESULT] * 14)
    hr_texts = [
        e["text"].lower() for e in events if e["type"] == "question" and e.get("round") == "hr"
    ]
    assert hr_texts, "the round should reach the HR section"
    for text in hr_texts:
        assert "mechanism" not in text, text


# --- the answer library -----------------------------------------------------


def _student(client: TestClient, db, email: str | None = None):
    college = make_college(db)
    account = register(
        client, college.code, email=email or f"story{uuid.uuid4().hex[:6]}@example.com"
    )
    return account["access_token"], account


def test_the_competency_taxonomy_is_served_to_the_ui(client: TestClient, db) -> None:
    token, _ = _student(client, db)
    response = client.get("/api/v1/hr/competencies", headers=auth_headers(token))
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["competencies"]) == len(competencies.COMPETENCY_KEYS)
    assert body["star_parts"] == ["situation", "task", "action", "result"]


def test_a_student_can_save_a_star_story_and_it_is_checked(client: TestClient, db) -> None:
    token, _ = _student(client, db)
    response = client.post(
        "/api/v1/hr/stories",
        headers=auth_headers(token),
        json={
            "competency": "ownership",
            "title": "Migration deadline",
            "situation": "We had a deadline in two weeks during my second-year project.",
            "task": "I was responsible for the database migration.",
            "action": "So I wrote a rollback script and ran the migration on a copy first.",
            "result": "As a result we cut the risk from a full day to twenty minutes.",
        },
    )
    assert response.status_code == 201, response.text
    story = response.json()
    assert story["missing"] == []
    assert all(story["star"].values())
    assert story["approved"] is False


def test_saving_an_incomplete_story_is_allowed_but_reports_what_is_missing(
    client: TestClient, db
) -> None:
    token, _ = _student(client, db)
    response = client.post(
        "/api/v1/hr/stories",
        headers=auth_headers(token),
        json={
            "competency": "teamwork",
            "situation": "We were building a feature.",
            "action": "I talked to them.",
        },
    )
    assert response.status_code == 201, response.text
    assert "result" in response.json()["missing"]


def test_an_unknown_competency_is_rejected(client: TestClient, db) -> None:
    token, _ = _student(client, db)
    response = client.post(
        "/api/v1/hr/stories",
        headers=auth_headers(token),
        json={"competency": "vibes", "situation": "x"},
    )
    assert response.status_code == 422


def test_editing_a_story_recomputes_the_star_check(client: TestClient, db) -> None:
    token, _ = _student(client, db)
    created = client.post(
        "/api/v1/hr/stories",
        headers=auth_headers(token),
        json={
            "competency": "ownership",
            "situation": "We had a deadline during my second-year project.",
            "task": "I owned the migration.",
            "action": "So I wrote a rollback script.",
        },
    ).json()
    assert "result" in created["missing"]

    patched = client.patch(
        f"/api/v1/hr/stories/{created['id']}",
        headers=auth_headers(token),
        json={"result": "As a result we shipped on time."},
    )
    assert patched.status_code == 200, patched.text
    assert "result" not in patched.json()["missing"]


def test_the_library_reports_which_competencies_are_uncovered(client: TestClient, db) -> None:
    token, _ = _student(client, db)
    client.post(
        "/api/v1/hr/stories",
        headers=auth_headers(token),
        json={"competency": "ownership", "situation": "When I was interning we had a deadline."},
    )
    body = client.get("/api/v1/hr/stories", headers=auth_headers(token)).json()
    assert "ownership" in body["covered"]
    assert "teamwork" in body["uncovered"]


def test_one_students_story_is_invisible_to_another(client: TestClient, db) -> None:
    token_a, _ = _student(client, db)
    created = client.post(
        "/api/v1/hr/stories",
        headers=auth_headers(token_a),
        json={"competency": "ownership", "situation": "When I was interning we had a deadline."},
    ).json()

    token_b, _ = _student(client, db)
    # Not in the list.
    listed = client.get("/api/v1/hr/stories", headers=auth_headers(token_b)).json()
    assert listed["stories"] == []
    # And not reachable directly: 404, never 403 (403 would confirm it exists).
    patched = client.patch(
        f"/api/v1/hr/stories/{created['id']}",
        headers=auth_headers(token_b),
        json={"result": "hijacked"},
    )
    assert patched.status_code == 404
    deleted = client.delete(f"/api/v1/hr/stories/{created['id']}", headers=auth_headers(token_b))
    assert deleted.status_code == 404


def test_a_story_can_be_deleted_and_stays_deleted(client: TestClient, db) -> None:
    token, _ = _student(client, db)
    created = client.post(
        "/api/v1/hr/stories",
        headers=auth_headers(token),
        json={"competency": "learning", "situation": "When I was interning we had a deadline."},
    ).json()
    assert (
        client.delete(
            f"/api/v1/hr/stories/{created['id']}", headers=auth_headers(token)
        ).status_code
        == 204
    )
    listed = client.get("/api/v1/hr/stories", headers=auth_headers(token)).json()
    assert all(s["id"] != created["id"] for s in listed["stories"])


def test_the_library_is_closed_when_the_flag_is_off(
    client: TestClient, db, monkeypatch: pytest.MonkeyPatch
) -> None:
    token, _ = _student(client, db)
    monkeypatch.setattr(settings, "hr_depth_enabled", False)
    # 404, not 403: a disabled feature must not be enumerable.
    assert client.get("/api/v1/hr/stories", headers=auth_headers(token)).status_code == 404
    assert client.get("/api/v1/hr/competencies", headers=auth_headers(token)).status_code == 404
    assert (
        client.post(
            "/api/v1/hr/stories",
            headers=auth_headers(token),
            json={"competency": "ownership"},
        ).status_code
        == 404
    )
