from __future__ import annotations

import uuid
from datetime import date

from pydantic import BaseModel, Field


class OfficerKpis(BaseModel):
    total_students: int
    active_30d: int
    resume_uploads: int
    interviews_completed: int
    avg_readiness: int
    placement_date: date | None
    days_to_placement: int | None


class HeatmapCell(BaseModel):
    branch: str
    criterion: str
    value: int | None
    students: int
    suppressed: bool = False


class FunnelStage(BaseModel):
    stage: str
    count: int
    percent: int


class WeakSkill(BaseModel):
    skill: str
    gap: int
    students_affected: int


class CohortPoint(BaseModel):
    week: str
    interviews: int
    avg_score: int


class BatchRow(BaseModel):
    branch: str
    students: int
    readiness: int | None
    interviews: int | None
    resumes: int | None
    suppressed: bool = False


class OfficerStudentRow(BaseModel):
    id: uuid.UUID
    display_name: str
    branch: str | None
    readiness: int | None
    interviews: int
    last_active: str | None
    consent: bool


class OfficerOverview(BaseModel):
    kpis: OfficerKpis
    heatmap: list[HeatmapCell]
    criteria: list[str]
    branches: list[str]
    funnel: list[FunnelStage]
    weakest_skills: list[WeakSkill]
    cohort_progress: list[CohortPoint]
    batch_comparison: list[BatchRow]
    students: list[OfficerStudentRow]
    generated_at: str
    aggregate_only: bool = True
    min_group_size: int = 10
    suppressed_cells: int = 0
    suppression_note: str = ""
    readiness_formula: str = ""
    engagement: dict[str, int] = Field(default_factory=dict)
    assessment_summary: list[dict] = Field(default_factory=list)
