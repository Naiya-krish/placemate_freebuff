"""Interview state machine, question generation and adaptive follow-ups."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AIOutputError, ApiError, BudgetExceededError, NotFoundError
from app.models.enums import ROUND_ORDER, InterviewStatus, QuestionStatus, Round, Speaker
from app.models.interview import Interview, InterviewScore, InterviewTurn
from app.models.resume import Resume
from app.models.rubric import RubricVersion
from app.models.usage import UsageEvent
from app.models.user import User
from app.prompts import prompt_version
from app.schemas.ai import FeedbackAI, InterviewQuestionAI
from app.services import gamification
from app.services.defaults import active_rubric, apply_track_weights, role_code
from app.services.embeddings import retrieve_questions
from app.services.llm.client import LLMClient
from app.services.safety import fence_untrusted, sanitize_text
from app.services.scoring import score_interview

QUESTIONS_PER_ROUND: dict[str, int] = {
    Round.PROJECT.value: 3,
    Round.TECHNICAL.value: 3,
    Round.HR.value: 2,
}
ROUND_TOPICS: dict[str, str] = {
    Round.PROJECT.value: "project",
    Round.TECHNICAL.value: "technical",
    Round.HR.value: "hr",
}
MAX_FOLLOWUPS = 2

logger = logging.getLogger(__name__)


@dataclass
class NextStep:
    question: InterviewTurn | None = None
    round_completed: str | None = None
    next_round: str | None = None
    finished: bool = False
    events: list[dict[str, Any]] = field(default_factory=list)


def _track_context(db: Session, user: User) -> tuple[str | None, dict[str, Any]]:
    """Resolve the student's track (Phase 2B) and its interview refinements."""
    from app.core.flags import is_enabled

    if not is_enabled("TRACKS_ENABLED"):
        return None, {}
    try:
        from app.services.tracks import resolve_track_for_user

        track = resolve_track_for_user(db, user)
    except Exception:  # pragma: no cover - defensive: never block an interview
        return None, {}
    if track is None:
        return None, {}
    weights: dict[str, Any] = {}
    if track.rubric_id:
        from app.models.track import TrackRubric

        rubric_variant = db.get(TrackRubric, track.rubric_id)
        if rubric_variant is not None:
            weights = dict(rubric_variant.weights or {})
    return track.slug, {
        "track_slug": track.slug,
        "rounds": _rounds_from_track(track),
        "question_set_id": str(track.question_set_id) if track.question_set_id else None,
        "probe_mode": track.project_probe_mode,
        "weights": weights,
    }


def _rounds_from_track(track: Any) -> list[str]:
    plan = track.round_plan or []
    for entry in plan:
        rounds = entry.get("rounds") if isinstance(entry, dict) else None
        if rounds:
            return [str(r) for r in rounds]
    return [r.value for r in ROUND_ORDER]


def _pick_probe(probe_mode: str | None, project_names: list[str]) -> str:
    name = project_names[0] if project_names else "your project"
    if probe_mode == "ai_ds":
        return (
            f"For {name}, how did you clean the data and check for leakage, and what baseline "
            "did you beat?"
        )
    if probe_mode == "core_to_it":
        return (
            f"For {name}, which part of the work would you reuse in a software role, and what "
            "engineering practice did you learn from it?"
        )
    if probe_mode == "vlsi_embedded":
        return (
            f"For {name}, what were the timing, power or memory constraints, and how did you "
            "verify them?"
        )
    return (
        f"For {name}, what was the hardest constraint you worked under, and what trade-off did "
        "you choose?"
    )


def create_interview(
    db: Session,
    user: User,
    *,
    resume: Resume,
    role: str,
    target_role: str | None,
    mode: str = "text",
    language: str | None = None,
    phase: str = "practice",
    focus: str | None = None,
) -> Interview:
    rubric = active_rubric(db, user.college_id)
    code = role_code(target_role or user.target_role or role)
    track_slug, track_meta = _track_context(db, user)
    track_rounds = track_meta.get("rounds") or [r.value for r in ROUND_ORDER]
    plan = _build_plan_if_enabled(resume=resume, role=code, focus=focus, rounds=track_rounds)
    opening_round = (plan or {}).get("opening_round") or track_rounds[0]
    interview = Interview(
        college_id=user.college_id,
        user_id=user.id,
        resume_id=resume.id,
        role=code if role in {"auto", ""} else role,
        status=InterviewStatus.ACTIVE.value,
        current_round=opening_round,
        current_index=0,
        rubric_version=rubric.version,
        prompt_version=prompt_version("interview_question"),
        model="mock",
        mode=mode,
        language=(language or user.interview_language or "en"),
        track_slug=track_slug,
        round_plan=track_rounds,
        plan=plan,
        deadline_at=datetime.now(UTC) + timedelta(seconds=_interview_budget_seconds()),
        phase=phase,
        question_set=track_meta.get("question_set_id", "") or "",
        scoring_status="pending",
    )
    interview._track_weights = track_meta.get("weights") or {}  # type: ignore[attr-defined]
    interview._probe_mode = track_meta.get("probe_mode")  # type: ignore[attr-defined]
    db.add(interview)
    gamification.touch_streak(user)
    db.flush()
    return interview


def _interview_budget_seconds() -> int:
    # Generous server-side wall-clock budget; per-question limits are separate.
    return max(6 * 3600, settings.interview_question_seconds * 20)


def _build_plan_if_enabled(
    *, resume: Resume | None, role: str, focus: str | None, rounds: list[str]
) -> dict[str, Any]:
    """Return the declared plan, or ``{}`` when the feature is off.

    An empty plan is what keeps flag-off behaviour byte-identical: every plan
    lookup returns ``None`` and question selection falls back to the legacy
    round-to-topic map.
    """
    from app.core.flags import is_enabled

    if not is_enabled("INTERVIEW_PLAN_ENABLED"):
        return {}
    from app.services.interview_planner import build_plan

    return build_plan(
        focus=focus,
        role=role,
        has_projects=bool(_project_names(resume)),
        rounds=rounds,
    )


def plan_summary(interview: Interview) -> list[dict[str, Any]]:
    """Student-facing view of the plan (empty list when there is no plan)."""
    from app.services.interview_planner import section_summary

    return section_summary(getattr(interview, "plan", None) or {})


def _project_names(resume: Resume | None) -> list[str]:
    if not resume or not resume.parsed_data:
        return []
    names = []
    for project in resume.parsed_data.get("projects", []) or []:
        name = str(project.get("name", "")).strip()
        if name and len(name) < 120:
            names.append(name)
    return names[:4]


def _asked_questions(db: Session, interview: Interview) -> list[str]:
    return [
        t.content
        for t in db.query(InterviewTurn)
        .filter(
            InterviewTurn.interview_id == interview.id,
            InterviewTurn.speaker == Speaker.INTERVIEWER.value,
        )
        .order_by(InterviewTurn.idx.asc())
        .all()
    ]


def _asked_in_current_round(db: Session, interview: Interview) -> list[str]:
    """Questions already asked in this round, in order.

    The global list is de-duplicated by the prompt renderer; this keeps the order
    and the round scope, which is what the question budget needs to decide
    whether a question would repeat.
    """
    return [
        t.content
        for t in db.query(InterviewTurn)
        .filter(
            InterviewTurn.interview_id == interview.id,
            InterviewTurn.speaker == Speaker.INTERVIEWER.value,
            InterviewTurn.round == interview.current_round,
        )
        .order_by(InterviewTurn.idx.asc())
        .all()
    ]


def _save_turn(
    db: Session,
    interview: Interview,
    *,
    speaker: Speaker,
    content: str,
    is_followup: bool = False,
    hint_used: bool = False,
    question_id: uuid.UUID | None = None,
) -> InterviewTurn:
    count = db.query(InterviewTurn).filter(InterviewTurn.interview_id == interview.id).count()
    turn = InterviewTurn(
        college_id=interview.college_id,
        interview_id=interview.id,
        idx=count,
        round=interview.current_round,
        speaker=speaker.value,
        content=content[:6000],
        is_followup=is_followup,
        hint_used=hint_used,
        question_id=question_id,
        source="voice" if interview.mode == "voice" else "text",
    )
    db.add(turn)
    db.flush()
    return turn


def _candidate_questions(
    db: Session,
    interview: Interview,
    *,
    limit: int = 4,
    dimension: str | None = None,
) -> list[Any]:
    """Retrieve reviewed questions only in production mode (content gate).

    When a plan section names a dimension, rows filed under that dimension are
    preferred and the rest are kept as fallback, so a thin bank degrades to the
    legacy retrieval instead of failing the interview.
    """
    topic = ROUND_TOPICS.get(interview.current_round, "technical")
    rows = retrieve_questions(
        db,
        college_id=interview.college_id,
        role=interview.role,
        topic=topic,
        query=f"{interview.role} {interview.current_round} {dimension or ''}".strip(),
        limit=limit * 3,
    )
    production = settings.is_production and settings.content_gate_enabled
    filtered = []
    for row in rows:
        status = getattr(row, "status", "draft")
        if status == QuestionStatus.FLAGGED.value or not row.is_active:
            continue
        if production and status != QuestionStatus.REVIEWED.value:
            continue
        filtered.append(row)
        if len(filtered) >= limit:
            break
    if dimension:
        filtered.sort(key=lambda row: getattr(row, "dimension", "general") != dimension)
    return filtered


def _reference_points(candidates: list[Any]) -> str:
    """Reference key points for the current question, from the reviewed bank.

    Only ``reference_key_points`` (the reviewed rubric block) is used. The older
    free-text ``key_points`` sketch the answer bullet list, not scoring guidance,
    so they are deliberately ignored.
    """
    lines: list[str] = []
    for row in candidates:
        for point in getattr(row, "reference_key_points", None) or []:
            text = str(point).strip()
            if text and text not in lines:
                lines.append(text)
        if len(lines) >= 6:
            break
    return "\n".join(f"- {line}" for line in lines[:6]) or "- (see question bank)"


def _project_evidence(resume: Resume | None, section: dict[str, Any] | None) -> str:
    """Project context for the interviewer prompt.

    Every round gets the compact, candidate-stated project evidence; the helper
    takes the section so a later slice can narrow it per dimension without
    changing the prompt contract.
    """
    del section
    return _project_block(resume)


def _project_block(resume: Resume | None) -> str:
    """Project context built only from what the resume states.

    Shaped like the previous ``"; ".join(project_names)`` string (names in
    order, ``No projects listed`` when empty) but with the candidate's own stack
    and claims appended, so the interviewer can probe something specific instead
    of a bare name.
    """
    names = _project_names(resume)
    if not names:
        return "No projects listed"
    details: dict[str, dict[str, Any]] = {}
    for project in (resume.parsed_data.get("projects") or []) if resume else []:
        if isinstance(project, dict):
            details[str(project.get("name", "")).strip()] = project
    parts: list[str] = []
    for name in names:
        project = details.get(name) or {}
        tech = ", ".join(str(t) for t in (project.get("tech") or [])[:6])
        claims = [str(c).strip()[:120] for c in (project.get("bullets") or [])[:2]]
        detail = "; ".join(piece for piece in [tech, *claims] if piece)
        parts.append(f"{name} ({detail})" if detail else name)
    return "; ".join(parts)


def _plan_section(interview: Interview, *, followup: bool) -> dict[str, Any] | None:
    """Current plan section, or ``None`` when the interview has no plan.

    A follow-up stays inside the section of the question it probes, so a probe
    never silently moves the interview to a different dimension.
    """
    from app.services.interview_planner import current_section

    plan = getattr(interview, "plan", None) or {}
    if not plan:
        return None
    index = max(0, int(interview.current_index) - 1) if followup else interview.current_index
    return current_section(plan, round_name=interview.current_round, index=max(0, int(index)))


def _section_by_dimension(interview: Interview, dimension: str) -> dict[str, Any] | None:
    """The section a probe belongs to, identified by its dimension.

    A probe keeps the section of the question it investigates, so the section is
    resolved by dimension rather than by the (moved-on) question index.
    """
    from app.services.interview_planner import sections_of

    plan = getattr(interview, "plan", None) or {}
    for section in sections_of(plan):
        if (
            section.get("round") == interview.current_round
            and section.get("dimension") == dimension
        ):
            return section
    return _plan_section(interview, followup=True)


def _questions_in_section(interview: Interview, section: dict[str, Any]) -> int:
    """How many direct questions of this round precede the current one (1-based)."""
    from app.services.interview_planner import section_index_for

    plan = getattr(interview, "plan", None) or {}
    position = section_index_for(
        plan, round_name=interview.current_round, index=interview.current_index
    )
    return position + 1 if position >= 0 else max(1, int(interview.current_index) + 1)


def _planned_questions_in_round(interview: Interview) -> int:
    """How many direct questions the plan allots to the current round."""
    from app.services.interview_planner import sections_of

    plan = getattr(interview, "plan", None) or {}
    total = sum(
        max(1, int(section.get("question_slots", 1) or 1))
        for section in sections_of(plan)
        if section.get("round") == interview.current_round
    )
    return total or QUESTIONS_PER_ROUND.get(interview.current_round, 3)


def _probe_budget_left(
    db: Session, interview: Interview, section: dict[str, Any] | None = None
) -> int:
    """Follow-ups still allowed in the section that was just answered.

    Without a plan the legacy per-interview cap applies unchanged. With a plan,
    the ceiling is that section's ``probe_budget`` and probes already spent in
    this round are deducted, so a plan spends probes in any round but never past
    its own declared budget.
    """
    if section is None:
        section = _plan_section(interview, followup=False)
    if section is None:
        return max(0, MAX_FOLLOWUPS - interview.followups_asked)
    from app.services.interview_planner import sections_of

    plan = getattr(interview, "plan", None) or {}
    round_sections = [s for s in sections_of(plan) if s.get("round") == interview.current_round]
    budget = max(0, int(section.get("probe_budget", 0) or 0))
    spent_in_round = (
        db.query(InterviewTurn)
        .filter(
            InterviewTurn.interview_id == interview.id,
            InterviewTurn.round == interview.current_round,
            InterviewTurn.speaker == Speaker.INTERVIEWER.value,
            InterviewTurn.is_followup.is_(True),
        )
        .count()
    )
    # Probes spent earlier in the round were charged to earlier sections.
    position = round_sections.index(section) if section in round_sections else 0
    earlier_budget = sum(
        max(0, int(s.get("probe_budget", 0) or 0)) for s in round_sections[:position]
    )
    return max(0, budget - max(0, spent_in_round - earlier_budget))


def generate_question(
    db: Session,
    user: User,
    interview: Interview,
    *,
    followup: bool,
    last_question: str = "",
    last_answer: str = "",
    probe_dimension: str = "",
) -> tuple[InterviewTurn, InterviewQuestionAI]:
    resume = db.get(Resume, interview.resume_id) if interview.resume_id else None
    projects = _project_names(resume)
    section = (
        _section_by_dimension(interview, probe_dimension)
        if followup and probe_dimension
        else _plan_section(interview, followup=followup)
    )
    dimension = str(section.get("dimension")) if section else None
    candidates = _candidate_questions(db, interview, dimension=dimension)
    candidate_prompts = [q.prompt for q in candidates]
    asked = _asked_questions(db, interview)
    earlier = [
        t.content
        for t in db.query(InterviewTurn)
        .filter(
            InterviewTurn.interview_id == interview.id,
            InterviewTurn.speaker == Speaker.CANDIDATE.value,
        )
        .order_by(InterviewTurn.idx.asc())
        .all()
    ]
    variables = {
        "role": interview.role,
        "round": interview.current_round,
        "language": interview.language or "en",
        "resume_block": fence_untrusted(
            "RESUME_CONTEXT", resume.raw_text if resume else "No resume on file", max_chars=6000
        ),
        "project_context": fence_untrusted(
            "PROJECT_CONTEXT",
            _project_evidence(resume, section),
            max_chars=1200,
        ),
        "question_bank": "\n".join(f"- {q}" for q in candidate_prompts) or "- (no candidates)",
        "asked": "\n".join(dict.fromkeys(f"- {q[:160]}" for q in asked[-9:])) or "- none",
        "asked_all": [q[:160] for q in asked],
        "asked_in_round": _asked_in_current_round(db, interview),
        "candidates": candidate_prompts,
        "project_names": projects,
        "last_question": last_question,
        "last_answer": sanitize_text(last_answer, max_chars=3000),
        "previous_question_block": fence_untrusted(
            "PREVIOUS_QUESTION", last_question, max_chars=800
        ),
        "previous_answer_block": fence_untrusted("CANDIDATE_ANSWER", last_answer, max_chars=3000),
        "earlier_turns": fence_untrusted(
            "EARLIER_ANSWERS", "\n".join(a[:300] for a in earlier[-4:]) or "none", max_chars=1600
        ),
        "reference_points": _reference_points(candidates),
        "track_context": (f"Track: {interview.track_slug}. " if interview.track_slug else ""),
    }
    if section is not None:
        from app.services.interview_planner import DIMENSIONS

        variables.update(
            {
                "dimension": dimension or "",
                "dimension_goal": DIMENSIONS.get(dimension or "", ""),
                "depth": str(section.get("depth", "medium")),
                "section_goal": str(section.get("goal", "")),
                "question_number": str(_questions_in_section(interview, section)),
                "project_block": fence_untrusted(
                    "PROJECT_EVIDENCE", _project_evidence(resume, section), max_chars=1600
                ),
            }
        )
    if interview.current_round == Round.PROJECT.value and not followup:
        variables["vehicle_hint"] = _pick_probe(getattr(interview, "_probe_mode", None), projects)
    llm = LLMClient(db, user, feature="interview_question")
    prompt_id = "interview_followup" if followup else "interview_question"
    ai, meta = llm.structured(prompt_id, variables, InterviewQuestionAI, retries=1)

    source_id: uuid.UUID | None = None
    for row in candidates:
        if str(row.prompt).strip() and str(row.prompt).strip()[:60] in ai.question:
            source_id = row.id
            break
    turn = _save_turn(
        db,
        interview,
        speaker=Speaker.INTERVIEWER,
        content=ai.question,
        is_followup=followup,
        question_id=source_id,
    )
    interview.model = meta.model
    interview.prompt_version = prompt_version(prompt_id)
    interview.current_question_started_at = datetime.now(UTC)
    interview.tokens_used = (interview.tokens_used or 0) + meta.total_tokens
    # A hard token cap must never throw away a completed interview; the client
    # caps turns per round, so this only logs an over-budget session.
    if interview.tokens_used > settings.interview_max_tokens:
        logger.warning("interview_over_token_budget interview=%s", interview.id)
    db.flush()
    return turn, ai


def start_interview(db: Session, user: User, interview: Interview) -> InterviewTurn:
    turn, _ = generate_question(db, user, interview, followup=False)
    return turn


def submit_answer(
    db: Session,
    user: User,
    interview: Interview,
    content: str,
    *,
    answer_seconds: int = 0,
    idempotency_key: str | None = None,
) -> NextStep:
    if interview.status != InterviewStatus.ACTIVE.value:
        raise ApiError(409, "Interview is already complete", "interview_complete")
    if idempotency_key:
        existing = (
            db.query(InterviewTurn)
            .filter(
                InterviewTurn.interview_id == interview.id,
                InterviewTurn.idempotency_key == idempotency_key,
            )
            .one_or_none()
        )
        if existing is not None:
            # Replayed submission after a reconnect: return the next pending question.
            return NextStep()
    answer = sanitize_text(content, max_chars=4000)
    if len(answer.strip()) < 2:
        raise ApiError(422, "Answer is too short", "answer_too_short")

    last_question = (
        db.query(InterviewTurn)
        .filter(
            InterviewTurn.interview_id == interview.id,
            InterviewTurn.speaker == Speaker.INTERVIEWER.value,
        )
        .order_by(InterviewTurn.idx.desc())
        .first()
    )
    turn = _save_turn(db, interview, speaker=Speaker.CANDIDATE, content=answer)
    turn.answer_seconds = max(0, answer_seconds)
    turn.idempotency_key = idempotency_key
    step = NextStep()

    word_count = len(answer.split())
    answered_direct = last_question is not None and not last_question.is_followup

    # The section the question just answered belonged to, resolved *before* the
    # index moves on. A probe is charged to this section.
    answered_section = _plan_section(interview, followup=False) if answered_direct else None

    # With a plan, the section's own probe budget decides whether a probe is
    # allowed in *any* round; without a plan the legacy project-round/word-count
    # gate is unchanged.
    wants_followup = (
        answered_direct
        and (answered_section is not None or interview.current_round == Round.PROJECT.value)
        and _probe_budget_left(db, interview, answered_section) > 0
        and (answered_section is not None or word_count < 150)
    )
    if wants_followup and last_question is not None:
        question, _ = generate_question(
            db,
            user,
            interview,
            followup=True,
            last_question=last_question.content,
            last_answer=answer,
            probe_dimension=(
                str(answered_section.get("dimension", "")) if answered_section else ""
            ),
        )
        interview.followups_asked += 1
        # A direct question's slot is already spent; answering the probe does not
        # spend another, so the next direct question is the next section rather
        # than a repeat of the section just probed.
        interview.current_index += 1
        step.question = question
        return step

    # A direct question consumes its slot.
    if answered_direct:
        interview.current_index += 1

    planned = QUESTIONS_PER_ROUND.get(interview.current_round, 3)
    if _plan_section(interview, followup=False) is not None:
        # A planned round asks one question per planned section; the legacy
        # per-round cap must not cut a section the plan declared.
        planned = _planned_questions_in_round(interview)
    if interview.current_index >= planned:
        step.round_completed = interview.current_round
        round_plan = interview.round_plan or [r.value for r in ROUND_ORDER]
        current_idx = (
            round_plan.index(interview.current_round)
            if interview.current_round in round_plan
            else len(round_plan) - 1
        )
        if current_idx >= len(round_plan) - 1:
            step.finished = True
            interview.current_index = planned
            db.flush()
            return step
        interview.current_round = round_plan[current_idx + 1]
        interview.current_index = 0
        interview.followups_asked = 0
        step.next_round = interview.current_round

    if interview.status != InterviewStatus.ACTIVE.value:
        # A safety cap (for example the per-interview token budget) ended the session.
        db.flush()
        return step
    question, _ = generate_question(db, user, interview, followup=False)
    step.question = question
    db.flush()
    return step


def finish_interview(
    db: Session,
    user: User,
    interview: Interview,
    rubric: RubricVersion,
    client: LLMClient | None = None,
) -> dict[str, Any]:
    try:
        return _finish_and_score(db, user, interview, rubric, client)
    except (AIOutputError, BudgetExceededError):
        interview.scoring_status = "scoring_failed"
        interview.status = InterviewStatus.COMPLETED.value
        interview.completed_at = interview.completed_at or datetime.now(UTC)
        db.commit()
        raise


def _finish_and_score(
    db: Session,
    user: User,
    interview: Interview,
    rubric: RubricVersion,
    client: LLMClient | None = None,
) -> dict[str, Any]:
    turns = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == interview.id)
        .order_by(InterviewTurn.idx.asc())
        .all()
    )
    result = score_interview(db, user, interview, rubric, turns, client=client)
    interview.status = InterviewStatus.COMPLETED.value
    interview.completed_at = datetime.now(UTC)
    if interview.started_at:
        start = interview.started_at
        if start.tzinfo is None:
            start = start.replace(tzinfo=UTC)
        interview.duration_seconds = max(0, int((interview.completed_at - start).total_seconds()))
    gamification.touch_streak(user)
    gamification.award_xp(user, 60)
    db.flush()
    return result


def score_finished_interview(
    db: Session, user: User, interview: Interview, rubric: RubricVersion
) -> dict[str, Any]:
    """Background-worker entry point. Never raises for a scoring failure."""
    turns = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == interview.id)
        .order_by(InterviewTurn.idx.asc())
        .all()
    )
    try:
        result = score_interview(db, user, interview, rubric, turns)
        interview.status = InterviewStatus.COMPLETED.value
        interview.completed_at = interview.completed_at or datetime.now(UTC)
        interview.scoring_status = "scored"
        db.commit()
        try:
            _attach_narrative_feedback(db, user, interview, result)
            db.commit()
        except (AIOutputError, BudgetExceededError):
            db.rollback()
        return result
    except (AIOutputError, BudgetExceededError) as exc:
        db.rollback()
        interview.scoring_status = "scoring_failed"
        interview.status = InterviewStatus.COMPLETED.value
        interview.completed_at = interview.completed_at or datetime.now(UTC)
        db.commit()
        return {"error": str(exc), "scoring_status": "scoring_failed"}


def _attach_narrative_feedback(
    db: Session, user: User, interview: Interview, result: dict[str, Any]
) -> None:
    turns = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == interview.id)
        .order_by(InterviewTurn.idx.asc())
        .all()
    )
    from app.services.scoring import build_transcript

    scores_block = "\n".join(
        f"- {c['label']}: {c['score']}/10 - {c['note']}" for c in result.get("criteria", [])
    )
    variables = {
        "language": interview.language or "en",
        "scores_block": scores_block,
        "transcript_block": fence_untrusted(
            "TRANSCRIPT", build_transcript(turns), max_chars=14_000
        ),
    }
    llm = LLMClient(db, user, feature="interview_feedback")
    narrative, meta = llm.structured("interview_feedback", variables, FeedbackAI, retries=1)
    feedback = dict(interview.feedback or {})
    feedback.update(
        {
            "summary": narrative.summary,
            "strengths": narrative.strengths,
            "improvements": narrative.improvements,
            "next_actions": narrative.next_actions,
        }
    )
    interview.feedback = feedback
    row = db.query(InterviewScore).filter(InterviewScore.interview_id == interview.id).one_or_none()
    if row is not None:
        row.feedback_prompt_version = prompt_version("interview_feedback")
    db.flush()


def monthly_tokens(db: Session, user: User) -> int:
    from app.services.cost import current_month

    total = (
        db.query(UsageEvent)
        .filter(UsageEvent.user_id == user.id, UsageEvent.month == current_month())
        .all()
    )
    return sum(row.input_tokens + row.output_tokens for row in total)


def hint_for(db: Session, interview: Interview) -> str:
    last_question = (
        db.query(InterviewTurn)
        .filter(
            InterviewTurn.interview_id == interview.id,
            InterviewTurn.speaker == Speaker.INTERVIEWER.value,
        )
        .order_by(InterviewTurn.idx.desc())
        .first()
    )
    topic = last_question.content if last_question else "your answer"
    return (
        "Structure: one-line context, the decision you made, the trade-off, then the measurable "
        f"result. For “{topic[:90]}…”, name one concrete constraint and one thing you would change."
    )


def get_owned_interview(db: Session, user: User, interview_id: uuid.UUID) -> Interview:
    interview = (
        db.query(Interview)
        .filter(
            Interview.id == interview_id,
            Interview.user_id == user.id,
            Interview.college_id == user.college_id,
        )
        .one_or_none()
    )
    if interview is None:
        raise NotFoundError("Interview not found")
    return interview


def rubric_for_interview(db: Session, user: User, interview: Interview) -> RubricVersion:
    row = (
        db.query(RubricVersion)
        .filter(
            RubricVersion.college_id == user.college_id,
            RubricVersion.version == interview.rubric_version,
        )
        .one_or_none()
    )
    if row is None:
        return active_rubric(db, user.college_id)
    weights = getattr(interview, "_track_weights", None)
    if weights:
        row = RubricVersion(
            college_id=row.college_id,
            version=row.version,
            label=row.label,
            criteria=apply_track_weights(row.criteria, weights),
            is_active=row.is_active,
        )
    return row
