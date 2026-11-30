import type { InterviewFocus } from "@/lib/types";

/**
 * Client mirror of the server's interview plan (slice B1).
 *
 * The server owns the real plan (`services/interview_planner.py`) and stores it
 * on the interview. This mirror exists so the student can preview what a focus
 * covers *before* starting, when no interview exists yet. The two must agree:
 * the room and the feedback screen always read `plan_summary` from the API, never
 * this file, so a drift here can only affect the preview text.
 *
 * Keep the section lists in sync with `FOCUS_SECTIONS` in the backend planner.
 */

export type PlanDimension =
  | "project_architecture"
  | "project_data"
  | "project_reliability"
  | "project_limits"
  | "conceptual"
  | "tradeoffs"
  | "database_design"
  | "api_design"
  | "security"
  | "debugging"
  | "performance"
  | "scalability"
  | "system_design"
  | "hr_behavioural";

export interface PreviewSection {
  round: "project" | "technical" | "hr";
  dimension: PlanDimension;
  depth: "easy" | "medium" | "hard";
}

export const DIMENSION_LABELS: Record<PlanDimension, string> = {
  project_architecture: "Project architecture",
  project_data: "Data model & APIs",
  project_reliability: "Security & reliability",
  project_limits: "Limits & trade-offs",
  conceptual: "Core concepts",
  tradeoffs: "Technology trade-offs",
  database_design: "Database design",
  api_design: "API design",
  security: "Security",
  debugging: "Debugging",
  performance: "Performance",
  scalability: "Scalability",
  system_design: "System design",
  hr_behavioural: "Behavioural",
};

const MIXED: PreviewSection[] = [
  { round: "project", dimension: "project_architecture", depth: "medium" },
  { round: "project", dimension: "project_data", depth: "medium" },
  { round: "project", dimension: "project_reliability", depth: "hard" },
  { round: "technical", dimension: "conceptual", depth: "medium" },
  { round: "technical", dimension: "tradeoffs", depth: "medium" },
  { round: "technical", dimension: "debugging", depth: "hard" },
  // B5: one HR slot per competency (ownership, teamwork, learning).
  { round: "hr", dimension: "hr_behavioural", depth: "medium" },
  { round: "hr", dimension: "hr_behavioural", depth: "medium" },
  { round: "hr", dimension: "hr_behavioural", depth: "medium" },
];

const PROJECT: PreviewSection[] = [
  { round: "project", dimension: "project_architecture", depth: "medium" },
  { round: "project", dimension: "project_data", depth: "medium" },
  { round: "project", dimension: "project_reliability", depth: "hard" },
  { round: "project", dimension: "project_limits", depth: "hard" },
  { round: "technical", dimension: "conceptual", depth: "medium" },
  { round: "hr", dimension: "hr_behavioural", depth: "medium" },
  { round: "hr", dimension: "hr_behavioural", depth: "medium" },
];

const TECHNICAL: PreviewSection[] = [
  { round: "project", dimension: "project_architecture", depth: "medium" },
  { round: "technical", dimension: "conceptual", depth: "medium" },
  { round: "technical", dimension: "tradeoffs", depth: "hard" },
  { round: "technical", dimension: "database_design", depth: "medium" },
  { round: "technical", dimension: "api_design", depth: "medium" },
  { round: "technical", dimension: "security", depth: "hard" },
  { round: "technical", dimension: "debugging", depth: "hard" },
  { round: "hr", dimension: "hr_behavioural", depth: "easy" },
  { round: "hr", dimension: "hr_behavioural", depth: "easy" },
];

const SYSTEM_DESIGN: PreviewSection[] = [
  { round: "project", dimension: "project_architecture", depth: "medium" },
  { round: "technical", dimension: "conceptual", depth: "medium" },
  { round: "technical", dimension: "performance", depth: "medium" },
  { round: "technical", dimension: "scalability", depth: "hard" },
  { round: "technical", dimension: "system_design", depth: "hard" },
  { round: "technical", dimension: "database_design", depth: "hard" },
  { round: "hr", dimension: "hr_behavioural", depth: "easy" },
  { round: "hr", dimension: "hr_behavioural", depth: "easy" },
];

export const FOCUS_PREVIEWS: Record<InterviewFocus, PreviewSection[]> = {
  mixed: MIXED,
  project: PROJECT,
  technical: TECHNICAL,
  system_design: SYSTEM_DESIGN,
};

/**
 * Preview sections for a focus. Project sections are dropped when the resume has
 * no projects, which is what the server does too (`has_projects`).
 */
export function previewSections(focus: InterviewFocus, hasProjects: boolean): PreviewSection[] {
  const sections = FOCUS_PREVIEWS[focus] ?? MIXED;
  return hasProjects ? sections : sections.filter((s) => !s.dimension.startsWith("project_"));
}

/** Distinct dimensions a focus covers — the coverage the audit's B1 requires. */
export function coveredDimensions(sections: PreviewSection[]): PlanDimension[] {
  return Array.from(new Set(sections.map((section) => section.dimension)));
}
