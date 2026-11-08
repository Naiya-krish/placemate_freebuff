"""Per-user token/cost ledger and monthly budget enforcement."""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import BudgetExceededError
from app.models.usage import UsageEvent
from app.models.user import User
from app.schemas.dashboard import UsageSummary

# USD per 1M tokens (input, output). Unknown models use a conservative default.
PRICING: dict[str, tuple[float, float]] = {
    "mock": (0.0, 0.0),
    "gemini-2.0-flash-001": (0.10, 0.40),
    "gemini-2.0-flash": (0.10, 0.40),
    "gemini-1.5-flash": (0.075, 0.30),
    "gemini-2.5-pro": (1.25, 10.00),
    "gemini-1.5-pro": (1.25, 5.00),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
}


def current_month(now: datetime | None = None) -> str:
    return (now or datetime.now(UTC)).strftime("%Y-%m")


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    if model.startswith("mock"):
        return 0.0
    rate = next((v for k, v in PRICING.items() if model.startswith(k)), (0.50, 1.50))
    return round((input_tokens / 1_000_000) * rate[0] + (output_tokens / 1_000_000) * rate[1], 6)


def monthly_spend(db: Session, user_id: object, month: str | None = None) -> float:
    month = month or current_month()
    total = (
        db.query(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0))
        .filter(UsageEvent.user_id == user_id, UsageEvent.month == month)
        .scalar()
    )
    return float(total or 0.0)


def daily_spend(db: Session, college_id: object | None = None) -> float:
    """Total spend since UTC midnight (optionally for one college).

    This is the application-level hard cap. Google budget alerts only notify;
    they do not stop spending, so the API itself refuses to call the model once
    the cap is hit.
    """
    midnight = datetime.combine(date.today(), time.min, tzinfo=UTC)
    query = db.query(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0)).filter(
        UsageEvent.created_at >= midnight
    )
    if college_id is not None:
        query = query.filter(UsageEvent.college_id == college_id)
    return float(query.scalar() or 0.0)


def assert_daily_cap(db: Session, user: User) -> None:
    if settings.daily_spend_cap_usd <= 0:
        return
    if daily_spend(db) >= settings.daily_spend_cap_usd:
        raise BudgetExceededError(
            "PlaceMate has paused AI calls for today (the daily safety cap was reached). "
            "Your data is safe and the limit resets at midnight UTC."
        )


def college_monthly_spend(db: Session, college_id: object, month: str | None = None) -> float:
    month = month or current_month()
    total = (
        db.query(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0))
        .filter(UsageEvent.college_id == college_id, UsageEvent.month == month)
        .scalar()
    )
    return float(total or 0.0)


def assert_budget(db: Session, user: User) -> None:
    spent = monthly_spend(db, user.id)
    if spent >= settings.per_user_monthly_budget:
        raise BudgetExceededError(
            f"Monthly AI budget of ${settings.per_user_monthly_budget:.2f} is exhausted. "
            "It resets on the 1st of next month."
        )
    college_spent = college_monthly_spend(db, user.college_id)
    if (
        settings.per_college_monthly_budget > 0
        and college_spent >= settings.per_college_monthly_budget
    ):
        raise BudgetExceededError(
            "Your college's monthly AI allowance has been used up. "
            "Please ask your placement cell to top it up."
        )


def record_usage(
    db: Session,
    user: User,
    *,
    feature: str,
    result: Any,
    prompt_version: str | None = None,
) -> UsageEvent:
    label = feature if not prompt_version else f"{feature}@{prompt_version}"
    event = UsageEvent(
        college_id=user.college_id,
        user_id=user.id,
        feature=label[:40],
        model=result.model,
        provider=getattr(result, "provider", "mock") or "mock",
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        cost_usd=estimate_cost(result.model, result.input_tokens, result.output_tokens),
        month=current_month(),
    )
    db.add(event)
    db.flush()
    return event


def usage_summary(db: Session, user: User) -> UsageSummary:
    month = current_month()
    rows = (
        db.query(UsageEvent).filter(UsageEvent.user_id == user.id, UsageEvent.month == month).all()
    )
    cost = sum(r.cost_usd for r in rows)
    tokens = sum(r.input_tokens + r.output_tokens for r in rows)
    budget = settings.per_user_monthly_budget
    return UsageSummary(
        month=month,
        tokens=tokens,
        cost_usd=round(cost, 4),
        budget_usd=budget,
        remaining_usd=round(max(0.0, budget - cost), 4),
        percent_used=min(100, int((cost / budget) * 100)) if budget else 0,
    )
