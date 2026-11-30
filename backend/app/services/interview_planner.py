"""Deterministic interview planner (slice B1).

Before questions are generated, the interview is planned: an ordered list of
**sections**, each naming the round, the technical dimension it assesses, the
depth it targets, how many questions it asks and how many follow-up probes it
may spend. The plan is persisted on ``interviews.plan`` and question generation
reads the current section instead of a flat round-to-topic map.

Why the planner is code, not a model call: dimension coverage has to be testable
and stable, and a plan the LLM invents could silently stop covering a dimension.
Model calls still decide *what* the question is; they never decide *whether*
architecture, debugging or scalability is examined at all.

Dimensions mirror ``AGENTS.md`` section 15 (the technical interview
requirements) plus the project-evidence areas.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.models.enums import Round

# --- dimensions ------------------------------------------------------------

DIMENSIONS: dict[str, str] = {
    "project_architecture": "Project problem, architecture and technology choices",
    "project_data": "Database, API and data-flow design inside a project",
    "project_reliability": "Security, error handling, testing and deployment of a project",
    "project_limits": "Performance, limitations, trade-offs and future improvements",
    "conceptual": "Core conceptual understanding of the stated technologies",
    "tradeoffs": "Technology selection and engineering trade-offs",
    "database_design": "Schema, indexing, transactions and data modelling",
    "api_design": "API contracts, idempotency, pagination and versioning",
    "security": "Authentication, authorisation, input handling and secrets",
    "debugging": "Diagnosing a symptom to its root cause",
    "performance": "Profiling, caching and latency budgets",
    "scalability": "Scaling reads/writes, queues, partitioning and back-pressure",
    "system_design": "System design fundamentals and real-world scenarios",
    "practical_implementation": "Practical implementation detail of real code",
    "hr_behavioural": "Behavioural competency (situational, STAR evidence)",
}

DEPTH_LEVELS: tuple[str, ...] = ("easy", "medium", "hard")

# --- interview focuses -----------------------------------------------------

FOCUS_LABELS: dict[str, str] = {
    "mixed": "Mixed interview",
    "project": "Project deep-dive",
    "technical": "Technical depth",
    "system_design": "System design",
}

DEFAULT_FOCUS = "mixed"

# --- section contracts -----------------------------------------------------
# Each entry: (round, dimension, depth, question_slots, probe_budget)


@dataclass(frozen=True)
class SectionSpec:
    round: str
    dimension: str
    depth: str
    question_slots: int
    probe_budget: int
    #: B5 - the behavioural competency this HR section examines (empty for technical
    #: sections). Carried into the plan so coverage is a property of the plan document.
    competency: str = ""


# HR depth (B5). The old plan gave HR one section with two generic slots drawn from a flat
# question list, so both slots could land on the same theme. Each slot now names a
# *different* competency, which is what makes "an HR round covers >= 3 competencies"
# checkable. Chosen by what a campus placement round actually probes first.
_HR_COMPETENCIES_MIXED: tuple[str, ...] = ("ownership", "teamwork", "learning")
_HR_COMPETENCIES_SHORT: tuple[str, ...] = ("ownership", "teamwork")
_HR_COMPETENCIES_DEEP: tuple[str, ...] = ("ownership", "teamwork", "learning", "prioritisation")


def _hr(
    competencies: tuple[str, ...], depth: str, probe_budget: int = 1
) -> tuple[SectionSpec, ...]:
    return tuple(
        SectionSpec(Round.HR.value, "hr_behavioural", depth, 1, probe_budget, competency)
        for competency in competencies
    )


_MIXED: tuple[SectionSpec, ...] = (
    SectionSpec(Round.PROJECT.value, "project_architecture", "medium", 1, 1),
    SectionSpec(Round.PROJECT.value, "project_data", "medium", 1, 1),
    SectionSpec(Round.PROJECT.value, "project_reliability", "hard", 1, 1),
    SectionSpec(Round.TECHNICAL.value, "conceptual", "medium", 1, 1),
    SectionSpec(Round.TECHNICAL.value, "tradeoffs", "medium", 1, 1),
    SectionSpec(Round.TECHNICAL.value, "debugging", "hard", 1, 1),
    *_hr(_HR_COMPETENCIES_MIXED, "medium"),
)

# A project focus keeps the full project arc and one technical section, so the
# interview still tests engineering reasoning rather than storytelling alone.
_PROJECT: tuple[SectionSpec, ...] = (
    SectionSpec(Round.PROJECT.value, "project_architecture", "medium", 1, 1),
    SectionSpec(Round.PROJECT.value, "project_data", "medium", 1, 1),
    SectionSpec(Round.PROJECT.value, "project_reliability", "hard", 1, 1),
    SectionSpec(Round.PROJECT.value, "project_limits", "hard", 1, 1),
    SectionSpec(Round.TECHNICAL.value, "conceptual", "medium", 1, 1),
    *_hr(_HR_COMPETENCIES_SHORT, "medium"),
)

# A technical focus moves depth into the engineering dimensions.
_TECHNICAL: tuple[SectionSpec, ...] = (
    SectionSpec(Round.PROJECT.value, "project_architecture", "medium", 1, 0),
    SectionSpec(Round.TECHNICAL.value, "conceptual", "medium", 1, 1),
    SectionSpec(Round.TECHNICAL.value, "tradeoffs", "hard", 1, 1),
    SectionSpec(Round.TECHNICAL.value, "database_design", "medium", 1, 1),
    SectionSpec(Round.TECHNICAL.value, "api_design", "medium", 1, 1),
    SectionSpec(Round.TECHNICAL.value, "security", "hard", 1, 1),
    SectionSpec(Round.TECHNICAL.value, "debugging", "hard", 1, 0),
    *_hr(_HR_COMPETENCIES_SHORT, "easy"),
)

# System design: performance, scalability and a full design scenario.
_SYSTEM_DESIGN: tuple[SectionSpec, ...] = (
    SectionSpec(Round.PROJECT.value, "project_architecture", "medium", 1, 0),
    SectionSpec(Round.TECHNICAL.value, "conceptual", "medium", 1, 0),
    SectionSpec(Round.TECHNICAL.value, "performance", "medium", 1, 1),
    SectionSpec(Round.TECHNICAL.value, "scalability", "hard", 1, 1),
    SectionSpec(Round.TECHNICAL.value, "system_design", "hard", 1, 1),
    SectionSpec(Round.TECHNICAL.value, "database_design", "hard", 1, 1),
    *_hr(_HR_COMPETENCIES_SHORT, "easy"),
)

FOCUS_SECTIONS: dict[str, tuple[SectionSpec, ...]] = {
    "mixed": _MIXED,
    "project": _PROJECT,
    "technical": _TECHNICAL,
    "system_design": _SYSTEM_DESIGN,
}

PLAN_VERSION = "b1.3"

# Minimum number of distinct dimensions a SWE-class plan must cover. This is the
# acceptance criterion of slice B1, asserted by the test suite.
MIN_DIMENSIONS = 4


@dataclass
class Section:
    round: str
    dimension: str
    depth: str
    question_slots: int
    probe_budget: int
    goal: str = field(default="")
    competency: str = ""


def _section(spec: SectionSpec) -> Section:
    return Section(
        round=spec.round,
        dimension=spec.dimension,
        depth=spec.depth,
        question_slots=spec.question_slots,
        probe_budget=spec.probe_budget,
        goal=_goal(spec),
        competency=spec.competency,
    )


def _goal(spec: SectionSpec) -> str:
    """Section goal; an HR slot names its competency so the plan is self-describing."""
    if spec.competency:
        from app.services.competencies import COMPETENCY_BY_KEY

        entry = COMPETENCY_BY_KEY.get(spec.competency)
        if entry:
            return f"{entry.label} - {entry.goal}"
    return DIMENSIONS.get(spec.dimension, spec.dimension)


def normalise_focus(focus: str | None) -> str:
    value = (focus or DEFAULT_FOCUS).strip().lower()
    return value if value in FOCUS_SECTIONS else DEFAULT_FOCUS


def build_plan(
    *,
    focus: str | None = DEFAULT_FOCUS,
    role: str = "swe",
    has_projects: bool = True,
    rounds: list[str] | None = None,
    hr_depth: bool = True,
) -> dict[str, Any]:
    """Return the persisted plan document for one interview.

    Deterministic: the same inputs always produce the same plan, which is what
    makes coverage testable and makes a resumed interview consistent.

    ``hr_depth=False`` collapses the HR sections back to the pre-B5 shape (one
    ``hr_behavioural`` section, two generic slots) so ``HR_DEPTH_ENABLED`` off is
    byte-identical to B4's plans apart from ``version``.
    """
    chosen = normalise_focus(focus)
    specs = FOCUS_SECTIONS[chosen]
    if not hr_depth:
        specs = _collapse_hr(specs)

    if not has_projects:
        specs = tuple(s for s in specs if not s.dimension.startswith("project_"))
    if rounds:
        allowed = {str(r) for r in rounds}
        specs = tuple(s for s in specs if s.round in allowed)
    if not specs:
        specs = FOCUS_SECTIONS[DEFAULT_FOCUS]

    sections = [_section(spec) for spec in specs]
    opening_round = sections[0].round if sections else Round.PROJECT.value
    return {
        "version": PLAN_VERSION,
        "focus": chosen,
        "focus_label": FOCUS_LABELS[chosen],
        "role": role,
        "opening_round": opening_round,
        "rounds": _round_order(sections),
        "dimensions": _unique([section.dimension for section in sections]),
        "sections": [
            {
                "index": index,
                "round": section.round,
                "dimension": section.dimension,
                "depth": section.depth,
                "question_slots": section.question_slots,
                "probe_budget": section.probe_budget,
                "goal": section.goal,
                "competency": section.competency,
            }
            for index, section in enumerate(sections)
        ],
    }


def _collapse_hr(specs: tuple[SectionSpec, ...]) -> tuple[SectionSpec, ...]:
    """Pre-B5 HR shape: one plain ``hr_behavioural`` section, slots summed.

    Used only when ``HR_DEPTH_ENABLED`` is off, so the flag's off-state keeps the exact
    section list B4 produced.
    """
    hr = [s for s in specs if s.round == Round.HR.value]
    if not hr:
        return specs
    collapsed = SectionSpec(
        Round.HR.value,
        "hr_behavioural",
        hr[0].depth,
        sum(s.question_slots for s in hr),
        max(s.probe_budget for s in hr),
    )
    out: list[SectionSpec] = []
    inserted = False
    for spec in specs:
        if spec.round != Round.HR.value:
            out.append(spec)
        elif not inserted:
            out.append(collapsed)
            inserted = True
    return tuple(out)


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            ordered.append(value)
    return ordered


def _round_order(sections: list[Section]) -> list[str]:
    return _unique([section.round for section in sections])


# --- plan queries used by the interview service ---------------------------


def sections_of(plan: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Sections of a stored plan; empty for ``None``/``{}`` (flag off).

    ``None`` is what the ORM returns for a JSON column before its default is
    applied at flush time, so both empties must behave identically.
    """
    if not isinstance(plan, dict):
        return []
    raw = plan.get("sections")
    return [s for s in raw if isinstance(s, dict)] if isinstance(raw, list) else []


def section_index_for(plan: dict[str, Any] | None, *, round_name: str, index: int) -> int:
    """Which section is currently being asked.

    ``index`` counts *direct* questions asked in the round, so the plan position
    is the ``index``-th section of that round (clamped to the last one), which
    keeps a resumed or over-run interview inside a valid section.
    """
    sections = sections_of(plan)
    if not sections:
        return -1
    matches = [i for i, s in enumerate(sections) if s.get("round") == round_name]
    if not matches:
        return -1
    return matches[min(max(index, 0), len(matches) - 1)]


def current_section(
    plan: dict[str, Any] | None, *, round_name: str, index: int
) -> dict[str, Any] | None:
    sections = sections_of(plan)
    position = section_index_for(plan, round_name=round_name, index=index)
    if position < 0:
        return None
    return sections[position]


def section_summary(plan: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Small, student-facing view of the plan (no internal indices)."""
    return [
        {
            "round": section.get("round", ""),
            "dimension": section.get("dimension", ""),
            "depth": section.get("depth", "medium"),
            "question_slots": int(section.get("question_slots", 1) or 1),
            "goal": section.get("goal", ""),
        }
        for section in sections_of(plan)
    ]
