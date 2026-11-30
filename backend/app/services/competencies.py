"""Slice B5 - behavioural competency taxonomy and STAR structure.

Before B5 the HR round was one section (``hr_behavioural``, two generic slots) drawn from a
flat list of HR questions: "tell me about yourself", "strengths and weaknesses", and so on.
Nothing checked *which* competencies the round actually covered, so a round could spend both
slots on the same theme and still look complete.

This module makes coverage explicit and testable:

* a fixed taxonomy of eight competencies, each with its own question set;
* an HR plan that gives each of its slots a **different** competency;
* a deterministic STAR detector, so "you answered behaviourally but left out the Result" can
  be detected by code rather than guessed by a model.

Everything here is pure: no DB, no clock, no model. That is what lets every branch be
unit-tested, exactly as ``services/probing.py`` does for B3.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# --- taxonomy ---------------------------------------------------------------


@dataclass(frozen=True)
class Competency:
    key: str
    label: str
    goal: str
    #: Question prompts that assess this competency. Reviewed wording, not generated.
    prompts: tuple[str, ...] = field(default_factory=tuple)


COMPETENCIES: tuple[Competency, ...] = (
    Competency(
        key="ownership",
        label="Ownership and accountability",
        goal="Took responsibility for an outcome, not just a task",
        prompts=(
            "Tell me about a deadline you nearly missed. What did you change afterwards?",
            "Describe a project that failed or slipped. What did you own, and what did you do next?",
        ),
    ),
    Competency(
        key="learning",
        label="Learning and self-awareness",
        goal="Used feedback or a gap to change how they work",
        prompts=(
            "Tell me about feedback that changed how you work.",
            "Describe something you had to learn quickly for a project. How did you do it?",
        ),
    ),
    Competency(
        key="teamwork",
        label="Collaboration and conflict",
        goal="Handled a disagreement without damaging the work or the relationship",
        prompts=(
            "Describe a time you disagreed with a teammate. How did you resolve it?",
            "Tell me about a time you had to rely on someone else to finish your work.",
        ),
    ),
    Competency(
        key="communication",
        label="Communication and persuasion",
        goal="Explained something technical to a non-technical audience, or made a case",
        prompts=(
            "Describe a time you explained a technical decision to someone non-technical.",
            "Tell me about a time you had to persuade your team to change direction.",
        ),
    ),
    Competency(
        key="prioritisation",
        label="Prioritisation under pressure",
        goal="Shouldered competing demands and chose deliberately",
        prompts=(
            "You are two days from a submission and a feature is broken. How do you decide what to cut?",
            "Tell me about a time you had too much to do. How did you choose what to finish?",
        ),
    ),
    Competency(
        key="initiative",
        label="Initiative and judgement",
        goal="Acted without being asked, and knew when to ask",
        prompts=(
            "Tell me about something you fixed or improved that nobody asked you to.",
            "Describe a time you took a risk. What made you judge it was the right call?",
        ),
    ),
    Competency(
        key="integrity",
        label="Integrity and ethical judgement",
        goal="Handled a situation where the easy answer was not the honest one",
        prompts=(
            "Tell me about a time you found a mistake and had to decide whether to report it.",
            "Describe a situation where you disagreed with a decision you were asked to carry out.",
        ),
    ),
    Competency(
        key="motivation",
        label="Motivation and role fit",
        goal="Connected their own evidence to the work this role actually does",
        prompts=(
            "Why should we hire you over another candidate with similar skills?",
            "Why this role, and what will you do in your first month?",
        ),
    ),
)

COMPETENCY_BY_KEY: dict[str, Competency] = {c.key: c for c in COMPETENCIES}
COMPETENCY_KEYS: tuple[str, ...] = tuple(c.key for c in COMPETENCIES)

# How many competencies an HR round must cover. This is B5's acceptance criterion.
MIN_COMPETENCIES = 3

#: The one opener that may appear at most once, wherever it is asked from.
_OPENER = re.compile(r"(?i)\btell me about yourself\b")


def is_opener(prompt: str) -> bool:
    """True for the generic opener, which must never be asked twice in one interview."""
    return bool(_OPENER.search(prompt or ""))


# --- STAR structure ---------------------------------------------------------

STAR_ELEMENTS: tuple[str, ...] = ("situation", "task", "action", "result")

# Deterministic signals. Deliberately conservative: a false "you gave no Result" is worse
# than missing one, because it tells the candidate their answer was incomplete when it
# was not.
_SITUATION = re.compile(
    r"(?i)\b(when i was|at the time|last (year|semester|term|summer)|during"
    # Live check: "Our final-year project demo was two days away" is a textbook
    # Situation and the first version of this detector missed it.
    r"|final[- ]year|our (project|team|demo|app|submission)|we (had|were|needed)"
    r"|(our|my) (project|demo|internship|team) (was|had|started)"
    r"|in (my|a|the) (internship|project|team|semester|company)|there was|one time)\b"
)
_TASK = re.compile(
    r"(?i)\b(my (job|task|role|responsibility|goal) was|i was (responsible|asked|supposed|assigned)"
    r"|i had to|i needed to|the goal was|we needed to|i was hired to)\b"
)
_ACTION = re.compile(
    r"(?i)\b(so i|i then|i decided|i started|i wrote|i built|i refactored|i talked|i raised|"
    r"i reviewed|i organised|i set up|i proposed|i ran|i debugged|i asked|i tested|"
    # Real stories written in ordinary English, missed by the first version of this
    # detector (B5 live check): "I split the work", "I sat with the logs", "I traced it".
    r"i (split|took|owned|profiled|traced|added|sat|led|created|designed|moved|migrated|"
    r"monitored|released|paired|presented|shared|drafted|chased|documented|automated|"
    r"escalated|negotiated|mentored|trained|cleaned|rewrote|checked|helped|convinced|"
    r"explained|volunteered|scheduled|prioritised|prioritized|coordinated|took over|"
    r"reached out)\b"
    r"|\bmy job was to\b|\bi personally\b|\bi handled\b)"
)
_RESULT = re.compile(
    r"(?i)\b(which (meant|resulted|led)|as a result|the result was|in the end|eventually|"
    r"after that|we shipped|it shipped|we cut|it went from|dropped from|reduced|improved by|"
    r"we delivered|it was fixed|it passed|passed the|the outcome)\b"
    r"|\b(we|the team) (scored|shipped|delivered|launched|won|improved|beat|met)\b"
    r"|\b[0-9]+%|\bfrom \d+[a-z]* to \d+"
    r"|\b(9|10)/10\b"
)


def detect_star(answer: str) -> dict[str, bool]:
    """Which STAR elements a behavioural answer contains, by deterministic signal."""
    text = answer or ""
    return {
        "situation": bool(_SITUATION.search(text)),
        "task": bool(_TASK.search(text)),
        "action": bool(_ACTION.search(text)),
        "result": bool(_RESULT.search(text)),
    }


def missing_star(answer: str) -> list[str]:
    """STAR elements absent from the answer, in a stable order.

    ``situation`` and ``task`` are reported **together**: telling a candidate they missed
    "the situation" when they opened with "so basically we…" is noise, while a missing
    **Result** is the single most common and most coachable gap. The order therefore puts
    ``result`` first.
    """
    found = detect_star(answer)
    order = ("result", "action")
    missing = [element for element in order if not found[element]]
    if not found["situation"] and not found["task"]:
        missing.append("situation")
    return missing


def star_trigger(answer: str, *, competency: str | None) -> str | None:
    """The probe trigger a behavioural answer earns, or ``None`` for no probe.

    The rule is intentionally simple and testable:

    * a **Result** is missing -> ``missing_result``: the answer stopped before the outcome,
      which is exactly what an interviewer would follow up on;
    * otherwise, a missing **Action** -> ``missing_action``: the answer described the
      situation but not what the candidate personally did;
    * otherwise no STAR-based probe (B3's own substance triggers may still apply).
    """
    if competency not in COMPETENCY_BY_KEY:
        return None
    found = detect_star(answer)
    if not found["result"]:
        return "missing_result"
    if not found["action"]:
        return "missing_action"
    return None


def covered_competencies(plan: dict) -> list[str]:
    """Competencies an HR plan schedules, in plan order, without duplicates."""
    seen: list[str] = []
    for section in (plan or {}).get("sections", []):
        competency = section.get("competency")
        if competency and competency not in seen:
            seen.append(competency)
    return seen


def next_competency(plan: dict, already_asked: list[str]) -> str | None:
    """The plan's next unasked competency, so a round never repeats a theme."""
    asked = set(already_asked)
    for competency in covered_competencies(plan):
        if competency not in asked:
            return competency
    return None


def prompts_for(competency: str) -> tuple[str, ...]:
    entry = COMPETENCY_BY_KEY.get(competency)
    return entry.prompts if entry else ()
