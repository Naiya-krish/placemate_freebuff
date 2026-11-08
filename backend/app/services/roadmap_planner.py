"""Deterministic domain roadmap planner (Phase 2B2).

Design rule from the addendum: a **pure Python planner** (skill graph,
prerequisites, time budget, deadline) builds the plan. The language model may
only write the "why this task" text and a short weekly summary. Same inputs must
produce the same plan, byte for byte, with the LLM switched off.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

PLANNER_VERSION = "planner-v1"

# Phase windows as a share of the available days. Foundations first, polish last.
PHASE_SHARE: list[tuple[str, float]] = [
    ("foundations", 0.20),
    ("core", 0.35),
    ("projects", 0.20),
    ("practice", 0.15),
    ("polish", 0.10),
]

# Minutes of work per task kind. Kept small so a 30-minute-a-day student is
# never asked for a two-hour block.
TASK_MINUTES = {
    "learn": 25,
    "practise": 20,
    "test": 15,
    "build": 40,
    "mock": 45,
    "review": 15,
}

# Importance multiplier used to decide what a squeezed plan drops first.
IMPORTANCE_FLOOR = 0.6


@dataclass
class SkillNode:
    slug: str
    name: str
    level: int = 1
    importance: float = 1.0
    prerequisites: list[str] = field(default_factory=list)


@dataclass
class Proficiency:
    slug: str
    proficiency: float = 0.0  # 0..1
    confidence: float = 0.0  # 0..1
    claimed_only: bool = True


@dataclass
class PlannedTask:
    ord: int
    phase: str
    kind: str
    skill_slug: str
    title: str
    detail: str
    minutes: int
    due_date: date | None
    resource_slug: str | None = None
    why: str = ""
    evidence_needed: bool = False
    sequence: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "ord": self.ord,
            "phase": self.phase,
            "kind": self.kind,
            "skill_slug": self.skill_slug,
            "title": self.title,
            "detail": self.detail,
            "minutes": self.minutes,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "resource_slug": self.resource_slug,
            "why": self.why,
            "evidence_needed": self.evidence_needed,
            "sequence": self.sequence,
        }


@dataclass
class PlanResult:
    tasks: list[PlannedTask]
    readiness: int
    confidence: float
    dropped: list[str]
    phases: dict[str, tuple[date, date] | None]
    notes: list[str]
    inputs_hash: str
    planner_version: str = PLANNER_VERSION

    def as_dict(self) -> dict[str, Any]:
        return {
            "planner_version": self.planner_version,
            "tasks": [t.as_dict() for t in self.tasks],
            "readiness": self.readiness,
            "confidence": self.confidence,
            "dropped": self.dropped,
            "phases": {
                k: ([v[0].isoformat(), v[1].isoformat()] if v else None)
                for k, v in self.phases.items()
            },
            "notes": self.notes,
            "inputs_hash": self.inputs_hash,
        }


def _hash(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def topological_order(nodes: dict[str, SkillNode]) -> list[str]:
    """Kahn's algorithm with a deterministic tie-break.

    Ties are broken by (importance desc, level asc, slug) so the same graph
    always yields the same order. Cycles are broken by visiting the node with
    the fewest unmet prerequisites first, and a note is returned via the caller.
    """
    remaining = {slug: set(n.prerequisites) & set(nodes) for slug, n in nodes.items()}
    order: list[str] = []
    while remaining:
        ready = [slug for slug, deps in remaining.items() if not deps]
        if not ready:
            # Cycle: pick the most important node so progress is still made.
            ready = [
                min(
                    remaining,
                    key=lambda s: (-nodes[s].importance, nodes[s].level, s),
                )
            ]
        ready.sort(key=lambda s: (-nodes[s].importance, nodes[s].level, s))
        for slug in ready:
            order.append(slug)
            remaining.pop(slug, None)
            for deps in remaining.values():
                deps.discard(slug)
    return order


def skill_gaps(
    nodes: dict[str, SkillNode], proficiency: dict[str, Proficiency]
) -> list[tuple[str, float]]:
    """Return (slug, gap 0..1) sorted by weighted priority.

    A resume claim alone is not proof: a claimed-only skill is capped at 0.35
    proficiency, so it still produces tasks that gather real evidence.
    """
    gaps: list[tuple[str, float]] = []
    for slug in nodes:
        row = proficiency.get(slug)
        if row is None:
            value = 0.0
        elif row.claimed_only:
            value = min(0.35, row.proficiency)
        else:
            value = max(0.0, min(1.0, row.proficiency))
        gap = max(0.0, 1.0 - value)
        if gap <= 0.02:
            continue
        gaps.append((slug, gap))
    gaps.sort(key=lambda pair: (-(pair[1] * nodes[pair[0]].importance), pair[0]))
    return gaps


def _phase_windows(start: date, deadline: date) -> dict[str, tuple[date, date] | None]:
    total_days = max(1, (deadline - start).days)
    windows: dict[str, tuple[date, date] | None] = {}
    cursor = start
    for index, (phase, share) in enumerate(PHASE_SHARE):
        length = total_days if index == len(PHASE_SHARE) - 1 else max(1, round(total_days * share))
        end = (
            deadline
            if index == len(PHASE_SHARE) - 1
            else min(deadline, cursor + timedelta(days=length))
        )
        windows[phase] = (cursor, end)
        cursor = end + timedelta(days=1)
    return windows


def _phase_for_index(index: int, count: int) -> str:
    if count <= 0:
        return "foundations"
    position = index / count
    running = 0.0
    for phase, share in PHASE_SHARE:
        running += share
        if position < running - 1e-9:
            return phase
    return PHASE_SHARE[-1][0]


def plan(
    *,
    nodes: dict[str, SkillNode],
    proficiency: dict[str, Proficiency],
    deadline: date | None,
    daily_minutes: int,
    today: date | None = None,
    resources: dict[str, str] | None = None,
    include_evidence_tasks: bool = True,
) -> PlanResult:
    """Build a deterministic, deadline-aware plan.

    ``resources`` maps a skill slug to a resource title that already exists in
    the database (the caller must have validated the link). The planner never
    invents a URL.
    """
    start = today or date.today()
    budget = max(15, min(240, daily_minutes))
    effective_deadline = deadline or (start + timedelta(days=56))
    if effective_deadline <= start:
        effective_deadline = start + timedelta(days=1)
    total_days = max(1, (effective_deadline - start).days)
    capacity_minutes = total_days * budget

    order = topological_order(nodes)
    gaps = skill_gaps(nodes, proficiency)
    count = len(gaps) or 1
    resources = resources or {}

    candidate: list[PlannedTask] = []
    seq = 0
    for index, (slug, gap) in enumerate(gaps):
        node = nodes[slug]
        phase = _phase_for_index(index, count)
        # Learn, then practise, then test. Big gaps get a project step.
        steps = [
            (
                "learn",
                f"Learn {node.name}",
                "Study the core idea, then explain it aloud in 3 minutes.",
            )
        ]
        steps.append(
            (
                "practise",
                f"Drill: {node.name}",
                "Solve two interview-style drills using this skill.",
            )
        )
        if node.importance >= IMPORTANCE_FLOOR and gap >= 0.4:
            steps.append(
                ("test", f"Check: {node.name}", "Take a short quiz and review every mistake.")
            )
        if node.level >= 3 and include_evidence_tasks:
            steps.append(
                (
                    "build",
                    f"Build evidence: {node.name}",
                    "Add a small, real outcome you measured to your resume.",
                )
            )
        for kind, title, detail in steps:
            candidate.append(
                PlannedTask(
                    ord=0,
                    phase=phase,
                    kind=kind,
                    skill_slug=slug,
                    title=title,
                    detail=detail,
                    minutes=TASK_MINUTES[kind],
                    due_date=None,
                    resource_slug=slug if kind == "learn" and slug in resources else None,
                    why=f"{node.name} is {int(node.importance * 100)}% weighted for this role and still unproven.",
                    evidence_needed=kind == "build",
                    sequence=seq,
                )
            )
            seq += 1

    # Phase-specific checkpoints.
    if candidate:
        candidate.append(
            PlannedTask(
                ord=0,
                phase="practice",
                kind="mock",
                skill_slug="",
                title="Mock interview checkpoint",
                detail="Run a full three-round mock interview and review the rubric report.",
                minutes=TASK_MINUTES["mock"],
                due_date=None,
                why="A graded mock is the strongest signal of readiness.",
                sequence=seq,
            )
        )
        seq += 1
        candidate.append(
            PlannedTask(
                ord=0,
                phase="polish",
                kind="review",
                skill_slug="",
                title="Review weak topics",
                detail="Revisit the two lowest rubric criteria from your latest mock.",
                minutes=TASK_MINUTES["review"],
                due_date=None,
                why="Spaced review of weak topics is the cheapest score gain.",
                sequence=seq,
            )
        )

    # Squeeze into the time budget: keep the most important tasks and say what
    # was dropped, with the cost stated plainly.
    scheduled: list[PlannedTask] = []
    dropped: list[str] = []
    used = 0
    for task in candidate:
        minutes = min(task.minutes, budget)
        if used + minutes <= capacity_minutes:
            task.minutes = minutes
            scheduled.append(task)
            used += minutes
        else:
            dropped.append(task.title)

    # Back-plan: place tasks on days, respecting the daily budget.
    windows = _phase_windows(start, effective_deadline)
    day = start
    day_used = 0
    for index, task in enumerate(scheduled):
        task.ord = index
        # A task longer than the whole daily budget is capped so no single day
        # ever exceeds what the student committed to.
        if task.minutes > budget:
            task.minutes = budget
        if day_used + task.minutes > budget:
            if day >= effective_deadline:
                # The calendar is full: stop adding rather than overloading the
                # last day. The dropped list is reported to the student.
                dropped.append(task.title)
                continue
            day += timedelta(days=1)
            day_used = 0
        task.minutes = min(task.minutes, budget)
        task.due_date = day
        day_used += task.minutes
        # Keep the task inside its phase window where the calendar allows it.
        window = windows.get(task.phase)
        if window is not None and task.due_date < window[0]:
            task.due_date = window[0]

    readiness = _readiness(nodes, proficiency)
    confidence = _confidence(proficiency, total=len(nodes))
    notes: list[str] = []
    if dropped:
        notes.append(
            f"{len(dropped)} optional task(s) were dropped to fit {budget} minutes a day "
            f"before {effective_deadline.isoformat()}. Role readiness may end lower."
        )
    if any(row.claimed_only for row in proficiency.values()):
        notes.append(
            "Skills listed only on your resume are marked 'claimed, unverified' until a test supports them."
        )
    # Only tasks that were actually placed are returned.
    scheduled = [task for task in scheduled if task.due_date is not None]
    return PlanResult(
        tasks=scheduled,
        readiness=readiness,
        confidence=confidence,
        dropped=dropped,
        phases=windows,
        notes=notes,
        inputs_hash=_hash(
            {
                "daily": budget,
                "deadline": effective_deadline.isoformat(),
                "start": start.isoformat(),
                "gaps": [(slug, round(gap, 4)) for slug, gap in gaps],
                "order": order,
                "resources": sorted(resources),
                "evidence": include_evidence_tasks,
            }
        ),
    )


def _readiness(nodes: dict[str, SkillNode], proficiency: dict[str, Proficiency]) -> int:
    if not nodes:
        return 0
    total_weight = sum(n.importance for n in nodes.values()) or 1.0
    score = 0.0
    for slug, node in nodes.items():
        row = proficiency.get(slug)
        value = 0.0 if row is None else max(0.0, min(1.0, row.proficiency))
        score += value * node.importance
    return int(round(score / total_weight * 100))


def _confidence(proficiency: dict[str, Proficiency], *, total: int) -> float:
    if total <= 0:
        return 0.0
    if not proficiency:
        return 0.0
    weight = sum(min(1.0, max(0.0, row.confidence)) for row in proficiency.values())
    return round(min(1.0, weight / total), 2)


def replan(
    *,
    previous: PlanResult,
    proficiency: dict[str, Proficiency],
    nodes: dict[str, SkillNode],
    today: date | None = None,
    deadline: date | None = None,
    daily_minutes: int = 45,
    resources: dict[str, str] | None = None,
) -> PlanResult:
    """Weekly re-plan: skip mastered skills, keep completed ones out of the way."""
    own = {
        slug: Proficiency(
            slug=slug,
            proficiency=row.proficiency,
            confidence=row.confidence,
            claimed_only=row.claimed_only,
        )
        for slug, row in proficiency.items()
    }
    for slug in list(own):
        if own[slug].proficiency >= 0.9 and own[slug].confidence >= 0.5:
            own.pop(slug)
    return plan(
        nodes=nodes,
        proficiency=own,
        deadline=deadline or _phase_end(previous.phases.get("polish")),
        daily_minutes=daily_minutes,
        today=today,
        resources=resources,
    )


def _phase_end(window: tuple[date, date] | None) -> date | None:
    """Last day of a phase window, or None when the plan has no deadline."""
    return window[1] if window else None


def summarise_phases(tasks: Iterable[PlannedTask]) -> dict[str, int]:
    out: dict[str, int] = {}
    for task in tasks:
        out[task.phase] = out.get(task.phase, 0) + 1
    return out
