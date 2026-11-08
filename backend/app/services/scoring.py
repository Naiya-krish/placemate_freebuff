"""Rubric scoring: 3 low-temperature samples, schema validation, median, version stamps.

Launch L1 additions:

* rubric anchors and reference key points are fed to the judge,
* every quoted ``evidence`` must appear verbatim in a candidate turn (a
  deterministic check - invented quotes are dropped and the criterion loses
  confidence),
* a total failure stores ``scoring_status="scoring_failed"`` instead of
  inventing a score,
* an optional second judge can cross-check a sampled share of answers.
"""

from __future__ import annotations

import logging
import re
import statistics
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AIOutputError
from app.models.compliance import RubricAnchor
from app.models.interview import Interview, InterviewScore, InterviewTurn
from app.models.resume import Resume
from app.models.rubric import RubricVersion
from app.models.user import User
from app.prompts import prompt_version
from app.schemas.ai import RubricScoreAI
from app.services.defaults import apply_track_weights, rubric_weights
from app.services.llm.client import LLMClient
from app.services.safety import fence_untrusted, normalise_for_match, sanitize_text

logger = logging.getLogger(__name__)

DEFAULT_ANCHORS: dict[str, dict[int, str]] = {
    "technical_correctness": {
        3: "Partly right, but one core mechanism is wrong (for example confusing locking with latching).",
        6: "Correct explanation of the mechanism with one gap in the trade-off.",
        9: "Precise explanation with the exact complexity, the failure mode and the mitigation.",
    },
    "project_understanding": {
        3: "Describes the feature only; cannot explain a design choice when asked.",
        6: "Explains a design choice and one constraint; metrics are vague.",
        9: "Explains the data model, the constraint, the measured outcome and what they would change.",
    },
    "problem_solving": {
        3: "Jumps to a fix with no diagnosis.",
        6: "Reasonable hypothesis, checks it once, fixes the symptom.",
        9: "Reproduces, isolates with evidence, weighs two fixes, validates and prevents recurrence.",
    },
    "communication": {
        3: "Does not answer the question asked or rambles without structure.",
        6: "Answers the question with a clear if plain structure.",
        9: "Structured answer that adapts to the interviewer's follow-up and stays concise.",
    },
    "role_fit": {
        3: "Examples unrelated to the role; unclear motivation.",
        6: "Relevant examples and an acceptable motivation.",
        9: "Connects evidence to the role's responsibilities and shows judgement about the work.",
    },
}


@dataclass
class EvidenceReport:
    checked: int = 0
    matched: int = 0
    dropped: int = 0
    low_confidence: list[str] = field(default_factory=list)

    @property
    def ratio(self) -> float:
        return round(self.matched / self.checked, 3) if self.checked else 1.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "checked": self.checked,
            "matched": self.matched,
            "dropped": self.dropped,
            "ratio": self.ratio,
            "low_confidence": list(self.low_confidence),
        }


def median_int(values: list[int]) -> int:
    if not values:
        return 0
    return int(round(statistics.median(values)))


def median_float(values: list[float]) -> float:
    if not values:
        return 0.0
    return float(statistics.median(values))


def build_transcript(turns: list[InterviewTurn]) -> str:
    lines = []
    for turn in turns:
        if turn.speaker == "candidate":
            lines.append(f"Candidate: {turn.content}")
        elif turn.speaker == "interviewer":
            lines.append(f"Interviewer: {turn.content}")
    return "\n".join(lines)


_QUOTE_NOISE = re.compile(r"[\u2018\u2019\u201c\u201d\"`]")


def _candidate_corpus(turns: list[InterviewTurn]) -> str:
    return normalise_for_match(
        _QUOTE_NOISE.sub("", " \n ".join(t.content for t in turns if t.speaker == "candidate"))
    )


def quote_is_verbatim(quote: str, corpus: str) -> bool:
    """Deterministic check: the quoted span exists in the candidate's own words.

    A model may join two adjacent phrases with an ellipsis. That is accepted only
    when every piece exists in order, so a stitched sentence that skips words
    cannot pass as a verbatim quote.
    """
    cleaned = normalise_for_match(_QUOTE_NOISE.sub("", quote or "")).rstrip(" .\u2026")
    if len(cleaned) < 8:
        return False
    if cleaned in corpus:
        return True
    parts = [part.strip() for part in re.split(r"\.{2,}|\u2026", cleaned) if part.strip()]
    if len(parts) < 2 or any(len(part) < 4 for part in parts):
        return False
    if not all(part in corpus for part in parts):
        return False
    positions = [corpus.find(part) for part in parts]
    return all(a < b for a, b in zip(positions, positions[1:], strict=False))


def anchors_block(db: Session, college_id: Any, rubric: RubricVersion) -> str:
    rows = (
        db.query(RubricAnchor)
        .filter(
            RubricAnchor.college_id == college_id,
            RubricAnchor.rubric_version == rubric.version,
        )
        .all()
    )
    lines: list[str] = []
    by_key: dict[str, list[RubricAnchor]] = {}
    for row in rows:
        by_key.setdefault(row.criterion_key, []).append(row)
    for criterion in rubric.criteria:
        key = str(criterion["key"])
        examples = sorted(by_key.get(key, []), key=lambda r: r.level)
        if examples:
            for example in examples:
                lines.append(f"- {key} @ {example.level}/10: {example.example}")
        else:
            for anchor_level, anchor_example in DEFAULT_ANCHORS.get(key, {}).items():
                lines.append(f"- {key} @ {anchor_level}/10: {anchor_example}")
    return "\n".join(lines) or "- (no anchors registered)"


def reference_points_block(interview: Interview, turns: list[InterviewTurn]) -> str:
    points: list[str] = []
    for turn in turns:
        if turn.speaker != "interviewer" or not turn.question_id:
            continue
        question = getattr(turn, "_question_row", None)
        if question is not None and getattr(question, "reference_key_points", None):
            points.extend(str(p) for p in question.reference_key_points)
        elif question is not None and getattr(question, "key_points", None):
            points.extend(str(p) for p in question.key_points)
    seen: list[str] = []
    for point in points:
        if point not in seen:
            seen.append(point)
    return "\n".join(f"- {p}" for p in seen[:20]) or "- (no reference points for this round)"


def _attach_questions(db: Session, turns: list[InterviewTurn]) -> None:
    from app.models.question import QuestionBank

    ids = [t.question_id for t in turns if t.question_id]
    if not ids:
        return
    rows = {str(q.id): q for q in db.query(QuestionBank).filter(QuestionBank.id.in_(ids)).all()}
    for turn in turns:
        if turn.question_id and str(turn.question_id) in rows:
            turn._question_row = rows[str(turn.question_id)]  # type: ignore[attr-defined]


def _check_evidence(samples: list[RubricScoreAI], corpus: str) -> tuple[dict[str, Any], list[str]]:
    report = EvidenceReport()
    per_key: dict[str, int] = {}
    for sample in samples:
        for criterion in sample.criteria:
            if not criterion.evidence:
                continue
            report.checked += 1
            if quote_is_verbatim(criterion.evidence, corpus):
                report.matched += 1
                per_key[criterion.key] = per_key.get(criterion.key, 0) + 1
            else:
                report.dropped += 1
    low_confidence = sorted(
        {c.key for s in samples for c in s.criteria if c.evidence}
        - {k for k, v in per_key.items() if v}
    )
    report.low_confidence = low_confidence
    return report.as_dict(), low_confidence


def score_interview(
    db: Session,
    user: User,
    interview: Interview,
    rubric: RubricVersion,
    turns: list[InterviewTurn],
    client: LLMClient | None = None,
) -> dict[str, Any]:
    answers = [t.content for t in turns if t.speaker == "candidate" and t.content.strip()]
    if not answers:
        raise AIOutputError("No interview answers to score yet")
    transcript = build_transcript(turns)
    resume = db.get(Resume, interview.resume_id) if interview.resume_id else None
    _attach_questions(db, turns)

    criteria = apply_track_weights(rubric.criteria, getattr(interview, "_track_weights", None))
    variables = {
        "role": interview.role,
        "language": getattr(interview, "language", "en") or "en",
        "rubric_block": "\n".join(
            f"- {c['key']} ({c['label']}, weight {c['weight']}): {c['description']}"
            for c in criteria
        ),
        "anchors_block": anchors_block(db, interview.college_id, rubric),
        "resume_block": fence_untrusted(
            "RESUME_CONTEXT", resume.raw_text if resume else "No resume", max_chars=6000
        ),
        "transcript_block": fence_untrusted("TRANSCRIPT", transcript, max_chars=18_000),
        "rubric": criteria,
        "transcript": sanitize_text(transcript, max_chars=18_000),
        "answers": answers,
        "reference_points": reference_points_block(interview, turns),
    }
    llm = client or LLMClient(db, user, feature="interview_scoring")
    samples: list[RubricScoreAI] = []
    meta_model = settings.llm_model_scoring
    errors = 0
    for _ in range(max(1, settings.scoring_samples)):
        try:
            sample, meta = llm.structured(
                "scoring",
                variables,
                RubricScoreAI,
                tier="scoring",
                temperature=settings.scoring_temperature,
                retries=settings.scoring_max_retries,
            )
            samples.append(sample)
            meta_model = meta.model
        except AIOutputError:
            errors += 1
            logger.warning("scoring_sample_discarded interview=%s", interview.id)
    if not samples:
        _mark_scoring_failed(db, interview, "every scoring sample failed validation")
        db.commit()
        raise AIOutputError("Scoring failed schema validation on every sample. Please retry.")

    weights = rubric_weights(criteria)
    by_key: dict[str, list[dict[str, Any]]] = {}
    for sample in samples:
        for criterion in sample.criteria:
            if criterion.key in weights:
                by_key.setdefault(criterion.key, []).append(criterion.model_dump())
    if not by_key:
        _mark_scoring_failed(db, interview, "scoring returned unknown criteria")
        db.commit()
        raise AIOutputError("Scoring returned criteria that do not match the rubric.")

    evidence, low_confidence = _check_evidence(samples, _candidate_corpus(turns))

    medians: list[dict[str, Any]] = []
    for rubric_criterion in criteria:
        key = str(rubric_criterion["key"])
        entries = by_key.get(key, [])
        if not entries:
            continue
        score = median_int([int(e["score"]) for e in entries])
        reference = min(entries, key=lambda e: abs(int(e["score"]) - score))
        medians.append(
            {
                "key": key,
                "label": rubric_criterion["label"],
                "weight": float(str(rubric_criterion["weight"])),
                "score": score,
                "note": reference["note"],
                "improvement": reference["improvement"],
                "evidence": reference.get("evidence", ""),
                "low_confidence": key in low_confidence,
            }
        )

    overall = round(
        sum(float(str(m["score"])) / 10 * weights[str(m["key"])] * 100 for m in medians),  # type: ignore[arg-type]
        1,
    )
    sample_overalls = [
        sum(
            int(c.score) / 10 * weights[str(c.key)] * 100
            for c in sample.criteria
            if str(c.key) in weights
        )
        for sample in samples
    ]
    spread = round(max(sample_overalls) - min(sample_overalls), 1) if sample_overalls else 0.0
    threshold = max(settings.scoring_variance_threshold, _adaptive_threshold(by_key))
    variance_flag = spread > threshold or (errors > 0 and len(samples) < settings.scoring_samples)

    # Optional independent second judge on a sampled share of interviews.
    second_judge: dict[str, Any] = {}
    if settings.second_judge_sample_rate > 0 and _sample_hit(interview.id):
        second_judge = _second_judge(db, user, variables, samples, weights)

    reference_sample = max(samples, key=lambda s: sum(1 for c in s.criteria if c.key in by_key))
    feedback = {
        "summary": reference_sample.summary,
        "strengths": reference_sample.strengths,
        "improvements": reference_sample.improvements,
        "samples_used": len(samples),
        "spread": spread,
        "needs_review": variance_flag,
        "rubric_label": rubric.label,
        "evidence_check": evidence,
        "low_confidence": low_confidence,
    }

    interview.overall_score = overall
    interview.rubric_scores = medians
    interview.feedback = feedback
    interview.variance_flag = variance_flag
    interview.needs_review = (
        variance_flag or bool(low_confidence) or bool(second_judge.get("disagrees"))
    )
    interview.prompt_version = prompt_version("scoring")
    interview.rubric_version = rubric.version
    interview.model = meta_model
    interview.scoring_status = "scored"
    if second_judge:
        interview.second_judge_score = second_judge.get("overall")

    score_row = (
        db.query(InterviewScore).filter(InterviewScore.interview_id == interview.id).one_or_none()
    )
    if score_row is None:
        score_row = InterviewScore(
            college_id=interview.college_id,
            interview_id=interview.id,
            overall=overall,
            rubric_version=rubric.version,
            prompt_version=prompt_version("scoring"),
            model=meta_model,
        )
        db.add(score_row)
    score_row.samples = [s.model_dump() for s in samples]
    score_row.medians = medians
    score_row.overall = overall
    score_row.spread = spread
    score_row.variance_flag = variance_flag
    score_row.needs_review = interview.needs_review
    score_row.rubric_version = rubric.version
    score_row.prompt_version = prompt_version("scoring")
    score_row.model = meta_model
    score_row.evidence_check = evidence
    score_row.low_confidence_criteria = low_confidence
    score_row.second_judge = second_judge
    score_row.scoring_status = "scored"
    score_row.error = ""
    db.flush()
    return {
        "overall": overall,
        "criteria": medians,
        "feedback": feedback,
        "variance_flag": variance_flag,
        "samples_used": len(samples),
        "model": meta_model,
        "rubric_version": rubric.version,
        "prompt_version": prompt_version("scoring"),
        "second_judge": second_judge,
    }


def _adaptive_threshold(by_key: dict[str, list[dict[str, Any]]]) -> float:
    """Higher tolerance where the rubric has more criteria (more chance of drift)."""
    criteria_count = len(by_key) or 1
    return 2.0 * max(0, criteria_count - 3)


def _sample_hit(seed: Any) -> bool:
    bucket = int(str(seed).replace("-", "")[:8], 16) % 1000
    return bucket < int(settings.second_judge_sample_rate * 1000)


def _second_judge(
    db: Session,
    user: User,
    variables: dict[str, Any],
    samples: list[RubricScoreAI],
    weights: dict[str, float],
) -> dict[str, Any]:
    try:
        judge = LLMClient(db, user, feature="interview_scoring_second")
        sample, meta = judge.structured(
            "scoring",
            variables,
            RubricScoreAI,
            tier="scoring",
            temperature=0.0,
            retries=1,
        )
    except AIOutputError:
        return {"status": "failed"}
    overall = round(
        sum(
            int(c.score) / 10 * weights[str(c.key)] * 100
            for c in sample.criteria
            if str(c.key) in weights
        ),
        1,
    )
    primary = median_float(
        [
            sum(int(c.score) / 10 * weights[c.key] * 100 for c in s.criteria if c.key in weights)
            for s in samples
        ]
    )
    delta = round(abs(overall - primary), 1)
    return {
        "overall": overall,
        "model": meta.model,
        "delta": delta,
        "disagrees": delta > 12,
        "criteria": [c.model_dump() for c in sample.criteria],
    }


def _mark_scoring_failed(db: Session, interview: Interview, reason: str) -> None:
    interview.scoring_status = "scoring_failed"
    row = db.query(InterviewScore).filter(InterviewScore.interview_id == interview.id).one_or_none()
    if row is None:
        row = InterviewScore(
            college_id=interview.college_id,
            interview_id=interview.id,
            overall=0.0,
            rubric_version=interview.rubric_version,
            prompt_version=prompt_version("scoring"),
            model=interview.model or "mock",
        )
        db.add(row)
    row.scoring_status = "scoring_failed"
    row.error = reason[:500]
    db.flush()
