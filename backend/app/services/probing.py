"""Adaptive probing on answer substance (slice B3).

B1 decided *which dimension* a section examines. B2 supplied the *confirmed project
evidence* a question can be grounded in. B3 adds the interview's judgement about the
candidate's **answer**: what it actually contained, and whether one follow-up question
is justified.

**Two layers, deliberately separate.**

1. :func:`classify_answer` asks a model (structured, validated output) what the answer
   contains. A model output is never trusted on its own: it is validated against
   :class:`app.schemas.ai.AnswerAssessmentAI`, then reconciled against deterministic
   facts (did the answer really contain a number? does it really mention a technology
   from the confirmed evidence?) in :func:`reconcile`.
2. :func:`decide` is **pure, deterministic and testable**. It receives the validated
   assessment plus interview facts (budget, dimension, history, section) and returns a
   :class:`ProbeDecision`. No model call, no database, no clock.

**A probe never changes a score.** This module produces no score, no rubric signal and
no readiness input. ``AGENTS.md`` section 14 forbids a flag changing a score by itself;
the same rule applies to the fact that a probe happened. The scoring path
(:mod:`app.services.scoring`) reads the transcript's candidate turns only.

**Budget.** The section's ``probe_budget`` from the B1 plan is the ceiling, and it can
only be spent when: a substance trigger is present, the previous answer was a direct
question's answer (a probe must never probe a probe), the thread's depth limit has not
been reached, and the budget is not exhausted. Without a plan the legacy per-interview
cap applies unchanged.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from app.services.competencies import star_trigger

logger = logging.getLogger(__name__)

# --- vocabulary --------------------------------------------------------------

# Mirrors ``app.schemas.ai.ANSWER_CLASSES`` (imported lazily to avoid a cycle).
TRIGGERS: tuple[str, ...] = (
    "metric_credibility",
    "technical_depth",
    "unverified_technology",
    "internal_consistency",
    "off_topic",
    "shallow",
    # B5 - a behavioural answer that left out its STAR outcome or action.
    "missing_result",
    "missing_action",
)

TRIGGER_REASONS: dict[str, str] = {
    "metric_credibility": "A number was claimed without saying how it was measured.",
    "technical_depth": "A technical claim was made without the mechanism behind it.",
    "unverified_technology": "A technology appeared that the student never stated.",
    "internal_consistency": "The answer conflicts with what was said earlier.",
    "off_topic": "The answer did not address the question.",
    "shallow": "The answer stayed at keywords and generalities.",
    "missing_result": "The situation was described but not what came of it.",
    "missing_action": "The situation was described but not what the student did.",
}

# Trigger priority: a missing measurement beats a vague mechanism, both beat a
# technology surprise, and a contradiction beats everything because it is a
# correctness question rather than a depth one.
TRIGGER_ORDER: tuple[str, ...] = (
    "internal_consistency",
    "off_topic",
    "metric_credibility",
    "unverified_technology",
    "technical_depth",
    "shallow",
)

# How long one probe thread may run before the interviewer moves on. A thread is
# "probe -> answer -> probe -> answer"; depth 1 means at most one follow-up.
MAX_THREAD_DEPTH = 1

# The answer must carry at least this much content before a substance probe is
# worth a model call.
MIN_ANSWER_CHARS = 12

# Numbers that are external measurements worth probing, as opposed to part of
# ordinary technical phrasing ("HTTP/2", "O(log n)", "100% test coverage").
_PERCENT_RE = re.compile(r"\b\d+(?:\.\d+)?\s?%")
# A scale quantity with a real unit. ``x``/``times`` are deliberately NOT units here:
# a multiplier is almost always the interviewer's framing ("10x traffic"), not a
# measurement of the candidate's own work. They are handled separately below.
_SCALE_RE = re.compile(
    r"\b\d[\d,]*(?:\.\d+)?\s?(?:ms|s|sec|secs|seconds|mins?|minutes|hrs?|hours|"
    r"kb|mb|gb|tb|users|customers|requests|req/s|rps|qps|rows|records|lines)\b",
    re.IGNORECASE,
)
_MULTIPLIER_RE = re.compile(r"(?<![\w.,])\d[\d,]*(?:\.\d+)?\s?(?:x|times)\b", re.IGNORECASE)
# A bare count must not be the tail of a larger token: ``10x`` is not the number 0.
_COUNT_RE = re.compile(r"(?<![\w.,])\d{2,}(?:[.,]\d{3})*(?![\w%.])")
# The interviewer's own framing ("you said 10x", "you mentioned 38%") is not the
# candidate's measurement. Strip the whole phrase, number and unit included.
_INVERSE_QUESTION_RE = re.compile(
    r"\byou (?:said|mentioned|quoted|noted)\b[^.!?,;]*?\b\d[\d,.]*\s?(?:%|x|times)?",
    re.IGNORECASE,
)
_PLACEHOLDER_RE = re.compile(r"(\{[a-z_]+\}|\[[a-z_ ]+\])", re.IGNORECASE)
_MARKUP_RE = re.compile(r"<[^>]+>")


# --- data --------------------------------------------------------------------


@dataclass(frozen=True)
class Assessment:
    """A validated, reconciled assessment of one candidate answer."""

    classifications: tuple[str, ...]
    trigger: str
    claim: str
    claim_status: str
    technology: str
    evidence_ref: str
    reason: str
    hypothetical: bool
    #: True when the model output had to be repaired before it could be used.
    degraded: bool = False
    #: ``ok`` or ``failed`` - a failed assessment is never used to justify a probe.
    status: str = "ok"


@dataclass(frozen=True)
class ProbeDecision:
    """Whether to probe, and exactly why."""

    probe: bool
    trigger: str | None = None
    reason: str = ""
    claim: str = ""
    hypothetical: bool = False
    #: Extra audit detail: the classification that justified the trigger.
    classification: str = ""
    #: Why a probe was *not* generated, for the audit trail.
    declined_because: str = ""


@dataclass
class InterviewFacts:
    """Everything the decision needs, gathered by the caller.

    Kept as plain data so :func:`decide` stays pure and every branch is reachable in
    a unit test without a database.
    """

    round: str
    dimension: str = ""
    section: dict[str, Any] | None = None
    budget_left: int = 0
    answered_direct: bool = True
    thread_depth: int = 0
    confirmed_profiles: list[dict[str, Any]] = field(default_factory=list)
    asked_questions: list[str] = field(default_factory=list)
    #: Whether B3 is the engine making this choice (False keeps the legacy path).
    adaptive: bool = True
    #: B5 - the behavioural competency the answered section examines (empty elsewhere).
    competency: str = ""
    #: B5 - the answer being assessed, so the STAR check needs no second read.
    answer: str = ""
    #: B5 - whether the STAR rule applies (the HR-depth flag is on).
    hr_depth: bool = False


# Topic-neutral facets a probe may take when the obvious angle is already used. Every
# one is a real interview follow-up and none of them invents a fact about the project.
PROBE_ANGLES: tuple[str, ...] = (
    "What would break first there, and how would you detect it?",
    "What would you do differently if you rebuilt it now?",
    "What did that cost you in time or complexity?",
    "Which alternative did you consider and reject?",
    "Who else was affected by that decision, and how?",
    "What evidence would you show a reviewer?",
    "What is the weakest part of that, in your own view?",
    "What did you learn from that, concretely?",
)


#: Behavioural facets, for a STAR gap. The topic-neutral list above is written for
#: engineering answers ("rebuilt it", "a reviewer"); asking a teamwork story to be rebuilt
#: is the wrong subject. Same rule as the probe wording itself (B5 live check).
BEHAVIOURAL_ANGLES: tuple[str, ...] = (
    "What changed as a result, and how did you know it had?",
    "What did you personally do next, step by step?",
    "What did you learn about how you work with people?",
    "What would you do differently next time?",
)


def angle_for(index: int, *, behavioural: bool = False) -> str:
    """A distinct follow-up facet, behavioural wording for a STAR gap."""
    pool = BEHAVIOURAL_ANGLES if behavioural else PROBE_ANGLES
    return pool[max(0, index) % len(pool)]


def short_quote(text: str, limit: int = 60) -> str:
    """A short, grammatical quotation of the candidate's own words.

    Truncates on a **word boundary** and adds an ellipsis, because a mid-word cut
    ("the hot endpoin") reads as a glitch to the student rather than as a quote. Always
    returns quoted text so a probe can say "You said \"...\"" without inventing grammar.
    """
    words = (text or "").split()
    if not words:
        return ""
    kept: list[str] = []
    length = 0
    for word in words:
        if kept and length + len(word) + 1 > limit:
            break
        kept.append(word)
        length += len(word) + 1
    body = " ".join(kept).rstrip(" ,.;:")
    if len(kept) < len(words):
        body += "..."
    return f'"{body}"'


# --- deterministic helpers ---------------------------------------------------


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def external_numbers(text: str) -> list[str]:
    """Numbers in the answer that plausibly describe the candidate's own work.

    Deliberately conservative: a percentage, a scale quantity (ms, users, req/s) or a
    plain count of two or more digits. A number the candidate quoted from the question
    ("you said 10x") is not their measurement.
    """
    cleaned = _INVERSE_QUESTION_RE.sub(" ", text or "")
    found: list[str] = []
    for pattern in (_PERCENT_RE, _SCALE_RE, _MULTIPLIER_RE, _COUNT_RE):
        found.extend(match.group(0).strip() for match in pattern.finditer(cleaned))
    # Drop a bare count that duplicates part of a quantity already found
    # (``10,000 users`` already tells us the answer quantified something).
    units_present = bool(_SCALE_RE.search(cleaned) or _MULTIPLIER_RE.search(cleaned))
    out: list[str] = []
    for item in found:
        bare = item.rstrip("%").strip()
        # Years and bare standards (HTTP/2, IPv4) are not measurements.
        if bare.isdigit():
            if 1900 <= int(bare) <= 2100:
                continue
            if units_present and not _PERCENT_RE.fullmatch(item):
                continue
        # Strip a trailing unit before de-duplicating (``420ms`` and ``420``).
        core = re.split(r"[a-zA-Z]", item, maxsplit=1)[0].strip() or item
        if core not in {re.split(r"[a-zA-Z]", kept, maxsplit=1)[0].strip() for kept in out}:
            out.append(item)
    return out


def stated_technologies(profiles: list[dict[str, Any]]) -> set[str]:
    """Technology names the student actually stated in their confirmed evidence."""
    names: set[str] = set()
    for profile in profiles or []:
        claims = profile.get("claims") or {}
        for artefact, claim in claims.items():
            if not isinstance(claim, dict):
                continue
            text = str(claim.get("text") or "")
            if artefact == "stack" or text:
                for token in re.split(r"[^A-Za-z0-9+#.]", text):
                    token = token.strip().lower()
                    if len(token) >= 3:
                        names.add(token)
    return names


def _is_vague(text: str) -> bool:
    """True when the answer is made of filler, restatement or buzzword lists."""
    words = _normalise(text).split()
    if len(words) < 18:
        return True
    concrete_signals = re.search(
        r"(?i)\b(because|so that|so i|which means|instead|trade-?off|for example|e\.g\.|"
        r"measured|benchmark|profile|index|schema|query|bucket|lock|retry|queue|test|"
        r"failure|error|latency|throughput|memory|cpu|cost)\b",
        text,
    )
    return concrete_signals is None


def reconcile(assessment: Any, answer: str, profiles: list[dict[str, Any]]) -> Assessment:
    """Combine a validated model assessment with deterministic facts.

    The model proposes; this function prevents the obvious false positives that would
    make the interviewer look foolish:

    * ``quantified_claim`` is dropped if the answer contains no external number
      (a hallucinated metric cannot trigger a "how did you measure it" probe, and
      ``metric_credibility`` is removed with it);
    * ``unsupported_technology`` is dropped when the named technology *is* in the
      confirmed evidence, and the evidence is recorded instead;
    * a claim/key of placeholder text (``{project}``) is never used as a probe target;
    * with no classification at all the answer is treated as shallow when it is
      genuinely vague, otherwise as a plain claim.
    """
    classifications = [str(c) for c in getattr(assessment, "classifications", []) or []]
    trigger = str(getattr(assessment, "trigger", "none") or "none")
    claim = " ".join(str(getattr(assessment, "claim", "") or "").split())
    technology = str(getattr(assessment, "technology", "") or "").strip()
    claim_status = str(getattr(assessment, "claim_status", "unknown") or "unknown")
    evidence_ref = str(getattr(assessment, "evidence_ref", "") or "").strip()
    hypothetical = bool(getattr(assessment, "hypothetical", False))
    degraded = False

    if _PLACEHOLDER_RE.search(claim) or _MARKUP_RE.search(claim):
        claim = ""
    claim = claim[:200]

    numbers = external_numbers(answer)
    if "quantified_claim" in classifications and not numbers:
        classifications = [c for c in classifications if c != "quantified_claim"]
        if trigger == "metric_credibility":
            trigger = "none"
        degraded = True
    if "quantified_claim" in classifications and trigger == "none":
        # A number with no stated mechanism is worth a measurement probe even when
        # the classifier forgot to name the trigger.
        trigger = "metric_credibility"

    stated = stated_technologies(profiles)
    if "unsupported_technology" in classifications:
        tech_key = _normalise(technology)
        if tech_key and tech_key in stated:
            classifications = [c for c in classifications if c != "unsupported_technology"]
            if trigger == "unverified_technology":
                trigger = "none"
            degraded = True
        elif not tech_key:
            classifications = [c for c in classifications if c != "unsupported_technology"]
            if trigger == "unverified_technology":
                trigger = "none"
            degraded = True

    if not classifications and trigger == "none":
        classifications = ["shallow"] if _is_vague(answer) else ["claim_present"]
        degraded = True

    # A contradiction is the strongest possible reason to ask a follow-up, so it wins
    # over a depth probe - whether the model said so through a classification or only
    # through ``claim_status: contradicted``. Relying on the classification alone
    # silently downgraded correctness questions to depth questions (defect found by
    # ``test_contradiction_outranks_every_other_trigger``).
    if ("contradicted_claim" in classifications or claim_status == "contradicted") and trigger in {
        "none",
        "technical_depth",
        "metric_credibility",
        "unverified_technology",
        "shallow",
    }:
        trigger = "internal_consistency"

    if trigger == "none":
        trigger = _default_trigger(classifications, claim_status, answer)
    if trigger not in TRIGGERS:
        trigger = "none"

    reason = str(getattr(assessment, "reason", "") or "").strip()[:300]
    if not reason and trigger in TRIGGER_REASONS:
        reason = TRIGGER_REASONS[trigger]

    return Assessment(
        classifications=tuple(classifications),
        trigger=trigger,
        claim=claim,
        claim_status=claim_status,
        technology=technology[:80],
        evidence_ref=evidence_ref[:200],
        reason=reason,
        hypothetical=hypothetical,
        degraded=degraded,
    )


def _default_trigger(classifications: list[str], claim_status: str, answer: str) -> str:
    """Pick the single best trigger from the classifications when the model said none."""
    candidates: list[str] = []
    if "contradicted_claim" in classifications or claim_status == "contradicted":
        candidates.append("internal_consistency")
    if "off_topic" in classifications:
        candidates.append("off_topic")
    if "quantified_claim" in classifications:
        candidates.append("metric_credibility")
    if "unsupported_technology" in classifications:
        candidates.append("unverified_technology")
    if "claim_present" in classifications and claim_status in {"supported", "unknown"}:
        candidates.append("technical_depth")
    if "shallow" in classifications or _is_vague(answer):
        candidates.append("shallow")
    if not candidates:
        return "none"
    return min(candidates, key=TRIGGER_ORDER.index)


def failed_assessment(reason: str = "provider_error") -> Assessment:
    """The assessment recorded when classification could not be completed.

    A failure is never used to justify a probe: ``status == "failed"`` is checked by
    :func:`decide`, and the interview simply asks its next direct question.
    """
    return Assessment(
        classifications=(),
        trigger="none",
        claim="",
        claim_status="unknown",
        technology="",
        evidence_ref="",
        reason=f"assessment unavailable: {reason}"[:300],
        hypothetical=False,
        degraded=True,
        status="failed",
    )


def as_dict(assessment: Assessment) -> dict[str, Any]:
    """Persisted form of an assessment (``interview_turns.assessment``)."""
    return {
        "status": assessment.status,
        "classifications": list(assessment.classifications),
        "trigger": assessment.trigger,
        "claim": assessment.claim,
        "claim_status": assessment.claim_status,
        "technology": assessment.technology,
        "evidence_ref": assessment.evidence_ref,
        "reason": assessment.reason,
        "hypothetical": assessment.hypothetical,
        "degraded": assessment.degraded,
        "version": "b3.1",
    }


# --- probe generation helpers ------------------------------------------------


def _content_tokens(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9+#]{3,}", _normalise(text))
        if token
        not in {
            "the",
            "and",
            "for",
            "you",
            "your",
            "that",
            "with",
            "what",
            "how",
            "did",
            "was",
            "were",
            "have",
            "has",
            "this",
            "from",
            "about",
            "would",
            "could",
            "which",
            "there",
            "they",
            "them",
            "then",
            "than",
            "into",
            "when",
            "where",
            "why",
            "say",
            "said",
        }
    }


def is_repetition(candidate: str, asked: list[str]) -> bool:
    """True when a proposed question repeats one already asked.

    Two checks: a stable-prefix match (the same question, possibly with a different
    tail) and a word-overlap match (a reworded variant of the same question). The
    interviewer must never ask the same question twice, not even reworded: a repeat
    wastes the candidate's budget and breaks the "one probe, one reason" rule.
    """
    proposed_text = _normalise(candidate)
    if not proposed_text:
        return True
    proposed = _content_tokens(candidate)
    proposed_prefix = proposed_text[:60]
    for previous in asked or []:
        if not previous:
            continue
        previous_text = _normalise(previous)
        if not previous_text:
            continue
        if previous_text[:60] == proposed_prefix:
            return True
        overlap = proposed & _content_tokens(previous)
        union = proposed | _content_tokens(previous)
        if proposed and len(overlap) / max(1, len(union)) >= 0.6:
            return True
    return False


def deterministic_probe(
    decision: ProbeDecision,
    *,
    dimension: str,
    section: dict[str, Any] | None,
    last_answer: str,
    angle_index: int = 0,
) -> str:
    """A grounded fallback probe, used only when the model output is unusable.

    Built from the candidate's own words plus the confirmed evidence, never from an
    invented fact. Never used to bypass validation: it is the *repair* when generation
    fails, and it is always flagged ``fallback`` in the audit record. ``angle_index``
    picks the distinct follow-up facet, so consecutive probes differ.
    """
    snippet = " ".join(last_answer.split()[:8]).strip(" ,.;")
    behavioural = decision.trigger in {"missing_result", "missing_action"}
    angle = angle_for(angle_index, behavioural=behavioural)
    if decision.trigger == "metric_credibility":
        numbers = external_numbers(last_answer)
        figure = numbers[0] if numbers else ""
        subject = f"the {figure} you mentioned" if figure else "that figure"
        return f"You referenced {subject} - how did you measure it? {angle}"
    if decision.trigger == "internal_consistency":
        return f"You said “{snippet}…”, which differs from what you said earlier. {angle}"
    if decision.trigger == "off_topic":
        topic = str((section or {}).get("goal") or dimension).rstrip(".")
        return f"Let's come back to the question: {topic}. {angle}"
    if decision.trigger == "unverified_technology":
        tech = decision.claim or "that tool"
        return f"You mentioned {tech} - what exactly did you use it for in this project? {angle}"
    if decision.trigger == "shallow":
        return f"You said “{snippet}…”. Walk me through the specific mechanism. {angle}"
    # B5 - behavioural: the missing STAR element, named so the candidate can fill it.
    if decision.trigger == "missing_result":
        return (
            "You described the situation well. What actually happened in the end - what "
            f"changed, and how did you know? {angle}"
        )
    if decision.trigger == "missing_action":
        return "You set the scene clearly. What did *you* personally do, step by step? " f"{angle}"
    return f"You said “{snippet}…”. What was the trade-off behind that decision? {angle}"


# --- the decision engine (pure) ----------------------------------------------


def decide(facts: InterviewFacts, assessment: Assessment) -> ProbeDecision:
    """Decide whether one probe is justified.

    Order matters: a probe is never generated for an interview that cannot take one,
    then for an answer that has no substance trigger, then for a budget that is spent.
    Every branch records ``declined_because`` so the audit trail explains silence as
    well as speech.
    """
    if not facts.adaptive:
        return ProbeDecision(probe=False, declined_because="engine_disabled")
    if assessment.status != "ok":
        return ProbeDecision(probe=False, declined_because="assessment_failed")
    if not facts.answered_direct:
        return ProbeDecision(probe=False, declined_because="probing_a_probe")

    # B5: a behavioural answer is judged on STAR structure, which code can check exactly,
    # so a missing Result/Action is a real trigger even when the classifier found nothing
    # (a fluent, confident answer can look substantive while saying nothing that happened).
    # Only applies when B5 is on and the section names a competency.
    star = star_trigger(facts.answer, competency=facts.competency) if facts.hr_depth else None
    trigger = assessment.trigger if assessment.trigger in TRIGGERS else ""
    if star and trigger not in {"missing_result", "missing_action"}:
        trigger = star
    if not trigger:
        return ProbeDecision(probe=False, declined_because="no_trigger")
    if facts.thread_depth >= MAX_THREAD_DEPTH:
        return ProbeDecision(probe=False, declined_because="thread_depth")
    if facts.budget_left <= 0:
        return ProbeDecision(probe=False, declined_because="budget_exhausted")

    hypothetical = assessment.hypothetical
    if not hypothetical and facts.dimension.startswith("project_"):
        # A project probe with no confirmed evidence would have to invent one.
        hypothetical = not facts.confirmed_profiles

    return ProbeDecision(
        probe=True,
        trigger=trigger,
        reason=assessment.reason or TRIGGER_REASONS.get(trigger, ""),
        claim=assessment.claim,
        hypothetical=hypothetical,
        classification=_primary_classification(assessment),
    )


def _primary_classification(assessment: Assessment) -> str:
    for name in assessment.classifications:
        if name in {
            "contradicted_claim",
            "off_topic",
            "quantified_claim",
            "unsupported_technology",
            "claim_present",
            "shallow",
        }:
            return name
    return ""


def thread_plan(
    *,
    dimension: str,
    decision: ProbeDecision,
    trigger_turn_id: str,
    thread_turn_ids: list[str],
    depth: int,
) -> dict[str, Any]:
    """Persisted ``interviews.followup_plan`` for the open probe thread."""
    return {
        "version": "b3.1",
        "dimension": dimension,
        "trigger": decision.trigger if decision.trigger in TRIGGERS else "none",
        "claim": decision.claim,
        "reason": decision.reason,
        "hypothetical": decision.hypothetical,
        "trigger_turn_id": trigger_turn_id,
        "thread_turn_ids": list(thread_turn_ids),
        "count": max(0, int(depth)),
    }
