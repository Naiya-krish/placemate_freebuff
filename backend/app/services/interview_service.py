"""Interview state machine, question generation and adaptive follow-ups."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.exc import OperationalError, ProgrammingError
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
from app.schemas.ai import AnswerAssessmentAI, FeedbackAI, InterviewQuestionAI, ProbeQuestionAI
from app.services import gamification, probing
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
    #: B3 probe metadata for the question just generated (``None`` when no probe).
    probe: dict[str, Any] | None = None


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
    plan = _build_plan_if_enabled(db, resume=resume, role=code, focus=focus, rounds=track_rounds)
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
    db: Session, *, resume: Resume | None, role: str, focus: str | None, rounds: list[str]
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
        # B2: with structured project evidence the project arc is driven by the
        # student's *confirmed* profiles, not by names scraped from the resume.
        has_projects=_has_interview_projects(db, resume),
        rounds=rounds,
        # B5: off collapses HR back to the pre-B5 single section.
        hr_depth=is_enabled("HR_DEPTH_ENABLED"),
    )


def _has_interview_projects(db: Session, resume: Resume | None) -> bool:
    """Whether a project section can be grounded in real evidence.

    Always true off B2 (unchanged: any listed project name counts). With B2 on, at
    least one project must have been **confirmed by the student**, because an
    unconfirmed profile is the resume's words and must never be interviewed as if
    it were theirs. Uses the caller's session so a profile confirmed earlier in the
    same request is visible.
    """
    if resume is None or not _project_names(resume):
        return False
    from app.core.flags import is_enabled

    if not is_enabled("PROJECT_INTERVIEW_ENABLED"):
        return True
    from app.models.project import ProjectProfile

    try:
        row = (
            db.query(ProjectProfile.id)
            .filter(
                ProjectProfile.college_id == resume.college_id,
                ProjectProfile.user_id == resume.user_id,
                ProjectProfile.resume_id == resume.id,
                ProjectProfile.confirmed.is_(True),
            )
            .first()
        )
    except (OperationalError, ProgrammingError):
        # Table not migrated yet: fail closed (no project sections) instead of
        # asking about projects the student never confirmed.
        logger.warning("project_profiles unavailable; plan omits project sections")
        return False
    return row is not None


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
    dimension: str | None = None,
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
        dimension=dimension or None,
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
    competency: str | None = None,
) -> list[Any]:
    """Retrieve reviewed questions only in production mode (content gate).

    When a plan section names a dimension, rows filed under that dimension are
    preferred and the rest are kept as fallback, so a thin bank degrades to the
    legacy retrieval instead of failing the interview.

    B5: an HR section names a **competency**. Its reviewed prompts are put first so the
    interviewer opens on that competency and cannot drift onto the same theme twice. The
    competency prompts are ordinary bank questions, so the content gate still applies to
    them like any other row.
    """
    topic = ROUND_TOPICS.get(interview.current_round, "technical")
    rows = retrieve_questions(
        db,
        college_id=interview.college_id,
        role=interview.role,
        topic=topic,
        query=f"{interview.role} {interview.current_round} {dimension or ''} {competency or ''}".strip(),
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


def _has_stated_claim(profiles: list[dict[str, Any]], dimension: str) -> bool:
    """Whether any confirmed project states something the dimension can build on."""
    from app.services.project_evidence import DIMENSION_ARTEFACTS

    wanted = DIMENSION_ARTEFACTS.get(dimension, ()) or ("problem", "architecture")
    for profile in profiles:
        claims = profile.get("claims") or {}
        if any((claims.get(artefact) or {}).get("text") for artefact in wanted):
            return True
    return False


def _prompt_for(
    *,
    followup: bool,
    section: dict[str, Any] | None,
    profiles: list[dict[str, Any]],
    adaptive: bool = False,
) -> str:
    """Prompt id for this turn.

    ``project_probe`` (B2) is used only when a project section has confirmed, stated
    evidence to probe. A follow-up keeps its own prompt, and a project section with no
    usable evidence falls back to ``interview_question`` - question selection and every
    flag-off path therefore stay exactly as they were.

    ``followup`` (B3) is chosen only for a probe the engine actually decided on; every
    other follow-up keeps ``interview_followup`` as before.
    """
    if followup:
        return "interview_probe" if adaptive else "interview_followup"
    dimension = str((section or {}).get("dimension") or "")
    if dimension.startswith("project_") and _has_stated_claim(profiles, dimension):
        return "project_probe"
    return "interview_question"


def _project_evidence(
    resume: Resume | None,
    section: dict[str, Any] | None,
    profiles: list[dict[str, Any]] | None = None,
) -> str:
    """Project context for the interviewer prompt.

    When B2 is on, ``profiles`` are the student's **confirmed** project profiles and
    the structured block is used: every artefact the student actually claimed, across
    every project, so a question can target architecture, data, security or
    deployment specifically instead of a bare project name.

    The current section's dimension decides which artefacts are listed first, and
    which project the question must open on (see :func:`_target_project`), so a
    ``project_data`` section is grounded in what the student said about their schema
    rather than in their deployment story.

    When B2 is off (or the student has no confirmed projects) this falls back to
    :func:`_project_block`, which is exactly the prompt the interviewer received
    before this slice - that is what keeps flag-off behaviour unchanged.
    """
    if profiles:
        from app.services.project_evidence import project_block

        return project_block(
            _project_order(profiles, section),
            dimension=str((section or {}).get("dimension") or "") or None,
        )
    return _project_block(resume)


def _project_order(
    profiles: list[dict[str, Any]], section: dict[str, Any] | None
) -> list[dict[str, Any]]:
    """Projects with the one the section should open on first.

    Rotation, not invention: every confirmed project gets asked about, and the
    project that starts the list is the one that best evidences the section's
    dimension (the artefact the dimension is about), ties broken by resume order.
    A section with no dimension keeps resume order.
    """
    from app.services.project_evidence import DIMENSION_ARTEFACTS

    dimension = str((section or {}).get("dimension") or "")
    wanted = DIMENSION_ARTEFACTS.get(dimension, ())
    if not wanted:
        return list(profiles)

    def rank(item: tuple[int, dict[str, Any]]) -> tuple[int, int]:
        index, profile = item
        claims = profile.get("claims") or {}
        best = next(
            (n for n, artefact in enumerate(wanted) if (claims.get(artefact) or {}).get("text")),
            len(wanted),
        )
        return (best, index)

    return [profile for _index, profile in sorted(enumerate(profiles), key=rank)]


def _target_project(profiles: list[dict[str, Any]], section: dict[str, Any] | None) -> str:
    """The confirmed project this section must ask about, or ``""``.

    Empty when B2 is off, when no profile is confirmed, or when the current section
    is not a project section - in which case the legacy behaviour stands.
    """
    if not profiles:
        return ""
    dimension = str((section or {}).get("dimension") or "")
    if section is not None and not dimension.startswith("project_"):
        return ""
    return str(_project_order(profiles, section)[0].get("name", ""))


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


def _section_by_dimension(
    interview: Interview, dimension: str, competency: str | None = None
) -> dict[str, Any] | None:
    """The section a probe belongs to, identified by its dimension.

    A probe keeps the section of the question it investigates, so the section is
    resolved by dimension rather than by the (moved-on) question index.

    B5: HR sections all share the ``hr_behavioural`` dimension and differ only by
    competency, so a dimension-only match would always return the *first* HR slot -
    which is why a coach probe on the third competency could carry the first one's
    goal (and, before this, no competency at all). The competency disambiguates; the
    index-based section is the fallback when the caller cannot supply one.
    """
    from app.services.interview_planner import sections_of

    plan = getattr(interview, "plan", None) or {}
    matches = [
        section
        for section in sections_of(plan)
        if section.get("round") == interview.current_round and section.get("dimension") == dimension
    ]
    if competency:
        for section in matches:
            if section.get("competency") == competency:
                return section
    if len(matches) == 1:
        return matches[0]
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


def _confirmed_project_profiles(
    db: Session, interview: Interview, resume: Resume | None
) -> list[dict[str, Any]]:
    """Confirmed project profiles for this interview, or ``[]`` when B2 is off.

    Only **confirmed** profiles are used. An unconfirmed profile is the resume's
    words, not the student's, and ``AGENTS.md`` section 15 forbids treating resume
    text as proof of ownership. A project the student deleted has no row, so it can
    never be asked about.

    Tenant-scoped by construction: the query filters ``college_id`` *and* ``user_id``
    as well as the interview's own resume, so one student's project evidence cannot
    reach another student's interview.
    """
    from app.core.flags import is_enabled

    if not is_enabled("PROJECT_INTERVIEW_ENABLED") or resume is None:
        return []
    from app.models.project import ProjectProfile

    rows = (
        db.query(ProjectProfile)
        .filter(
            ProjectProfile.college_id == interview.college_id,
            ProjectProfile.user_id == interview.user_id,
            ProjectProfile.resume_id == resume.id,
            ProjectProfile.confirmed.is_(True),
        )
        .order_by(ProjectProfile.ordinal.asc())
        .all()
    )
    return [
        {
            "name": row.name,
            "confirmed": True,
            "claims": {k: v for k, v in (row.claims or {}).items() if not k.startswith("_")},
        }
        for row in rows
    ]


def generate_question(
    db: Session,
    user: User,
    interview: Interview,
    *,
    followup: bool,
    last_question: str = "",
    last_answer: str = "",
    probe_dimension: str = "",
    probe: dict[str, Any] | None = None,
) -> tuple[InterviewTurn, InterviewQuestionAI]:
    """Ask the next question.

    ``probe`` (B3) is the decision the probing engine made about the answer just
    received. When it is present the question is written by that decision (trigger,
    claim, hypothetical disclosure) instead of the generic follow-up; when it is
    absent every existing path behaves exactly as before.
    """
    resume = db.get(Resume, interview.resume_id) if interview.resume_id else None
    projects = _project_names(resume)
    section = (
        _section_by_dimension(interview, probe_dimension)
        if followup and probe_dimension
        else _plan_section(interview, followup=followup)
    )
    dimension = str(section.get("dimension")) if section else None
    competency = str(section.get("competency")) if section and section.get("competency") else None
    profiles = _confirmed_project_profiles(db, interview, resume)
    candidates = _candidate_questions(db, interview, dimension=dimension, competency=competency)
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
            _project_evidence(resume, section, profiles),
            max_chars=2400,
        ),
        # B2: the confirmed project this section must open on (empty = legacy).
        "project_target": _target_project(profiles, section),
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
                    "PROJECT_EVIDENCE",
                    _project_evidence(resume, section, profiles),
                    max_chars=2400,
                ),
            }
        )
    if interview.current_round == Round.PROJECT.value and not followup:
        variables["vehicle_hint"] = _pick_probe(getattr(interview, "_probe_mode", None), projects)
    adaptive_probe = bool(probe) and followup
    if adaptive_probe:
        variables.update(_probe_variables(db, interview, probe or {}, profiles, section))
        if section is None:
            # A probe on an interview with no plan (the legacy round map): the probe
            # prompt still needs the dimension goal, so supply the dimension's default
            # rather than letting prompt resolution fail. A probe must work without B1.
            from app.services.interview_planner import DIMENSIONS

            variables["dimension_goal"] = DIMENSIONS.get(
                str(variables.get("dimension") or ""), "interview depth"
            )
    llm = LLMClient(db, user, feature="interview_question")
    prompt_id = _prompt_for(
        followup=followup, section=section, profiles=profiles, adaptive=adaptive_probe
    )
    if adaptive_probe:
        ai, meta = _generate_probe(
            db,
            user,
            llm,
            probe or {},
            variables,
            section=section,
            followup=followup,
        )
    else:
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
        # ``interview_turns.dimension`` is B3's column: only B3 writes it. With probing
        # off the row stays exactly as it was before this slice, even though a B1 plan
        # knows the dimension - flag-off must be byte-identical, not merely equivalent.
        dimension=dimension if adaptive_probe else None,
    )
    interview.model = meta.model
    interview.prompt_version = prompt_version(prompt_id)
    interview.current_question_started_at = datetime.now(UTC)
    interview.tokens_used = (interview.tokens_used or 0) + int(getattr(meta, "total_tokens", 0))
    # A hard token cap must never throw away a completed interview; the client
    # caps turns per round, so this only logs an over-budget session.
    if interview.tokens_used > settings.interview_max_tokens:
        logger.warning("interview_over_token_budget interview=%s", interview.id)
    db.flush()
    return turn, ai


# --- B3: adaptive probing ----------------------------------------------------


def _probing_enabled() -> bool:
    from app.core.flags import is_enabled

    return is_enabled("INTERVIEW_PROBING_ENABLED")


def _probe_variables(
    db: Session,
    interview: Interview,
    probe: dict[str, Any],
    profiles: list[dict[str, Any]],
    section: dict[str, Any] | None,
) -> dict[str, Any]:
    """Variables the ``interview_probe`` prompt needs.

    Everything untrusted goes through :func:`fence_untrusted`: the candidate's answer,
    the confirmed project evidence, and the claim the engine extracted from their own
    words. The trigger, the reason and the hypothetical flag are engine output, so they
    are rendered as plain values.
    """
    return {
        "trigger": str(probe.get("trigger") or "technical_depth"),
        "probe_reason": str(probe.get("reason") or "")[:300],
        "probe_index": int(getattr(interview, "followups_asked", 0) or 0),
        "dimension": str(probe.get("dimension") or (section or {}).get("dimension") or ""),
        # The claim is untrusted text, but it is *data for the prompt*, not something the
        # provider parses: the prompt already sits inside the untrusted guard and every
        # field is length-capped. Wrapping it in ``fence_untrusted`` here leaked the
        # fence markers into the question the student read (found in the browser).
        "claim": " ".join(str(probe.get("claim") or "none").split())[:400],
        # A real boolean for the providers; the prompt states the rule in words.
        "hypothetical": bool(probe.get("hypothetical")),
        "asked_in_round_block": fence_untrusted(
            "ASKED_QUESTIONS",
            "\n".join(f"- {q[:160]}" for q in _asked_in_current_round(db, interview)) or "- none",
            max_chars=1600,
        ),
        "project_block": fence_untrusted(
            "PROJECT_EVIDENCE",
            _project_evidence(
                db.get(Resume, interview.resume_id) if interview.resume_id else None,
                section,
                profiles,
            ),
            max_chars=2400,
        ),
    }


def _model_meta_placeholder() -> dict[str, Any]:
    """Usage shape for a probe written by the deterministic repair path."""
    return {"model": "deterministic", "total_tokens": 0}


def _generate_probe(
    db: Session,
    user: User,
    llm: LLMClient,
    probe: dict[str, Any],
    variables: dict[str, Any],
    *,
    section: dict[str, Any] | None,
    followup: bool,
) -> tuple[InterviewQuestionAI, Any]:
    """Write the probe, repair it deterministically if it cannot be used.

    Three failure modes are handled, and none of them may break the interview:

    * the model output fails schema validation (after the client's retry) - repaired;
    * the model repeats a question already asked - repaired;
    * the provider is unavailable - repaired.

    A repaired probe is the deterministic one, still addressed at the decided trigger,
    and it is recorded as a fallback so the audit trail shows the model did not write
    it. The alternative (ending the interview mid-answer) would punish the candidate for
    an infrastructure failure.
    """
    _ = (db, followup)
    meta: Any = _model_meta_placeholder()
    repair_reason = ""
    asked_all = [str(q) for q in variables.get("asked_all") or [] if str(q).strip()]
    try:
        parsed, meta = llm.structured(
            "interview_probe", variables, ProbeQuestionAI, retries=1, task="interview_probe"
        )
        question = parsed.question
        hypothetical = bool(parsed.hypothetical or probe.get("hypothetical"))
        intent = parsed.intent
        difficulty = parsed.difficulty
        fallback = False
        # A model-written probe that repeats an earlier question is repaired with the
        # same distinct angle rather than asked again.
        if probing.is_repetition(question, asked_all):
            question = probing.deterministic_probe(
                probing.ProbeDecision(
                    probe=True,
                    trigger=str(probe.get("trigger") or "technical_depth"),
                    reason=str(probe.get("reason") or ""),
                    claim=str(probe.get("claim") or ""),
                    hypothetical=bool(probe.get("hypothetical")),
                ),
                dimension=str((section or {}).get("dimension") or ""),
                section=section,
                last_answer=str(variables.get("last_answer") or ""),
                angle_index=int(variables.get("probe_index", 0) or 0),
            )
            fallback = True
            repair_reason = "repeated_question"
    except (AIOutputError, BudgetExceededError) as exc:
        logger.warning(
            "probe_generation_failed interview=%s trigger=%s error=%s",
            user.id,
            probe.get("trigger"),
            type(exc).__name__,
        )
        repair_reason = type(exc).__name__
        decision = probing.ProbeDecision(
            probe=True,
            trigger=str(probe.get("trigger") or "technical_depth"),
            reason=str(probe.get("reason") or ""),
            claim=str(probe.get("claim") or ""),
            hypothetical=bool(probe.get("hypothetical")),
        )
        question = probing.deterministic_probe(
            decision,
            dimension=str((section or {}).get("dimension") or ""),
            section=section,
            last_answer=str(variables.get("last_answer") or ""),
        )
        hypothetical = bool(probe.get("hypothetical"))
        intent = f"probe {probe.get('trigger')}"
        difficulty = str(variables.get("depth", "medium"))
        fallback = True

    if probing.is_repetition(question, asked_all):
        # The repaired probe repeated an earlier question too: take a fresh angle.
        question = probing.deterministic_probe(
            probing.ProbeDecision(
                probe=True,
                trigger=str(probe.get("trigger") or "technical_depth"),
                claim=str(probe.get("claim") or ""),
                hypothetical=bool(probe.get("hypothetical")),
                reason=str(probe.get("reason") or ""),
            ),
            dimension=str((section or {}).get("dimension") or ""),
            section=section,
            last_answer=str(variables.get("last_answer") or ""),
            angle_index=int(variables.get("probe_index", 0) or 0) + 1,
        )
        repair_reason = repair_reason or "repeated_question"
        if probing.is_repetition(question, asked_all):
            # Every angle is used: still probe the same gap, as a distinct review question.
            question = (
                "Reviewing your answers so far: what would a reviewer still want to know "
                "about that?"
            )

    if hypothetical and not _mentions_hypothetical(question):
        question = f"Hypothetically, {question[:520]}"

    # Enforce "one question at a time" for *any* probe, model-written or repaired:
    # a provider that returns two questions must not reach the candidate that way.
    if question.count("?") > 1:
        question = question.split("?")[0].strip().rstrip(" ,;-") + "?"

    ai = InterviewQuestionAI(
        question=question,
        intent=intent,
        difficulty=difficulty,
        source_question="",
    )
    probe["generation_fallback"] = fallback
    probe["repair_reason"] = repair_reason
    probe["hypothetical"] = hypothetical
    return ai, meta


def _mentions_hypothetical(question: str) -> bool:
    lowered = question.lower()
    return any(
        marker in lowered
        for marker in ("hypothetical", "imagine", "suppose", "pretend", "if you were")
    )


def assess_answer(
    db: Session,
    user: User,
    interview: Interview,
    *,
    question: str,
    answer: str,
    section: dict[str, Any] | None,
    profiles: list[dict[str, Any]],
) -> probing.Assessment:
    """Classify one answer through validated structured output, then reconcile it.

    The model call is bounded: one attempt plus one retry, and any failure (provider,
    schema, budget) yields :func:`probing.failed_assessment` rather than an exception.
    A failed assessment never justifies a probe, so a broken provider can slow the
    interview down but can never make it probe nonsense or retry in a loop.
    """
    from app.services.interview_planner import DIMENSIONS

    dimension = str((section or {}).get("dimension") or "")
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
        "dimension": dimension or "general",
        "dimension_goal": DIMENSIONS.get(dimension, "general interview depth"),
        # ``last_answer`` is the classifier's own view of the answer; the fenced block is
        # the prompt's. Both carry the same text, so the prompt contract and the mock
        # provider agree (browser QA found the mock reading an empty ``last_answer``).
        "last_answer": sanitize_text(answer, max_chars=3000),
        "previous_question_block": fence_untrusted("PREVIOUS_QUESTION", question, max_chars=800),
        "previous_answer_block": fence_untrusted("CANDIDATE_ANSWER", answer, max_chars=3000),
        "earlier_turns": fence_untrusted(
            "EARLIER_ANSWERS",
            "\n".join(a[:300] for a in earlier[-4:]) or "none",
            max_chars=1600,
        ),
        "project_block": fence_untrusted(
            "PROJECT_EVIDENCE",
            _project_evidence(db.get(Resume, interview.resume_id), section, profiles),
            max_chars=2400,
        ),
        # A real boolean, never the string "false": a string is truthy, which would mark
        # every probe as hypothetical (found by browser QA on the running app).
        "hypothetical": not profiles and dimension.startswith("project_"),
    }
    llm = LLMClient(db, user, feature="interview_probe")
    try:
        parsed, _meta = llm.structured(
            "answer_assessment", variables, AnswerAssessmentAI, retries=1, task="answer_assessment"
        )
    except (AIOutputError, BudgetExceededError) as exc:
        return probing.failed_assessment(type(exc).__name__)
    return probing.reconcile(parsed, answer, profiles)


def _thread_depth(db: Session, interview: Interview) -> int:
    """How many follow-ups **in a row** precede the latest answer.

    Stops at the first direct question walking backwards: a new section starts a new
    thread, and probing is allowed there again. Counting the last eight interviewer
    turns regardless of position meant that once any earlier section had probed, every
    later section's first answer saw ``thread_depth >= MAX_THREAD_DEPTH`` and could never
    be probed at all (found in B5: no HR answer could ever earn a STAR probe).
    """
    turns = (
        db.query(InterviewTurn)
        .filter(
            InterviewTurn.interview_id == interview.id,
            InterviewTurn.speaker == Speaker.INTERVIEWER.value,
        )
        .order_by(InterviewTurn.idx.desc())
        .limit(8)
        .all()
    )
    depth = 0
    for turn in turns:
        if not turn.is_followup:
            # A direct question closes the thread: nothing before it is part of it.
            break
        depth += 1
    return depth


def _legacy_followup_allowed(
    db: Session, interview: Interview, *, answered_direct: bool, word_count: int
) -> bool:
    """The pre-B3 gate, unchanged: a planned section or the project round, budget left,
    and (project round only) an answer shorter than 150 words."""
    section = _plan_section(interview, followup=False) if answered_direct else None
    return bool(
        answered_direct
        and (section is not None or interview.current_round == Round.PROJECT.value)
        and _probe_budget_left(db, interview, section) > 0
        and (section is not None or word_count < 150)
    )


def _probe_or_legacy(
    db: Session,
    user: User,
    interview: Interview,
    *,
    answer: str,
    last_question: InterviewTurn | None,
    answered_section: dict[str, Any] | None,
    answered_direct: bool,
    legacy_followup: bool,
    word_count: int,
) -> tuple[bool, dict[str, Any] | None]:
    """Decide, under B3, whether the next turn is a probe; audit either way.

    The assessment is recorded on the *answer* turn even when no probe follows: a
    silent decision is still a decision, and the student's feedback (B4) and any
    review must be able to see that the interviewer considered a probe and why it
    did not ask one.

    Budget is never spent by this function. It only reports what the engine decided;
    ``submit_answer`` spends the budget when it actually generates the probe.
    """
    dimension = str((answered_section or {}).get("dimension") or "")
    answer_turn = (
        db.query(InterviewTurn)
        .filter(
            InterviewTurn.interview_id == interview.id,
            InterviewTurn.speaker == Speaker.CANDIDATE.value,
        )
        .order_by(InterviewTurn.idx.desc())
        .first()
    )
    if answer_turn is not None:
        answer_turn.dimension = dimension or None

    if last_question is None:
        return legacy_followup, None

    profiles = _confirmed_project_profiles(
        db, interview, db.get(Resume, interview.resume_id) if interview.resume_id else None
    )
    facts = probing.InterviewFacts(
        round=interview.current_round,
        dimension=dimension,
        section=answered_section,
        budget_left=_probe_budget_left(db, interview, answered_section),
        answered_direct=answered_direct,
        thread_depth=_thread_depth(db, interview),
        confirmed_profiles=profiles,
        asked_questions=_asked_questions(db, interview),
        adaptive=True,
        # B5: STAR structure only applies to a behavioural section, and only when the
        # HR-depth flag is on.
        competency=str((answered_section or {}).get("competency") or ""),
        answer=answer,
        hr_depth=bool(settings.flag("HR_DEPTH_ENABLED")),
    )
    from_length_gate = False

    if len(answer.strip()) < probing.MIN_ANSWER_CHARS:
        # Nothing to assess: a two-word answer is not evidence of anything, and asking
        # a model to classify it would spend budget to learn nothing.
        decision = probing.ProbeDecision(probe=False, declined_because="answer_too_short")
        assessment = probing.Assessment(
            classifications=(),
            trigger="none",
            claim="",
            claim_status="unknown",
            technology="",
            evidence_ref="",
            reason="answer too short to assess",
            hypothetical=False,
            degraded=True,
        )
    elif not answered_direct or last_question.is_followup:
        # A probe may never probe a probe, and an answer that is answering a follow-up
        # is not a direct answer. No model call is spent on it.
        assessment = probing.failed_assessment("probing_a_probe")
        decision = probing.ProbeDecision(probe=False, declined_because="probing_a_probe")
    elif facts.budget_left <= 0:
        # Cheap pre-check: an exhausted budget must not spend extra AI calls, and the
        # entry is still recorded so the audit trail shows why the interviewer moved on.
        assessment = probing.failed_assessment("budget_exhausted")
        decision = probing.ProbeDecision(probe=False, declined_because="budget_exhausted")
    else:
        assessment = assess_answer(
            db,
            user,
            interview,
            question=last_question.content,
            answer=answer,
            section=answered_section,
            profiles=profiles,
        )
        decision = probing.decide(facts, assessment)
        if not decision.probe and legacy_followup:
            # The classifier found no trigger, but the legacy length gate will still ask a
            # follow-up because the answer was short. The answer turn must describe the
            # follow-up that is actually asked, not the declined decision — otherwise the
            # audit row and the student's "why this follow-up" chip carry an empty trigger
            # and reason (defect #1 in the B3 report).
            assessment = probing.failed_assessment("legacy_length_gate")
            decision = probing.ProbeDecision(
                probe=True,
                trigger="shallow",
                reason=probing.TRIGGER_REASONS["shallow"],
            )
            from_length_gate = True

    payload: dict[str, Any] = {
        "decision": "probe" if decision.probe else "declined",
        "trigger": decision.trigger,
        "reason": decision.reason,
        "claim": decision.claim,
        "hypothetical": decision.hypothetical,
        "declined_because": decision.declined_because,
        "dimension": dimension,
        "budget_left_before": facts.budget_left,
        "assessment": probing.as_dict(assessment),
    }
    from_length_gate = from_length_gate and decision.probe
    if from_length_gate:
        # Honest provenance: this probe came from brevity, not from the classifier.
        payload["source"] = "legacy_length_gate"
    if answer_turn is not None:
        answer_turn.assessment = payload

    if decision.probe:
        # A *decided* probe overrides the legacy length gate; that is the whole point
        # of B3. A substantive answer the engine has nothing to say about keeps the
        # legacy decision (below), so an adaptive interview never asks *fewer*
        # worthwhile follow-ups than the length gate did.
        return True, payload
    return legacy_followup, payload


def _record_probe(
    probe: dict[str, Any],
    *,
    interview: Interview,
    question: InterviewTurn,
    trigger_turn: InterviewTurn,
) -> None:
    """Persist ``interviews.followup_depth`` and ``interviews.followup_plan``.

    The follow-up plan is the engine's record of the open thread: which answer it
    investigated, on which dimension, with which trigger, which claim, and which turns
    belong to it. It survives a reconnect, so a resumed interview can see that it
    already probed this answer instead of asking again.
    """
    previous = getattr(interview, "followup_plan", None) or {}
    thread: list[str] = []
    if isinstance(previous, dict):
        thread = [str(t) for t in previous.get("thread_turn_ids") or []]
        if previous.get("trigger_turn_id") and str(previous["trigger_turn_id"]) in thread:
            # Same thread, extended.
            thread = thread[: thread.index(str(previous["trigger_turn_id"])) + 1]
    thread.extend([str(trigger_turn.id), str(question.id)])
    interview.followup_depth = max(1, len(thread) // 2)
    interview.followup_plan = probing.thread_plan(
        dimension=str(probe.get("dimension") or ""),
        decision=probing.ProbeDecision(
            probe=True,
            trigger=str(probe.get("trigger") or "technical_depth"),
            reason=str(probe.get("reason") or ""),
            claim=str(probe.get("claim") or ""),
            hypothetical=bool(probe.get("hypothetical")),
        ),
        trigger_turn_id=str(trigger_turn.id),
        thread_turn_ids=thread[-8:],
        depth=interview.followup_depth,
    )
    probe["followup_depth"] = interview.followup_depth
    # The answer turn's assessment now names the question it produced, so the audit
    # trail links decision -> probe without a second table.
    if isinstance(trigger_turn.assessment, dict):
        trigger_turn.assessment = {
            **trigger_turn.assessment,
            "question_turn_id": str(question.id),
            "probed_question": question.content[:400],
        }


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
    wants_followup = _legacy_followup_allowed(
        db, interview, answered_direct=answered_direct, word_count=word_count
    )
    adaptive = _probing_enabled()
    probe: dict[str, Any] | None = None
    if adaptive:
        wants_followup, probe = _probe_or_legacy(
            db,
            user,
            interview,
            answer=answer,
            last_question=last_question,
            answered_section=answered_section,
            answered_direct=answered_direct,
            legacy_followup=wants_followup,
            word_count=word_count,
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
            probe=probe,
        )
        interview.followups_asked += 1
        # A direct question's slot is already spent; answering the probe does not
        # spend another, so the next direct question is the next section rather
        # than a repeat of the section just probed.
        interview.current_index += 1
        if probe is not None:
            # ``_probe_or_legacy`` has already described the follow-up that was actually
            # asked — including a legacy length-gate follow-up, which it records as a
            # ``shallow`` probe with a real reason rather than the declined decision.
            #
            # A declined decision can legitimately reach here: the legacy length gate
            # asks a follow-up when the engine declined (that is the pre-B3 behaviour),
            # and a very short answer is exactly that case. The audit record is still
            # written, so the trail says *why* the follow-up was asked.
            if probe.get("decision") == "probe":
                _record_probe(probe, interview=interview, question=question, trigger_turn=turn)
            else:
                logger.debug(
                    "followup_without_probe_decision interview=%s because=%s",
                    interview.id,
                    probe.get("declined_because"),
                )
            step.probe = probe
        step.question = question
        return step

    if probe is not None:
        # The engine looked at the answer and decided silence was correct (or could
        # not assess it). Record that decision on the answer turn for the audit trail.
        step.probe = probe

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
        result = _finish_and_score(db, user, interview, rubric, client)
    except (AIOutputError, BudgetExceededError):
        interview.scoring_status = "scoring_failed"
        interview.status = InterviewStatus.COMPLETED.value
        interview.completed_at = interview.completed_at or datetime.now(UTC)
        db.commit()
        raise
    # B4: coaching runs strictly after the score is final. A failure here can never
    # turn a successful scoring into a failed one.
    _coach_questions_safely(db, user, interview, rubric)
    return result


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
    # The scored value is committed by the caller; coaching runs strictly afterwards and
    # cannot alter it (B4).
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


def _coach_questions_safely(
    db: Session, user: User, interview: Interview, rubric: RubricVersion
) -> dict[str, Any]:
    """Run the B4 per-question pass after a committed score.

    Never lets coaching affect the scored result: it is called only after the score is
    committed, it swallows every AI failure, and a failure rolls back just this pass.
    ``overall_score`` is captured and re-checked so a bug here fails loudly instead of
    quietly moving the number readiness reads.
    """
    from app.services import question_scoring

    if not question_scoring.enabled():
        return {}
    scored_before = interview.overall_score
    turns = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == interview.id)
        .order_by(InterviewTurn.idx.asc())
        .all()
    )
    try:
        summary = question_scoring.evaluate_interview(db, user, interview, rubric, turns)
        if interview.overall_score != scored_before:  # pragma: no cover - defensive
            db.rollback()
            interview.overall_score = scored_before
            logger.error(
                "coaching_pass_moved_score interview=%s before=%s after=%s",
                interview.id,
                scored_before,
                interview.overall_score,
            )
            return {"error": "coaching burst the score invariant", "scored_unchanged": False}
        db.commit()
        return summary
    except (AIOutputError, BudgetExceededError):
        db.rollback()
        return {"enabled": True, "failed": True}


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
        _coach_questions_safely(db, user, interview, rubric)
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
