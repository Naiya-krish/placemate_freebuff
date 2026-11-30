export type Role = "student" | "officer" | "admin" | "mentor" | "faculty";

export interface College {
  id: string;
  name: string;
  code: string;
  city: string | null;
  placement_date: string | null;
  is_active: boolean;
  created_at: string;
  student_count: number;
}

export interface User {
  id: string;
  college_id: string;
  college_name: string | null;
  email: string;
  name: string;
  role: Role;
  branch: string | null;
  target_role: string | null;
  avatar_url: string | null;
  xp: number;
  streak_count: number;
  consent_share_analytics: boolean;
  onboarding_complete: boolean;
  created_at: string;
  locale: Language;
  interview_language: Language;
  branch_track: string | null;
  is_mentor_verified: boolean;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface ResumeProject {
  name?: string;
  description?: string;
  tech?: string[];
  bullets?: string[];
}

/**
 * Structured project evidence (slice B2).
 *
 * Mirrors ``GET /projects``. One profile per project on the latest resume, with a
 * claim per artefact. ``source`` is the provenance of the claim: ``resume`` when
 * our extractor found it in the uploaded file, ``student`` only after the student
 * confirmed or edited it. The UI must never present a ``resume`` claim as verified.
 */
export type ProjectArtefact =
  | "problem"
  | "architecture"
  | "stack"
  | "database"
  | "apis"
  | "security"
  | "error_handling"
  | "deployment"
  | "testing"
  | "performance"
  | "limitations"
  | "tradeoffs"
  | "future_work";

export interface ProjectClaim {
  text: string;
  source: "resume" | "student" | "inferred" | "empty";
  confidence: "high" | "medium" | "low" | "none";
}

export interface ProjectProfile {
  id: string;
  resume_id: string;
  name: string;
  ordinal: number;
  claims: Partial<Record<ProjectArtefact, ProjectClaim>>;
  artefacts: ProjectArtefact[];
  missing: ProjectArtefact[];
  completeness: number;
  unverified: string[];
  confirmed: boolean;
  confirmed_at: string | null;
  source: "resume" | "student";
  disclaimer: string;
}

export interface ParsedResume {
  full_name?: string;
  email?: string;
  phone?: string;
  links?: string[];
  summary?: string;
  skills?: string[];
  projects?: ResumeProject[];
  experience?: Array<{
    company?: string;
    title?: string;
    bullets?: string[];
  }>;
}

export interface Resume {
  id: string;
  filename: string;
  mime_type: string;
  size_bytes: number;
  status: "parsed" | "needs_review" | "failed";
  used_ocr: boolean;
  pages: number;
  warnings: string[];
  created_at: string;
  raw_text?: string;
  parsed_data?: ParsedResume;
}

export interface Suggestion {
  id: string;
  target_section: string;
  category: string;
  original: string;
  improved: string;
  rationale: string;
  supported: boolean;
  decision: "pending" | "accepted" | "rejected";
}

export interface MissingEvidence {
  item: string;
  reason: string;
}

export interface Analysis {
  id: string;
  resume_id: string;
  target_role: string;
  job_description: string;
  score: number;
  subscores: Record<string, number>;
  suggestions: Suggestion[];
  missing_evidence: MissingEvidence[];
  injection_flags: string[];
  prompt_version: string;
  model: string;
  created_at: string;
}

export interface RubricCriterion {
  key: string;
  label: string;
  weight: number;
  description: string;
}

export interface Rubric {
  version: string;
  label: string;
  criteria: RubricCriterion[];
}

export interface Interview {
  id: string;
  resume_id: string | null;
  role: string;
  status: "active" | "completed" | "abandoned";
  current_round: "project" | "technical" | "hr";
  rubric_version: string;
  prompt_version: string;
  model: string;
  overall_score: number | null;
  duration_seconds: number;
  hint_count: number;
  variance_flag: boolean;
  needs_review: boolean;
  started_at: string;
  completed_at: string | null;
  mode: "text" | "voice";
  language: Language;
  track_slug: string | null;
  scoring_status: "pending" | "queued" | "scored" | "scoring_failed";
  integrity_level: "clean" | "review" | "low_confidence";
  disputed: boolean;
}

/** One section of a planned interview (B1). Empty when the plan flag is off. */
export interface InterviewPlanSection {
  round: "project" | "technical" | "hr";
  dimension: string;
  depth: "easy" | "medium" | "hard";
  question_slots: number;
  goal: string;
}

export type InterviewFocus = "mixed" | "project" | "technical" | "system_design";

/**
 * Why the interviewer asked a follow-up (B3). Present only on probe turns, and only
 * while INTERVIEW_PROBING_ENABLED is on. Never carries a score.
 */
export interface ProbeIntent {
  trigger: string;
  reason: string;
  hypothetical: boolean;
}

export interface InterviewTurn {
  id: string;
  idx: number;
  round: "project" | "technical" | "hr";
  speaker: "interviewer" | "candidate" | "system";
  content: string;
  is_followup: boolean;
  hint_used: boolean;
  created_at: string;
}

export interface InterviewDetail extends Interview {
  /** Declared plan (B1). Empty array unless INTERVIEW_PLAN_ENABLED was on. */
  plan_summary: InterviewPlanSection[];
  rubric_scores: Array<{
    key: string;
    label: string;
    weight: number;
    score: number;
    note: string;
    improvement: string;
  }>;
  feedback: FeedbackSummary & { needs_review?: boolean; spread?: number; samples_used?: number };
  turns: InterviewTurn[];
}

export interface FeedbackSummary {
  summary?: string;
  strengths?: string[];
  improvements?: string[];
  samples_used?: number;
  spread?: number;
  needs_review?: boolean;
  rubric_label?: string;
}

export interface ScoreCriterion {
  key: string;
  label: string;
  weight: number;
  score: number;
  note: string;
  improvement: string;
  evidence?: string;
  low_confidence?: boolean;
}

export interface Feedback {
  interview_id: string;
  overall_score: number | null;
  rubric_version: string;
  criteria: ScoreCriterion[];
  feedback: FeedbackSummary;
  transcript: InterviewTurn[];
  variance_flag: boolean;
  scoring_status: "pending" | "queued" | "scored" | "scoring_failed";
  integrity_level: "clean" | "review" | "low_confidence";
  integrity_message: string;
  disclaimer: string;
  human_review: Array<{
    overall: number | null;
    criteria: ScoreCriterion[];
    comments: string;
    source: string;
    blind: boolean;
  }>;
  // Slice B4 - per-question coaching. Diagnostic only: never part of
  // ``overall_score``, readiness or any aggregate. Empty when the flag is off.
  question_scores?: QuestionScore[];
}

/** What one answer earned or lost, with the quote that justifies it. */
export interface QuestionScore {
  answer_turn_id: string;
  question_turn_id: string | null;
  position: number;
  round: string;
  dimension: string;
  question: string;
  score: number;
  criteria: Array<{ key: string; score: number; quote: string; note: string }>;
  missed: string[];
  model_answer: string;
  // "bank" = reviewed question-bank content, "guidance" = model-written.
  model_answer_source: "bank" | "guidance";
  status: "evaluated" | "failed";
  // Always true. Present so the UI can say so, and so nobody sums these by accident.
  is_coaching_only: boolean;
}

export interface RadarPoint {
  key: string;
  label: string;
  value: number;
}

export interface Badge {
  key: string;
  label: string;
  description: string;
  earned: boolean;
  icon: string;
}

export interface NextAction {
  title: string;
  description: string;
  href: string;
  cta: string;
  kind: string;
}

export interface HistoryItem {
  id: string;
  kind: string;
  title: string;
  subtitle: string;
  score: number | null;
  created_at: string;
}

export interface Dashboard {
  readiness: number;
  readiness_delta: number;
  band: string;
  has_resume: boolean;
  has_interview: boolean;
  radar: RadarPoint[];
  streak: number;
  xp: number;
  level: number;
  level_progress: number;
  badges: Badge[];
  next_action: NextAction;
  history: HistoryItem[];
  placement_date: string | null;
  days_to_placement: number | null;
  resume_score: number | null;
  interview_score: number | null;
  completed_interviews: number;
  total_interviews: number;
  skill_gaps: string[];
}

export interface Usage {
  month: string;
  tokens: number;
  cost_usd: number;
  budget_usd: number;
  remaining_usd: number;
  percent_used: number;
}

export interface HeatmapCell {
  branch: string;
  criterion: string;
  value: number;
  students: number;
}

export interface OfficerOverview {
  kpis: {
    total_students: number;
    active_30d: number;
    resume_uploads: number;
    interviews_completed: number;
    avg_readiness: number;
    placement_date: string | null;
    days_to_placement: number | null;
  };
  heatmap: HeatmapCell[];
  criteria: string[];
  branches: string[];
  funnel: Array<{ stage: string; count: number; percent: number }>;
  weakest_skills: Array<{ skill: string; gap: number; students_affected: number }>;
  cohort_progress: Array<{ week: string; interviews: number; avg_score: number }>;
  batch_comparison: Array<{
    branch: string;
    students: number;
    readiness: number;
    interviews: number;
    resumes: number;
  }>;
  students: Array<{
    id: string;
    display_name: string;
    branch: string | null;
    readiness: number | null;
    interviews: number;
    last_active: string | null;
    consent: boolean;
  }>;
  generated_at: string;
  aggregate_only: boolean;
}

export interface Question {
  id: string;
  college_id: string | null;
  prompt: string;
  ideal_answer: string;
  role: string;
  topic: string;
  difficulty: string;
  key_points: string[];
  is_active: boolean;
  created_at: string;
}

export interface RubricVersion {
  id: string;
  version: string;
  label: string;
  criteria: Array<{ key: string; label: string; weight: number; description: string }>;
  is_active: boolean;
  created_at: string;
}

export interface AdminOverview {
  colleges: number;
  students: number;
  interviews: number;
  usage: Array<{
    college_id: string;
    college_name: string;
    month: string;
    tokens: number;
    cost_usd: number;
    users_billable: number;
  }>;
}

export interface WSEvent {
  type: string;
  [key: string]: unknown;
}

// --------------------------------------------------------------------------- //
// Phase 2 / launch additions
// --------------------------------------------------------------------------- //
export type Language = "en" | "hi" | "bn";

export interface ConsentPurpose {
  granted: boolean;
  version: string;
  updated_at: string | null;
  title: string;
  description: string;
  required: boolean;
  default: boolean;
}

export interface ConsentState {
  purposes: Record<string, ConsentPurpose>;
}

export interface LegalDocument {
  slug: string;
  title: string;
  version: string;
  body_markdown: string;
  draft: boolean;
  requires_legal_review: boolean;
}

export interface Track {
  id: string;
  slug: string;
  name: string;
  description: string;
  branches: string[];
  target_roles: string[];
  dual_track: boolean;
  sub_tracks: Array<{ slug: string; name: string; rounds?: string[] }>;
  round_plan: Array<Record<string, unknown>>;
  project_probe_mode: string;
  roadmap_role_slug: string | null;
  resume_rules: Array<Record<string, unknown>>;
  is_active: boolean;
  rubric_weights: Record<string, number>;
  rubric_variant: string;
  question_set: string;
}

export interface RoadmapTask {
  id: string;
  ord: number;
  phase: string;
  kind: string;
  skill_slug: string;
  title: string;
  detail: string;
  minutes: number;
  due_date: string | null;
  why: string;
  ai_generated: boolean;
  status: "pending" | "done" | "snoozed" | "skipped";
  completed_at: string | null;
}

export interface Roadmap {
  id: string;
  role_slug: string;
  deadline: string | null;
  daily_minutes: number;
  planner_version: string;
  readiness: number;
  confidence: number;
  plan: {
    dropped?: string[];
    notes?: string[];
    phases?: Record<string, [string, string] | null>;
    summary?: string;
    encouragements?: string[];
  };
  tasks: RoadmapTask[];
  skills: Array<{
    slug: string;
    proficiency: number;
    confidence: number;
    claimed_only: boolean;
  }>;
}

export interface RoadmapRole {
  slug: string;
  name: string;
  summary: string;
  role_code: string;
  branches: string[];
  reviewed: boolean;
}

export interface ReviewRequest {
  id: string;
  interview_id: string;
  student_id: string;
  reason: string;
  status: "queued" | "assigned" | "submitted" | "expired" | "cancelled";
  mentor_id: string | null;
  language: string;
  branch: string | null;
  expires_at: string | null;
  submitted_at: string | null;
  student_consent_at: string | null;
  disagreement_flag: boolean;
  student_rating: number | null;
}

export interface MentorReviewView {
  request_id: string;
  interview_id: string;
  student_name: string;
  branch: string | null;
  role: string;
  language: string;
  rubric: {
    version: string;
    criteria: Array<{ key: string; label: string; weight: number; description: string }>;
  };
  transcript: Array<{ idx: number; round: string; speaker: string; content: string }>;
  resume_excerpt: string;
  expires_at: string | null;
}

export interface RevealPayload {
  ai: { overall: number | null; criteria: ScoreCriterion[]; rubric_version: string };
  human: Array<{
    source: string;
    overall: number | null;
    criteria: ScoreCriterion[];
    comments: string;
    created_at: string | null;
  }>;
  disagreement: boolean;
}

export interface PeerRound {
  id: string;
  host_id: string;
  partner_id: string | null;
  status: string;
  track_slug: string;
  language: string;
  cards: Array<{ question: string; intent?: string; difficulty?: string }>;
  rubric_sheet: Array<{ key: string; label: string; weight: number }>;
  host_feedback: Record<string, unknown>;
  partner_feedback: Record<string, unknown>;
  completed_at: string | null;
}

export interface MentorSlot {
  id: string;
  mentor_id: string;
  starts_at: string;
  ends_at: string;
  languages: string[];
  branches: string[];
  is_open: boolean;
}

export interface Booking {
  id: string;
  status: string;
  meeting_url: string;
  starts_at: string | null;
  role: "student" | "mentor";
}

export interface Assessment {
  id: string;
  kind: "aptitude" | "coding";
  mode: "practice" | "assessment";
  title: string;
  description: string;
  duration_minutes: number;
  opens_at: string | null;
  closes_at: string | null;
  negative_marking: number;
  one_at_a_time: boolean;
  allow_back: boolean;
  integrity_enabled: boolean;
  integrity_disclosure: string;
  is_active: boolean;
}

export interface AttemptQuestion {
  id: string;
  section: string;
  topic: string;
  stem: string;
  options: string[];
  kind: string;
}

export interface Attempt {
  attempt_id: string;
  assessment_id: string;
  status: string;
  deadline_at: string | null;
  questions: AttemptQuestion[];
  answers: Record<string, number | string>;
  integrity_level: string;
  integrity_disclosure: string;
}

export interface AttemptResult {
  attempt_id: string;
  status: string;
  score: number;
  max_score: number;
  percent: number;
  per_topic: Record<string, { correct: number; total: number; percent: number }>;
  integrity_level: string;
  needs_review: boolean;
  review: Array<{
    question_id: string;
    stem: string;
    correct: boolean;
    correct_index: number;
  }>;
  disclaimer: string;
}

export interface IntegritySummary {
  level: "clean" | "review" | "low_confidence";
  reasons: string[];
  counts: Record<string, number>;
  message: string;
  contested: boolean;
}

export interface GDSession {
  id: string;
  topic_id: string | null;
  status: string;
  language: string;
  max_turns: number;
  turn_count: number;
  time_limit_seconds: number;
  rubric_scores: ScoreCriterion[];
  overall_score: number | null;
  feedback: FeedbackSummary & { disclaimer?: string };
  transcript: Array<{
    turn: number;
    speaker: string;
    content: string;
    flags?: string[];
    created_at: string;
  }>;
}

export interface GDTopic {
  id: string;
  title: string;
  prompt: string;
  category: string;
  participants: string[];
}

export interface DeliveryMetrics {
  words: number;
  words_per_minute: number;
  filler_count: number;
  filler_rate_per_100_words: number;
  avg_sentence_words: number;
  pause_note: string;
  language: string;
  scored: boolean;
  note: string;
}

export interface VoiceTranscript {
  text: string;
  confidence: number;
  low_confidence_spans: string[];
  language: string;
  audio_retained: boolean;
}


// --- B5: competency-based HR depth -----------------------------------------

export interface Competency {
  key: string;
  label: string;
  goal: string;
  prompts: string[];
}

export interface HrCompetencies {
  competencies: Competency[];
  star_parts: string[];
}

/** One of the student's own STAR stories. Never generated, never scored. */
export interface AnswerStory {
  id: string;
  competency: string;
  competency_label: string;
  title: string;
  situation: string;
  task: string;
  action: string;
  result: string;
  // Which STAR parts the deterministic check could NOT find at the last save.
  star: Record<string, boolean>;
  missing: string[];
  approved: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface StoryLibrary {
  stories: AnswerStory[];
  covered: string[];
  uncovered: string[];
}

export interface StoryInput {
  competency: string;
  title?: string;
  situation?: string;
  task?: string;
  action?: string;
  result?: string;
  approved?: boolean;
}
