"""Slice B4 - per-question coaching on top of the scored interview.

Design rules, and the reasons for them:

* **Coaching only.** Nothing here writes ``interviews.overall_score``,
  ``interview_scores.*`` or anything readiness/officer analytics read. The results go to
  ``interview_question_scores``, a separate table, so an aggregate has to opt in to see
  them. ``test_per_question_scores_never_change_the_scored_result`` proves it on values.
* **A quote or no score.** Every criterion must carry a span that appears verbatim in the
  answer. A criterion whose quote cannot be found is dropped, using the same normalisation
  the whole-interview scorer applies. A model cannot invent evidence here either.
* **Never invent a model answer.** If the question is grounded in reviewed question-bank
  content with an ideal answer, that is reused and labelled ``bank``. Otherwise the text is
  whatever the model wrote and is labelled ``guidance``, so the UI can say so.
* **One failure never fails the interview.** The interview is already scored by the time
  this runs. A provider error marks the affected answer ``failed`` and the rest continue.
* **Idempotent.** One row per answer turn (UNIQUE in the schema); re-running regenerates
  the same rows instead of duplicating them.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AIOutputError, BudgetExceededError
from app.models.interview import Interview, InterviewQuestionScore, InterviewTurn
from app.models.rubric import RubricVersion
from app.models.user import User
from app.prompts import prompt_version
from app.schemas.ai import QuestionEvaluationAI
from app.services.defaults import rubric_weights
from app.services.llm.base import LLMProviderError
from app.services.llm.client import LLMClient
from app.services.safety import fence_untrusted, normalise_for_match, sanitize_text
from app.services.scoring import quote_is_verbatim

logger = logging.getLogger(__name__)

ROLE_LABELS = {
    "swe": "software engineering",
    "frontend": "frontend engineering",
    "backend": "backend engineering",
    "data": "data engineering",
    "ml": "machine learning",
    "qa": "quality engineering",
    "devops": "devops / platform",
}

# A question shorter than this is a formality ("any questions for us?"); coaching on it
# wastes a model call and tells the student nothing.
MIN_QUESTION_CHARS = 12
MIN_ANSWER_CHARS = 20

_WHITESPACE = re.compile(r"\s+")


def enabled() -> bool:
    """B4's flag. Off means the pre-B4 behaviour, byte for byte."""
    return bool(settings.flag("INTERVIEW_PER_QUESTION_SCORES"))


@dataclass
class AnswerPair:
    """One interviewer question and the candidate answer to it."""

    question_turn: InterviewTurn | None
    answer_turn: InterviewTurn
    position: int
    # True when the question turn was dropped by the formality pre-check. The answer is
    # still coachable; there is simply no question text to show.

    @property
    def question(self) -> str:
        return self.question_turn.content if self.question_turn else ""

    @property
    def round(self) -> str:
        return self.answer_turn.round

    @property
    def dimension(self) -> str:
        # The question's dimension is authoritative: B3 stamps it on every interviewer
        # turn, while a candidate turn only carries one when the answer replied to a
        # probe. Using the answer first left most coaching rows with no topic at all.
        return (
            (self.question_turn.dimension if self.question_turn else "")
            or self.answer_turn.dimension
            or ""
        )


def pair_answers(turns: list[InterviewTurn]) -> list[AnswerPair]:
    """Pair each candidate answer with the interviewer turn that prompted it.

    Turns are ordered by ``idx``. A candidate turn takes the most recent interviewer turn
    before it. An answer that is too short to coach is dropped here, before any model
    cost. A question that is a formality is *not* dropped: a substantive answer to
    "tell me about yourself" is one of the most useful things to coach, so the answer is
    kept and the question text is simply omitted.
    """
    pairs: list[AnswerPair] = []
    pending: InterviewTurn | None = None
    position = 0
    for turn in sorted(turns, key=lambda t: t.idx):
        if turn.speaker == "interviewer":
            # Keep the newest question; an uninterrupted run of questions only has the
            # last one answered.
            if turn.content.strip():
                pending = turn
            continue
        if turn.speaker != "candidate":
            continue
        answer = turn.content.strip()
        current = pending
        pending = None
        if len(answer) < MIN_ANSWER_CHARS:
            continue
        if current is not None and len(current.content.strip()) < MIN_QUESTION_CHARS:
            current = None
        position += 1
        pairs.append(AnswerPair(question_turn=current, answer_turn=turn, position=position))
    return pairs


def _bank_reference(turn: InterviewTurn | None) -> tuple[str, str]:
    """``(ideal_answer, source)`` from reviewed bank content, if this turn has any."""
    row = getattr(turn, "_question_row", None) if turn is not None else None
    if row is None:
        return "", "guidance"
    ideal = _WHITESPACE.sub(" ", str(getattr(row, "ideal_answer", "") or "")).strip()
    points = getattr(row, "key_points", None) or []
    if ideal:
        return ideal[:800], "bank"
    joined = "; ".join(_WHITESPACE.sub(" ", str(p)).strip() for p in points if str(p).strip())
    return (joined[:800], "bank") if joined else ("", "guidance")


def evaluate_answer(
    db: Session,
    interview: Interview,
    rubric: RubricVersion,
    pair: AnswerPair,
    client: LLMClient,
) -> tuple[InterviewQuestionScore, dict[str, Any]]:
    """Evaluate one answer. Returns the row and a small report for tests/logs."""
    criteria = rubric.criteria or []
    weights = rubric_weights(criteria)
    bank_answer, source = _bank_reference(pair.question_turn)

    variables = {
        "role": interview.role,
        "role_label": ROLE_LABELS.get(interview.role, interview.role),
        "round": pair.round,
        "dimension": pair.dimension or "general",
        "question_block": fence_untrusted(
            "QUESTION",
            pair.question
            or "(the screen did not show this answer as a reply to a single question)",
            max_chars=1200,
        ),
        "answer_block": fence_untrusted("ANSWER", pair.answer_turn.content, max_chars=6000),
        "project_block": fence_untrusted(
            "PROJECT_EVIDENCE",
            _project_context(interview),
            max_chars=2000,
        ),
        "rubric_block": "\n".join(
            f"- {c['key']} ({c['label']}): {c['description']}" for c in criteria
        )
        or "- (no rubric supplied)",
        "reference_block": (
            f"- {bank_answer}" if bank_answer else "- (no reviewed reference points for this one)"
        ),
    }

    evaluation, meta = client.structured(
        "question_coaching",
        variables,
        QuestionEvaluationAI,
        tier="cheap",
        temperature=0.2,
        retries=0,
    )

    corpus = normalise_for_match(pair.answer_turn.content)
    kept: list[dict[str, Any]] = []
    dropped = 0
    for point in evaluation.criteria:
        if point.key not in weights:
            # A key outside the rubric cannot be shown against the criteria; ignore it
            # rather than inventing a criterion.
            continue
        if not quote_is_verbatim(point.quote, corpus):
            dropped += 1
            continue
        kept.append(
            {
                "key": point.key,
                "score": int(point.score),
                "quote": point.quote,
                "note": point.note,
            }
        )

    kept, duplicate = dedupe_evidence(kept)
    dropped += duplicate

    score = _weighted(kept, weights)
    model_answer = bank_answer if bank_answer else evaluation.model_answer.strip()
    if not model_answer:
        # Nothing from the bank and nothing usable from the model: say so instead of
        # presenting an empty box as a model answer.
        model_answer = ""

    row = (
        db.query(InterviewQuestionScore)
        .filter(InterviewQuestionScore.answer_turn_id == pair.answer_turn.id)
        .one_or_none()
    )
    if row is None:
        row = InterviewQuestionScore(
            college_id=interview.college_id,
            interview_id=interview.id,
            answer_turn_id=pair.answer_turn.id,
        )
        db.add(row)
    row.question_turn_id = pair.question_turn.id if pair.question_turn else None
    row.position = pair.position
    row.round = pair.round or ""
    row.dimension = pair.dimension or ""
    row.question = sanitize_text(pair.question, max_chars=1200)
    row.criteria = kept
    row.score = score
    row.quotes = [
        {"key": c["key"], "quote": c["quote"]}
        for c in kept
        if quote_is_verbatim(c["quote"], corpus)
    ]
    row.missed = list(evaluation.missed)
    row.model_answer = sanitize_text(model_answer, max_chars=1200)
    row.model_answer_source = source
    row.prompt_version = prompt_version("question_coaching")
    row.model = meta.model
    row.status = "evaluated"
    return row, {"kept": len(kept), "dropped": dropped, "score": score, "source": source}


def dedupe_evidence(points: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Make every kept criterion's quote distinct.

    One sentence cannot evidence two different criteria. Left unchecked, a model reuses its
    favourite span for every key, which reads as three findings but is one, and makes the
    per-question grade meaningless. The first criterion to use a span keeps it; a later
    criterion quoting the same span (or a span that is a substring of one already used) is
    dropped, because its evidence is not independent.

    Returns the surviving points and how many were dropped for duplication.
    """
    kept: list[dict[str, Any]] = []
    used: list[str] = []
    dropped = 0
    for point in points:
        span = normalise_for_match(point["quote"])
        if not span:
            dropped += 1
            continue
        if any(span in existing or existing in span for existing in used):
            dropped += 1
            continue
        used.append(span)
        kept.append(point)
    return kept, dropped


def _weighted(points: list[dict[str, Any]], weights: dict[str, float]) -> int:
    """0-100 for display, weighted over only the criteria this answer was graded on.

    Weights are renormalised over the graded subset, so an answer to a database question
    is not punished for a criterion it was never meant to address.
    """
    total = sum(float(weights[p["key"]]) for p in points)
    if total <= 0:
        return 0
    weighted = sum(int(p["score"]) / 10 * float(weights[p["key"]]) for p in points)
    return int(round(weighted / total * 100))


def _project_context(interview: Interview) -> str:
    profiles = getattr(interview, "_confirmed_profiles", None) or []
    if not profiles:
        return "No confirmed project evidence is available for this candidate."
    lines: list[str] = []
    for profile in profiles:
        name = getattr(profile, "name", "") or "project"
        claims = getattr(profile, "claims", None) or {}
        parts = [
            f"{key}: {value.get('text', '')}"
            for key, value in claims.items()
            if isinstance(value, dict) and value.get("text")
        ]
        lines.append(f"- {name}: {'; '.join(parts) if parts else '(no stated claims)'}")
    return "\n".join(lines)[:2000]


def evaluate_interview(
    db: Session,
    user: User,
    interview: Interview,
    rubric: RubricVersion,
    turns: list[InterviewTurn],
    client: LLMClient | None = None,
) -> dict[str, Any]:
    """Evaluate every coachable answer in one interview.

    Must be called **after** ``score_interview`` has committed its result: the scored
    value is read from anywhere in this function, so there is no way for it to move.
    Returns a summary; never raises for a single answer's failure, and always leaves the
    interview's own score untouched.
    """
    if not enabled():
        return {"enabled": False, "evaluated": 0, "failed": 0}

    pairs = pair_answers(turns)
    if not pairs:
        return {"enabled": True, "evaluated": 0, "failed": 0, "reason": "no coachable answers"}

    try:
        # Built inside the guarded block: constructing the client can itself fail (budget
        # checks, provider selection), and that must not escape into the interview.
        llm = client or LLMClient(db, user, feature="interview_coaching")
    except (AIOutputError, BudgetExceededError, LLMProviderError):
        logger.warning("question_coaching_client_failed interview=%s", interview.id)
        for pair in pairs:
            _mark_failed(db, interview, pair)
        db.flush()
        return {"enabled": True, "evaluated": 0, "failed": len(pairs), "total": len(pairs)}

    evaluated = 0
    failed = 0
    dropped_quotes = 0
    for pair in pairs:
        try:
            _row, report = evaluate_answer(db, interview, rubric, pair, llm)
            evaluated += 1
            dropped_quotes += int(report["dropped"])
        except (AIOutputError, BudgetExceededError, LLMProviderError):
            # The interview is already scored. Coaching is a bonus, so a failure here is
            # recorded on that answer and the rest continue.
            failed += 1
            logger.warning(
                "question_coaching_failed interview=%s turn=%s", interview.id, pair.answer_turn.id
            )
            _mark_failed(db, interview, pair)
        except Exception:  # noqa: BLE001 - coaching must never break a scored interview
            failed += 1
            logger.exception(
                "question_coaching_crashed interview=%s turn=%s",
                interview.id,
                pair.answer_turn.id,
            )
            db.rollback()
            _mark_failed(db, interview, pair)
    db.flush()
    return {
        "enabled": True,
        "evaluated": evaluated,
        "failed": failed,
        "total": len(pairs),
        "dropped_quotes": dropped_quotes,
    }


def _mark_failed(db: Session, interview: Interview, pair: AnswerPair) -> None:
    row = (
        db.query(InterviewQuestionScore)
        .filter(InterviewQuestionScore.answer_turn_id == pair.answer_turn.id)
        .one_or_none()
    )
    if row is None:
        row = InterviewQuestionScore(
            college_id=interview.college_id,
            interview_id=interview.id,
            answer_turn_id=pair.answer_turn.id,
        )
        db.add(row)
    row.position = pair.position
    row.round = pair.round or ""
    row.dimension = pair.dimension or ""
    row.question = sanitize_text(pair.question, max_chars=1200)
    row.criteria = []
    row.quotes = []
    row.missed = []
    row.score = 0
    row.status = "failed"


def rows_for(db: Session, interview: Interview) -> list[InterviewQuestionScore]:
    """Coaching rows for an interview, in ask order. Tenant-scoped by construction."""
    return (
        db.query(InterviewQuestionScore)
        .filter(
            InterviewQuestionScore.interview_id == interview.id,
            InterviewQuestionScore.college_id == interview.college_id,
        )
        .order_by(InterviewQuestionScore.position.asc())
        .all()
    )


def as_dict(row: InterviewQuestionScore) -> dict[str, Any]:
    return {
        "answer_turn_id": str(row.answer_turn_id),
        "question_turn_id": str(row.question_turn_id) if row.question_turn_id else None,
        "position": row.position,
        "round": row.round,
        "dimension": row.dimension,
        "question": row.question,
        "score": row.score,
        "criteria": row.criteria,
        "missed": row.missed,
        "model_answer": row.model_answer,
        "model_answer_source": row.model_answer_source,
        "status": row.status,
        "is_coaching_only": True,
    }
