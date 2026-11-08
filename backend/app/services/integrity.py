"""Interview and assessment integrity signals (launch L2, shared with 2F2).

Hard rules:

* METADATA ONLY. We store counts, durations and lengths. We never store
  clipboard contents, keystrokes, webcam frames or screen captures, and there
  is no code path that could.
* Flags NEVER change a score. They label confidence, route to a human review
  queue and (optionally) exclude low-confidence sessions from calibration and
  cohort aggregates.
* An accommodation setting disables the chosen signals for assistive
  technology or connectivity problems.
* Mobile gets a higher tolerance because tab switches are normal there.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.assessment import IntegrityFlag, IntegritySignal
from app.models.enums import IntegrityLevel
from app.models.interview import Interview
from app.models.user import User

ALLOWED_SIGNALS = {
    "tab_hidden",
    "paste",
    "drop",
    "typing_ratio",
    "time_to_first_key",
    "composing_time",
    "fullscreen_exit",
    "fast_answer",
    "large_insert",
    "session_change",
}

# Signals we accept from the browser. Anything else is dropped, so a hostile
# client cannot smuggle clipboard text in as a "signal".
CLIENT_SIGNALS = {
    "tab_hidden",
    "paste",
    "drop",
    "typing_ratio",
    "time_to_first_key",
    "composing_time",
}


@dataclass
class SignalBatch:
    tab_hidden_count: int = 0
    tab_hidden_seconds: int = 0
    paste_count: int = 0
    paste_chars: int = 0
    drop_count: int = 0
    chars_typed: int = 0
    final_length: int = 0
    time_to_first_key: int = 0
    composing_seconds: int = 0
    fullscreen_exit: int = 0
    is_mobile: bool = False
    raw_types: list[str] = field(default_factory=list)

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> SignalBatch:
        def num(key: str) -> int:
            try:
                return max(0, int(payload.get(key, 0) or 0))
            except (TypeError, ValueError):
                return 0

        types = [str(t) for t in payload.get("types", []) if str(t) in CLIENT_SIGNALS]
        return cls(
            tab_hidden_count=num("tab_hidden_count"),
            tab_hidden_seconds=num("tab_hidden_seconds"),
            paste_count=num("paste_count"),
            paste_chars=num("paste_chars"),
            drop_count=num("drop_count"),
            chars_typed=num("chars_typed"),
            final_length=num("final_length"),
            time_to_first_key=num("time_to_first_key"),
            composing_seconds=num("composing_seconds"),
            fullscreen_exit=num("fullscreen_exit"),
            is_mobile=bool(payload.get("is_mobile", False)),
            raw_types=types,
        )


def accommodations(user: User) -> set[str]:
    raw = (user.integrity_accommodations or "").strip()
    return {part.strip() for part in raw.split(",") if part.strip() in ALLOWED_SIGNALS}


def record_signals(
    db: Session,
    *,
    subject_kind: str,
    subject_id: uuid.UUID,
    user: User,
    batch: SignalBatch,
    turn_id: uuid.UUID | None = None,
    question_id: uuid.UUID | None = None,
) -> list[IntegritySignal]:
    disabled = accommodations(user)
    rows: list[IntegritySignal] = []
    plan = [
        ("tab_hidden", batch.tab_hidden_count, batch.tab_hidden_seconds, 0),
        ("paste", batch.paste_count, 0, batch.paste_chars),
        ("drop", batch.drop_count, 0, 0),
        ("time_to_first_key", 1 if batch.time_to_first_key else 0, batch.time_to_first_key, 0),
        ("composing_time", 1 if batch.composing_seconds else 0, batch.composing_seconds, 0),
        ("fullscreen_exit", batch.fullscreen_exit, 0, 0),
    ]
    for signal, count, seconds, chars in plan:
        if signal in disabled or count <= 0:
            continue
        row = IntegritySignal(
            college_id=user.college_id,
            subject_kind=subject_kind,
            subject_id=subject_id,
            user_id=user.id,
            turn_id=turn_id,
            question_id=question_id,
            signal_type=signal,
            count=count,
            seconds=seconds,
            chars=chars,
            detail={"mobile": batch.is_mobile},
        )
        db.add(row)
        rows.append(row)
    if batch.final_length > 40 and batch.chars_typed > 0:
        ratio = batch.chars_typed / max(1, batch.final_length)
        if ratio < 0.35 and "typing_ratio" not in disabled:
            db.add(
                IntegritySignal(
                    college_id=user.college_id,
                    subject_kind=subject_kind,
                    subject_id=subject_id,
                    user_id=user.id,
                    turn_id=turn_id,
                    signal_type="typing_ratio",
                    count=1,
                    chars=batch.final_length - batch.chars_typed,
                    detail={"ratio": round(ratio, 3)},
                )
            )
    db.flush()
    return rows


def evaluate(db: Session, *, subject_kind: str, subject_id: uuid.UUID) -> dict[str, Any]:
    """Turn recorded signals into a level and a reason list.

    Pure arithmetic on metadata. It never touches a score.
    """
    rows = (
        db.query(IntegritySignal)
        .filter(
            IntegritySignal.subject_kind == subject_kind,
            IntegritySignal.subject_id == subject_id,
        )
        .all()
    )
    totals: dict[str, int] = {}
    seconds: dict[str, int] = {}
    mobile = any(bool((row.detail or {}).get("mobile")) for row in rows)
    for row in rows:
        totals[row.signal_type] = totals.get(row.signal_type, 0) + row.count
        seconds[row.signal_type] = seconds.get(row.signal_type, 0) + row.seconds
    tolerance = 2.0 if mobile else 1.0
    reasons: list[str] = []
    level = IntegrityLevel.CLEAN.value

    def bump(new_level: str) -> None:
        nonlocal level
        order = {
            IntegrityLevel.CLEAN.value: 0,
            IntegrityLevel.REVIEW.value: 1,
            IntegrityLevel.LOW_CONFIDENCE.value: 2,
        }
        if order[new_level] > order[level]:
            level = new_level

    if totals.get("tab_hidden", 0) > max(2, int(settings.integrity_max_tab_hidden * tolerance)):
        reasons.append("tab_hidden")
        bump(IntegrityLevel.REVIEW.value)
    if seconds.get("tab_hidden", 0) > int(90 * tolerance):
        reasons.append("long_tab_hidden")
        bump(IntegrityLevel.REVIEW.value)
    if totals.get("paste", 0) >= 1:
        reasons.append("paste")
        bump(IntegrityLevel.REVIEW.value)
    if totals.get("typing_ratio", 0) >= 1:
        reasons.append("large_paste_ratio")
        bump(IntegrityLevel.REVIEW.value)
    if totals.get("drop", 0) >= 2:
        reasons.append("drop")
    if reasons.count("paste") and totals.get("paste", 0) >= 3:
        bump(IntegrityLevel.LOW_CONFIDENCE.value)
    if totals.get("fullscreen_exit", 0) >= 2:
        reasons.append("fullscreen_exit")
    summary = {
        "counts": totals,
        "seconds": seconds,
        "mobile": mobile,
        "accommodations": bool(accommodations_for(db, subject_id)),
    }
    return {"level": level, "reasons": sorted(set(reasons)), "summary": summary}


def accommodations_for(db: Session, subject_id: uuid.UUID) -> str:
    """Best-effort lookup of the student's accommodations for the summary."""
    row = db.query(IntegritySignal.user_id).filter(IntegritySignal.subject_id == subject_id).first()
    if not row:
        return ""
    user = db.get(User, row[0])
    return user.integrity_accommodations if user else ""


def attach_to_interview(
    db: Session, interview: Interview, evaluation: dict[str, Any]
) -> IntegrityFlag | None:
    interview.integrity_level = evaluation["level"]
    interview.integrity_flags = [
        {"reason": reason, "level": evaluation["level"]} for reason in evaluation["reasons"]
    ]
    if evaluation["level"] == IntegrityLevel.CLEAN.value:
        return None
    flag = (
        db.query(IntegrityFlag)
        .filter(
            IntegrityFlag.subject_kind == "interview",
            IntegrityFlag.subject_id == interview.id,
        )
        .one_or_none()
    )
    if flag is None:
        flag = IntegrityFlag(
            college_id=interview.college_id,
            subject_kind="interview",
            subject_id=interview.id,
            user_id=interview.user_id,
        )
        db.add(flag)
    flag.level = evaluation["level"]
    flag.reasons = evaluation["reasons"]
    flag.summary = evaluation["summary"]
    db.flush()
    return flag


def is_low_confidence(level: str | None) -> bool:
    return level == IntegrityLevel.LOW_CONFIDENCE.value


def message_for_student(level: str, reasons: list[str]) -> str:
    """Neutral, non-accusatory copy shown in the UI and the report."""
    if level == IntegrityLevel.CLEAN.value:
        return "No integrity signals were recorded for this session."
    joined = ", ".join(sorted(set(reasons))) if reasons else "some signals"
    return (
        f"Some activity was noted ({joined}). This is metadata only and does not change your "
        "score. If you switched tabs for a genuine reason (for example an assistive tool or a "
        "dropped connection), you can explain it and a reviewer will look before anything is "
        "used for guidance."
    )
