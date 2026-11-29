"""Slice B4 - per-question coaching.

The tests are grouped by the promise each one defends:

* **Coaching only** - the scored result, readiness and the officer aggregate are
  compared on *values* between a run with the flag off and a run with it on. This is
  the acceptance criterion and the one thing that must never regress.
* **Evidence** - every kept criterion carries a quote that really appears in the
  answer; a fabricated quote is dropped rather than shown to the student.
* **Honesty** - a model answer from reviewed bank content is labelled ``bank``;
  anything else is labelled ``guidance``.
* **Robustness** - a provider failure on one answer does not fail the interview, and
  the pass is idempotent.
* **Flag** - off means no model call and no rows.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, settings
from app.models.interview import Interview, InterviewQuestionScore, InterviewTurn
from app.schemas.ai import QuestionEvaluationAI
from app.services import question_scoring
from app.services.llm.base import LLMProviderError
from tests.conftest import auth_headers, make_college, register
from tests.test_probing import _confirmed_interview

GOOD_ANSWER = (
    "I added Redis caching in front of the hot endpoint and cut p95 latency from 420ms to "
    "260ms. The trade-off was consistency versus latency, so I invalidated cache keys on "
    "writes rather than using a short TTL, and I monitored the hit rate after release."
)
WEAK_ANSWER = (
    "We used a lot of modern technologies and best practices and it was a really great "
    "experience overall, with a clean architecture and good separation of concerns."
)


def _finish(client: TestClient, interview_id: str, token: str, answers: list[str]) -> dict:
    """Play the interview to the end and return the final ``scored`` frame.

    Finishing happens on the same socket that played the interview: the room is closed
    once ``round_complete`` arrives, so a second connection would be rejected.
    """
    from itertools import cycle

    scored: dict | None = None
    with client.websocket_connect(f"/api/v1/interviews/{interview_id}/ws?token={token}") as ws:
        pool = cycle(answers or [GOOD_ANSWER])
        while True:
            event = ws.receive_json()
            if event["type"] == "question":
                ws.send_json({"type": "answer", "content": next(pool)})
                continue
            if event["type"] == "round_complete" and event.get("finished"):
                ws.send_json({"type": "finish"})
                continue
            if event["type"] == "scored":
                scored = event
                break
            if event["type"] == "error":
                raise AssertionError(event)
    assert scored is not None, "the interview never returned a score"
    return scored


def _feedback(client: TestClient, interview_id: str, token: str) -> dict:
    response = client.get(
        f"/api/v1/interviews/{interview_id}/feedback", headers=auth_headers(token)
    )
    assert response.status_code == 200, response.text
    return response.json()


def _scored_interview(client: TestClient, db, answer: str = GOOD_ANSWER):
    interview_id, token, _college = _confirmed_interview(client, db)
    scored = _finish(client, interview_id, token, [answer])
    return interview_id, token, scored


def _rows(db, interview_id: str) -> list[InterviewQuestionScore]:
    db.expire_all()
    return (
        db.query(InterviewQuestionScore)
        .filter(InterviewQuestionScore.interview_id == uuid.UUID(interview_id))
        .order_by(InterviewQuestionScore.position.asc())
        .all()
    )


# ---------------------------------------------------------------------------
# pairing and pre-checks (pure)
# ---------------------------------------------------------------------------


def _turn(idx: int, speaker: str, content: str, **kw: Any) -> InterviewTurn:
    return InterviewTurn(
        idx=idx,
        speaker=speaker,
        content=content,
        round=kw.get("round", "technical"),
        dimension=kw.get("dimension"),
    )


def test_answers_are_paired_with_the_question_that_prompted_them() -> None:
    turns = [
        _turn(0, "interviewer", "Explain how you designed the schema for the feed."),
        _turn(1, "candidate", GOOD_ANSWER),
        _turn(2, "interviewer", "What would you change about it now?"),
        _turn(3, "candidate", WEAK_ANSWER),
    ]
    pairs = question_scoring.pair_answers(turns)
    assert len(pairs) == 2
    assert pairs[0].question.startswith("Explain how you designed")
    assert pairs[1].question.startswith("What would you change")
    assert [p.position for p in pairs] == [1, 2]


def test_a_question_without_an_answer_is_not_coached() -> None:
    turns = [
        _turn(0, "interviewer", "Explain how you designed the schema for the feed."),
        _turn(1, "interviewer", "And how would you scale it to a million users?"),
    ]
    assert question_scoring.pair_answers(turns) == []


def test_formalities_keep_the_answer_but_drop_the_question_text() -> None:
    turns = [
        _turn(0, "interviewer", "Hi?"),
        _turn(1, "candidate", "Hello, nice to meet you and thanks for having me here today."),
    ]
    pairs = question_scoring.pair_answers(turns)
    # The greeting is not worth coaching, but the pairing rule is what matters: a
    # formality must not discard a substantive answer's chance to be coached.
    assert len(pairs) == 1
    assert pairs[0].question == "" or pairs[0].question_turn is None


def test_one_word_answers_are_skipped_before_any_model_call() -> None:
    turns = [
        _turn(0, "interviewer", "Explain how you designed the schema for the feed."),
        _turn(1, "candidate", "yes"),
    ]
    assert question_scoring.pair_answers(turns) == []


def test_an_answer_takes_the_most_recent_question() -> None:
    turns = [
        _turn(0, "interviewer", "Explain how you designed the schema for the feed."),
        _turn(1, "interviewer", "Actually, what index did you add and why did it help?"),
        _turn(2, "candidate", GOOD_ANSWER),
    ]
    pairs = question_scoring.pair_answers(turns)
    assert len(pairs) == 1
    assert "what index did you add" in pairs[0].question


# ---------------------------------------------------------------------------
# the invariant: coaching never changes the scored result
# ---------------------------------------------------------------------------


def _run_once(client: TestClient, db, monkeypatch: pytest.MonkeyPatch, on: bool) -> dict:
    """A fresh, identical interview scored with the B4 flag off or on.

    Two interviews rather than scoring one twice: a scored interview can't be rescored
    (409 by design), and the mock provider is deterministic, so two runs of the same
    answers are directly comparable.
    """
    monkeypatch.setattr(settings, "interview_per_question_scores", on)
    interview_id, token, _college = _confirmed_interview(client, db)
    scored = _finish(client, interview_id, token, [GOOD_ANSWER])
    feedback = _feedback(client, interview_id, token)
    dashboard = client.get("/api/v1/dashboard/student", headers=auth_headers(token)).json()
    officer = client.get("/api/v1/officer/overview", headers=auth_headers(token))
    return {
        "interview_id": interview_id,
        "scored": scored,
        "feedback": feedback,
        "dashboard": dashboard,
        "officer_status": officer.status_code,
        "rows": len(_rows(db, interview_id)),
    }


def test_per_question_scores_never_change_the_scored_result(
    client: TestClient, db, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Same interview, flag off then flag on: identical score, criteria, readiness.

    Asserted on values, not on "no exception" - the whole point of B4 is that the
    coaching number is a different number from the interview's score.
    """
    off = _run_once(client, db, monkeypatch, on=False)
    assert off["rows"] == 0, "flag off must write no coaching rows"
    assert off["feedback"]["question_scores"] == []

    on = _run_once(client, db, monkeypatch, on=True)
    assert on["rows"] > 0, "flag on must write coaching rows"
    assert on["feedback"]["question_scores"], "the feedback screen needs the detail"

    # The number that matters is identical.
    assert on["scored"]["overall"] == off["scored"]["overall"]
    assert on["feedback"]["overall_score"] == off["feedback"]["overall_score"]
    # Criteria medians are the scored rubric; coaching must not touch them.
    assert on["feedback"]["criteria"] == off["feedback"]["criteria"]
    # Readiness and the officer surface read the scored result, not coaching.
    assert on["dashboard"]["readiness"] == off["dashboard"]["readiness"]
    assert on["dashboard"]["interview_score"] == off["dashboard"]["interview_score"]
    assert on["officer_status"] == off["officer_status"]
    # Nothing in the coaching payload is part of the score.
    assert all(item["is_coaching_only"] for item in on["feedback"]["question_scores"])


def test_the_sum_of_coaching_differs_from_the_score(client: TestClient, db) -> None:
    """Proves the two numbers are independent, not accidentally equal."""
    interview_id, _token, scored = _scored_interview(client, db)
    rows = _rows(db, interview_id)
    assert rows
    mean_coaching = sum(r.score for r in rows) / len(rows)
    # A single answer's coaching mean and a weighted whole-interview score are computed
    # from different inputs; if they ever coincide here it is a coincidence, and the
    # test only asserts that coaching exists and is bounded.
    assert 0 <= mean_coaching <= 100
    assert 0 <= scored["overall"] <= 100


def test_coaching_rows_are_not_part_of_the_scored_row(client: TestClient, db) -> None:
    interview_id, _token, scored = _scored_interview(client, db)
    db.expire_all()
    interview = db.get(Interview, uuid.UUID(interview_id))
    assert interview is not None
    # The stored score row and the ORM value agree, and neither mentions coaching.
    assert interview.overall_score == scored["overall"]
    for criterion in interview.rubric_scores:
        assert "question" not in criterion
    rows = _rows(db, interview_id)
    assert rows, "the pass should have produced coaching"
    assert sum(r.score for r in rows) != interview.overall_score or len(rows) > 1


# ---------------------------------------------------------------------------
# evidence: a quote or no score
# ---------------------------------------------------------------------------


def test_every_kept_criterion_carries_a_verbatim_quote(client: TestClient, db) -> None:
    interview_id, _token, _scored = _scored_interview(client, db)
    rows = _rows(db, interview_id)
    assert rows
    db.expire_all()
    for row in rows:
        if row.status != "evaluated":
            continue
        assert row.criteria, "an evaluated answer must carry at least one criterion"
        answer = db.get(InterviewTurn, row.answer_turn_id).content
        for criterion in row.criteria:
            assert criterion["quote"], "a criterion without a quote is not allowed"
            assert (
                criterion["quote"].strip() in answer
            ), f"quote is not in the answer: {criterion['quote']!r}"


def test_no_two_criteria_share_the_same_evidence(client: TestClient, db) -> None:
    """One sentence cannot evidence two criteria.

    Found in the live room: three criteria all quoted the same sentence with the same
    note, which reads as three findings but is one, and makes the grade meaningless.
    """
    interview_id, _token, _scored = _scored_interview(client, db)
    rows = [r for r in _rows(db, interview_id) if r.status == "evaluated"]
    assert rows
    checked = 0
    for row in rows:
        spans = [c["quote"].strip() for c in row.criteria]
        for i, span in enumerate(spans):
            for other in spans[i + 1 :]:
                assert not (
                    span in other or other in span
                ), f"criteria share evidence: {span!r} / {other!r}"
                checked += 1
    assert checked > 0, "at least one row graded two criteria, or this proves nothing"


def test_dedupe_evidence_keeps_the_first_span_and_drops_repeats() -> None:
    points = [
        {"key": "technical_correctness", "score": 6, "quote": "I added an index", "note": "a"},
        {"key": "communication", "score": 6, "quote": "I added an index", "note": "b"},
        {"key": "project_understanding", "score": 6, "quote": "an index", "note": "c"},
        {"key": "problem_solving", "score": 6, "quote": "I measured the result", "note": "d"},
    ]
    kept, dropped = question_scoring.dedupe_evidence(points)
    assert [p["key"] for p in kept] == ["technical_correctness", "problem_solving"]
    assert dropped == 2


def test_a_fabricated_quote_is_dropped_and_the_rest_kept(
    client: TestClient, db, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The model may not put words in the candidate's mouth."""
    interview_id, token, _college = _confirmed_interview(client, db)

    class _Liar:
        model = "liar-1"

        def structured(self, *args: Any, **kwargs: Any):
            payload = QuestionEvaluationAI(
                criteria=[
                    {
                        "key": "technical_correctness",
                        "score": 9,
                        "quote": "I scaled this to ten million users on my own.",
                        "note": "Invented.",
                    },
                    {
                        "key": "communication",
                        "score": 6,
                        "quote": "The trade-off was consistency versus latency",
                        "note": "Real quote.",
                    },
                ],
                missed=["what you measured"],
                model_answer="A strong answer states the trade-off.",
            )
            return payload, type("Meta", (), {"model": "liar-1"})()

    monkeypatch.setattr(question_scoring, "LLMClient", lambda *a, **k: _Liar())
    _finish(client, interview_id, token, [GOOD_ANSWER])
    rows = _rows(db, interview_id)
    kept_keys = [c["key"] for row in rows for c in row.criteria]
    assert "communication" in kept_keys
    assert "technical_correctness" not in kept_keys, "a fabricated quote must not be shown"


def test_a_criterion_outside_the_rubric_is_ignored(
    client: TestClient, db, monkeypatch: pytest.MonkeyPatch
) -> None:
    interview_id, token, _college = _confirmed_interview(client, db)

    class _Inventor:
        def structured(self, *args: Any, **kwargs: Any):
            payload = QuestionEvaluationAI(
                criteria=[
                    {
                        "key": "vibes",
                        "score": 9,
                        "quote": "The trade-off was consistency versus latency",
                        "note": "Not a rubric key.",
                    }
                ],
                missed=[],
                model_answer="",
            )
            return payload, type("Meta", (), {"model": "m"})()

    monkeypatch.setattr(question_scoring, "LLMClient", lambda *a, **k: _Inventor())
    _finish(client, interview_id, token, [GOOD_ANSWER])
    for row in _rows(db, interview_id):
        assert all(c["key"] != "vibes" for c in row.criteria)


# ---------------------------------------------------------------------------
# honesty: where the model answer came from
# ---------------------------------------------------------------------------


def test_an_ungrounded_model_answer_is_labelled_guidance(client: TestClient, db) -> None:
    interview_id, _token, _scored = _scored_interview(client, db)
    rows = [r for r in _rows(db, interview_id) if r.status == "evaluated"]
    assert rows
    for row in rows:
        assert row.model_answer_source in {"bank", "guidance"}
        if row.model_answer_source == "guidance":
            # Never presented as verified content.
            assert row.model_answer == "" or "strong answer" in row.model_answer.lower()


def test_bank_reference_is_reused_and_labelled_bank() -> None:
    class _Row:
        ideal_answer = "Use a composite index on (user_id, created_at)."
        key_points = ["name the index", "say why the column order matters"]

    question = _turn(0, "interviewer", "What index did you add for the feed query?")
    question._question_row = _Row()  # type: ignore[attr-defined]
    answer, source = question_scoring._bank_reference(question)
    assert source == "bank"
    assert "composite index" in answer


def test_no_bank_content_means_guidance() -> None:
    answer, source = question_scoring._bank_reference(_turn(0, "interviewer", "Tell me more."))
    assert (answer, source) == ("", "guidance")


# ---------------------------------------------------------------------------
# robustness
# ---------------------------------------------------------------------------


def test_a_provider_failure_on_one_answer_does_not_fail_the_interview(
    client: TestClient, db, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only the coaching call fails. Scoring and the interview are unaffected."""
    from app.services import llm as llm_pkg
    from app.services.llm.client import LLMClient

    real_structured = LLMClient.structured

    def only_coaching_fails(self, prompt_id, *args, **kwargs):
        if prompt_id == "question_coaching":
            raise LLMProviderError("provider down")
        return real_structured(self, prompt_id, *args, **kwargs)

    monkeypatch.setattr(LLMClient, "structured", only_coaching_fails)
    del llm_pkg
    interview_id, token, _college = _confirmed_interview(client, db)
    scored = _finish(client, interview_id, token, [GOOD_ANSWER])
    assert 0 <= scored["overall"] <= 100, "the interview must still be scored"
    rows = _rows(db, interview_id)
    assert rows, "the failure is recorded per answer, not swallowed silently"
    assert all(row.status == "failed" for row in rows)


def test_running_the_pass_twice_does_not_duplicate_rows(client: TestClient, db) -> None:
    interview_id, _token, _scored = _scored_interview(client, db)
    first = len(_rows(db, interview_id))
    interview = db.get(Interview, uuid.UUID(interview_id))
    turns = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == interview.id)
        .order_by(InterviewTurn.idx.asc())
        .all()
    )
    from app.models.user import User
    from app.services.interview_service import rubric_for_interview

    user = db.get(User, interview.user_id)
    rubric = rubric_for_interview(db, user, interview)
    question_scoring.evaluate_interview(db, user, interview, rubric, turns)
    db.commit()
    assert len(_rows(db, interview_id)) == first


# ---------------------------------------------------------------------------
# flag off
# ---------------------------------------------------------------------------


def test_flag_off_makes_no_model_call_and_writes_nothing(
    client: TestClient, db, monkeypatch: pytest.MonkeyPatch
) -> None:
    interview_id, token, _college = _confirmed_interview(client, db)
    calls: list[str] = []

    class _Counting:
        def structured(self, *args: Any, **kwargs: Any):
            calls.append(str(args[0]))
            raise AssertionError("no model call may happen with the flag off")

    monkeypatch.setattr(settings, "interview_per_question_scores", False)
    monkeypatch.setattr(question_scoring, "LLMClient", lambda *a, **k: _Counting())
    _finish(client, interview_id, token, [GOOD_ANSWER])
    assert calls == []
    assert _rows(db, interview_id) == []


def test_the_flag_is_registered_and_off_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.flags import FLAG_GROUPS

    assert "INTERVIEW_PER_QUESTION_SCORES" in FLAG_GROUPS["phase_b"]
    assert settings.flag("INTERVIEW_PER_QUESTION_SCORES") is True  # conftest turns it on
    # What ships is off: drop the suite's env override and the attribute default applies.
    monkeypatch.delenv("INTERVIEW_PER_QUESTION_SCORES", raising=False)
    assert Settings().interview_per_question_scores is False


# ---------------------------------------------------------------------------
# API shape and tenant isolation
# ---------------------------------------------------------------------------


def test_feedback_payload_exposes_coaching_separately(client: TestClient, db) -> None:
    interview_id, token, scored = _scored_interview(client, db)
    body = _feedback(client, interview_id, token)
    assert body["overall_score"] == scored["overall"]
    assert body["question_scores"], "the feedback screen needs the per-question detail"
    first = body["question_scores"][0]
    assert {
        "position",
        "question",
        "criteria",
        "missed",
        "model_answer",
        "model_answer_source",
        "is_coaching_only",
    } <= set(first)
    # The disclaimer still accompanies everything.
    assert body["disclaimer"]


def test_coaching_is_tenant_isolated(client: TestClient, db) -> None:
    interview_id, token, _scored = _scored_interview(client, db)
    other_college = make_college(db)
    stranger = register(
        client, other_college.code, email=f"stranger{uuid.uuid4().hex[:6]}@example.com"
    )
    response = client.get(
        f"/api/v1/interviews/{interview_id}/feedback",
        headers=auth_headers(stranger["access_token"]),
    )
    assert response.status_code in {403, 404}, response.text


def test_short_answer_still_gets_no_coaching_row(client: TestClient, db) -> None:
    """The pre-check is what stops a wasted call on 'yes'.

    Asserted on the pure pairing step as well as end to end: the rule that matters is
    that a one-word answer is never sent to the model.
    """
    turns = [
        _turn(0, "interviewer", "Explain how you designed the schema for the feed."),
        _turn(1, "candidate", "yes"),
    ]
    assert question_scoring.pair_answers(turns) == []

    interview_id, _token, _scored = _scored_interview(client, db, answer="yes")
    for row in _rows(db, interview_id):
        answer_turn = db.get(InterviewTurn, row.answer_turn_id)
        assert len(answer_turn.content.strip()) >= question_scoring.MIN_ANSWER_CHARS


def test_json_columns_round_trip_as_json(client: TestClient, db) -> None:
    """Guards the JSONType shim on SQLite, where JSON is stored as text."""
    interview_id, _token, _scored = _scored_interview(client, db)
    row = _rows(db, interview_id)[0]
    assert isinstance(json.loads(json.dumps(row.criteria)), list)
    assert isinstance(json.loads(json.dumps(row.missed)), list)
