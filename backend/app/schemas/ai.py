"""Strict contracts for every AI response. Invalid output is retried, then rejected."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="ignore")


class ExperienceItem(StrictModel):
    company: str = Field(default="", max_length=200)
    title: str = Field(default="", max_length=200)
    start: str = Field(default="", max_length=40)
    end: str = Field(default="", max_length=40)
    location: str = Field(default="", max_length=120)
    bullets: list[str] = Field(default_factory=list, max_length=12)


class ProjectItem(StrictModel):
    name: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=1600)
    tech: list[str] = Field(default_factory=list, max_length=20)
    bullets: list[str] = Field(default_factory=list, max_length=12)


class EducationItem(StrictModel):
    institution: str = Field(default="", max_length=200)
    degree: str = Field(default="", max_length=160)
    field: str = Field(default="", max_length=160)
    start: str = Field(default="", max_length=40)
    end: str = Field(default="", max_length=40)
    score: str = Field(default="", max_length=40)


class ResumeParseAI(StrictModel):
    full_name: str = Field(default="", max_length=160)
    email: str = Field(default="", max_length=320)
    phone: str = Field(default="", max_length=40)
    links: list[str] = Field(default_factory=list, max_length=10)
    summary: str = Field(default="", max_length=1200)
    skills: list[str] = Field(default_factory=list, max_length=80)
    experience: list[ExperienceItem] = Field(default_factory=list, max_length=20)
    projects: list[ProjectItem] = Field(default_factory=list, max_length=20)
    education: list[EducationItem] = Field(default_factory=list, max_length=10)
    certifications: list[str] = Field(default_factory=list, max_length=20)
    achievements: list[str] = Field(default_factory=list, max_length=20)


class Subscores(StrictModel):
    clarity: int = Field(ge=0, le=100)
    impact: int = Field(ge=0, le=100)
    relevance: int = Field(ge=0, le=100)
    structure: int = Field(ge=0, le=100)
    keywords: int = Field(ge=0, le=100)


class SuggestionAI(StrictModel):
    target_section: str = Field(default="experience", max_length=60)
    category: str = Field(default="impact", max_length=40)
    original: str = Field(min_length=1, max_length=1200)
    improved: str = Field(min_length=1, max_length=1500)
    rationale: str = Field(min_length=1, max_length=500)


class MissingEvidenceAI(StrictModel):
    item: str = Field(min_length=1, max_length=160)
    reason: str = Field(min_length=1, max_length=300)


class AnalysisAI(StrictModel):
    overall_score: int = Field(ge=0, le=100)
    subscores: Subscores
    suggestions: list[SuggestionAI] = Field(default_factory=list, max_length=10)
    missing_evidence: list[MissingEvidenceAI] = Field(default_factory=list, max_length=15)
    summary: str = Field(default="", max_length=1200)

    @model_validator(mode="after")
    def at_least_one_signal(self) -> AnalysisAI:
        if not self.suggestions and not self.missing_evidence and not self.summary:
            raise ValueError("analysis must contain at least one suggestion, gap or summary")
        return self


class InterviewQuestionAI(StrictModel):
    question: str = Field(min_length=8, max_length=600)
    intent: str = Field(default="assess depth", max_length=200)
    difficulty: str = Field(default="medium", max_length=20)
    source_question: str = Field(default="", max_length=600)

    @field_validator("difficulty")
    @classmethod
    def valid_difficulty(cls, value: str) -> str:
        return value if value in {"easy", "medium", "hard"} else "medium"

    @field_validator("question")
    @classmethod
    def single_question(cls, value: str) -> str:
        # Guard against models that emit a paragraph of questions.
        value = value.strip()
        if value.count("?") > 2:
            first = value.split("?")[0]
            return (first + "?").strip()
        return value


# --- B3: answer assessment (adaptive probing) ---------------------------------
# The classifier's contract. Every field is constrained, every free-text field is
# length-capped, and the enums are closed sets: a model can only say one of the
# classifications we support, and anything else fails validation and is retried.

ANSWER_CLASSES: tuple[str, ...] = (
    "claim_present",
    "quantified_claim",
    "contradicted_claim",
    "off_topic",
    "shallow",
    "unsupported_technology",
)

# Signals a probe may be built on. ``none`` means the answer needs no probe.
PROBE_TRIGGERS: tuple[str, ...] = (
    "metric_credibility",
    "technical_depth",
    "unverified_technology",
    "internal_consistency",
    "off_topic",
    "shallow",
    # B5 - behavioural answers missing their STAR outcome or action.
    "missing_result",
    "missing_action",
    "none",
)

CLAIM_STATUSES: tuple[str, ...] = ("supported", "unsupported", "contradicted", "unknown")


class AnswerAssessmentAI(StrictModel):
    """How one candidate answer was understood. Never a score."""

    classifications: list[str] = Field(default_factory=list, max_length=6)
    claim: str = Field(default="", max_length=400)
    claim_status: str = Field(default="unknown", max_length=16)
    technology: str = Field(default="", max_length=80)
    trigger: str = Field(default="none", max_length=32)
    evidence_ref: str = Field(default="", max_length=200)
    reason: str = Field(default="", max_length=300)
    hypothetical: bool = False

    @field_validator("classifications")
    @classmethod
    def known_classes_only(cls, values: list[str]) -> list[str]:
        # Unsupported labels are dropped rather than trusted; an answer with no
        # supported label is treated as shallow by the decision layer.
        cleaned: list[str] = []
        for value in values:
            key = str(value).strip().lower().replace("-", "_").replace(" ", "_")
            if key in ANSWER_CLASSES and key not in cleaned:
                cleaned.append(key)
        return cleaned

    @field_validator("claim_status")
    @classmethod
    def known_status(cls, value: str) -> str:
        key = str(value).strip().lower()
        return key if key in CLAIM_STATUSES else "unknown"

    @field_validator("trigger")
    @classmethod
    def known_trigger(cls, value: str) -> str:
        key = str(value).strip().lower().replace("-", "_").replace(" ", "_")
        if key in PROBE_TRIGGERS:
            return key
        # Map the classifier's looser vocabulary onto the closed set.
        aliases = {
            "metric": "metric_credibility",
            "quantified": "metric_credibility",
            "quantified_claim": "metric_credibility",
            "claim_present": "technical_depth",
            "technology": "unverified_technology",
            "unsupported_technology": "unverified_technology",
            "contradiction": "internal_consistency",
            "contradicted_claim": "internal_consistency",
            "offtopic": "off_topic",
            "vague": "shallow",
        }
        return aliases.get(key, "none")


class CriterionScoreAI(StrictModel):
    key: str = Field(min_length=2, max_length=40)
    score: int = Field(ge=0, le=10)
    note: str = Field(min_length=3, max_length=600)
    improvement: str = Field(min_length=3, max_length=400)
    evidence: str = Field(default="", max_length=400)


class RubricScoreAI(StrictModel):
    criteria: list[CriterionScoreAI] = Field(min_length=1, max_length=8)
    strengths: list[str] = Field(default_factory=list, max_length=6)
    improvements: list[str] = Field(default_factory=list, max_length=6)
    summary: str = Field(min_length=3, max_length=1000)

    @model_validator(mode="after")
    def unique_criteria(self) -> RubricScoreAI:
        keys = [c.key for c in self.criteria]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate rubric criterion keys")
        return self


class FeedbackAI(StrictModel):
    summary: str = Field(min_length=3, max_length=1200)
    strengths: list[str] = Field(default_factory=list, max_length=5)
    improvements: list[str] = Field(default_factory=list, max_length=5)
    next_actions: list[str] = Field(default_factory=list, max_length=5)


class ExplainAnswerAI(StrictModel):
    questions: list[str] = Field(min_length=1, max_length=3)


class BridgeSectionAI(StrictModel):
    section: str = Field(default="experience", max_length=60)
    original: str = Field(min_length=1, max_length=1200)
    rewritten: str = Field(min_length=1, max_length=1500)
    transferable_skill: str = Field(default="", max_length=200)


class BridgeResumeAI(StrictModel):
    headline: str = Field(default="", max_length=200)
    sections: list[BridgeSectionAI] = Field(default_factory=list, max_length=20)
    gaps: list[MissingEvidenceAI] = Field(default_factory=list, max_length=15)


class GDTurnAI(StrictModel):
    message: str = Field(min_length=2, max_length=600)
    responds_to: str = Field(default="student", max_length=40)
    stance: str = Field(default="", max_length=80)


class GDModeratorAI(StrictModel):
    message: str = Field(min_length=2, max_length=500)
    invite: str = Field(default="student", max_length=40)


class ProbeQuestionAI(StrictModel):
    """The follow-up a probe produces (B3). ``hypothetical`` must be disclosed."""

    question: str = Field(min_length=8, max_length=600)
    intent: str = Field(default="probe depth", max_length=200)
    difficulty: str = Field(default="medium", max_length=20)
    hypothetical: bool = False

    @field_validator("difficulty")
    @classmethod
    def valid_difficulty(cls, value: str) -> str:
        return value if value in {"easy", "medium", "hard"} else "medium"

    @field_validator("question")
    @classmethod
    def single_question(cls, value: str) -> str:
        value = value.strip()
        if value.count("?") > 2:
            first = value.split("?")[0]
            return (first + "?").strip()
        return value


class QuestionCardsAI(StrictModel):
    cards: list[InterviewQuestionAI] = Field(default_factory=list, max_length=10)


class RoadmapExplanationAI(StrictModel):
    task_id: str = Field(default="", max_length=64)
    why: str = Field(min_length=3, max_length=500)


class RoadmapSummaryAI(StrictModel):
    summary: str = Field(min_length=3, max_length=1200)
    encouragements: list[str] = Field(default_factory=list, max_length=4)


# --- B4: per-question coaching (one answer, same rubric keys) ------------------
# One sample, not three: this is coaching, never the scored result. The criteria
# reuse the rubric's own keys so a per-question score is comparable with the
# whole-interview criteria instead of inventing a second vocabulary.

MAX_MISSED = 6


class QuestionPointAI(StrictModel):
    """What one answer earned or lost, tied to a quote from that answer."""

    key: str = Field(min_length=2, max_length=40)
    score: int = Field(ge=0, le=10)
    # Must appear verbatim in the answer; checked deterministically afterwards.
    quote: str = Field(min_length=3, max_length=300)
    note: str = Field(min_length=3, max_length=400)


class QuestionEvaluationAI(StrictModel):
    criteria: list[QuestionPointAI] = Field(default_factory=list, max_length=8)
    missed: list[str] = Field(default_factory=list, max_length=MAX_MISSED)
    model_answer: str = Field(default="", max_length=800)

    @field_validator("missed")
    @classmethod
    def short_points_only(cls, values: list[str]) -> list[str]:
        cleaned = [" ".join(str(v).split())[:200] for v in values if str(v).strip()]
        return cleaned[:MAX_MISSED]

    @model_validator(mode="after")
    def unique_criteria(self) -> QuestionEvaluationAI:
        keys = [c.key for c in self.criteria]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate criterion keys in one question evaluation")
        return self
