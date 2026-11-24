"use client";

import { useAuthStore } from "@/lib/auth-store";
import type { AuthResponse, Feedback, ProjectProfile, User } from "@/lib/types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1").replace(
  /\/$/,
  "",
);
export const WS_URL = (process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000/api/v1").replace(
  /\/$/,
  "",
);
export const DEMO_MODE = process.env.NEXT_PUBLIC_DEMO_MODE !== "false";

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(message: string, status: number, code = "error") {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

let refreshInFlight: Promise<boolean> | null = null;

export function refreshSession(): Promise<boolean> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    try {
      const response = await fetch(`${API_URL}/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
      });
      if (!response.ok) return false;
      const data = (await response.json()) as AuthResponse;
      useAuthStore.getState().setSession(data.access_token, data.user);
      return true;
    } catch {
      return false;
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
}

export async function fetchCurrentUser(): Promise<User | null> {
  try {
    return await api.get<User>("/auth/me");
  } catch {
    return null;
  }
}

interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  auth?: boolean;
  raw?: boolean;
}

export async function apiFetch<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { body, auth = true, raw = false, headers, ...rest } = options;
  return request<T>(path, { ...rest, headers, body, auth, raw }, true);
}

async function request<T>(path: string, options: RequestOptions, retry: boolean): Promise<T> {
  const token = useAuthStore.getState().accessToken;
  const headers = new Headers(options.headers);
  if (options.auth !== false && token) headers.set("Authorization", `Bearer ${token}`);
  let body: BodyInit | undefined;
  if (options.body instanceof FormData) {
    body = options.body;
  } else if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(options.body);
  }
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers,
      body,
      credentials: "include",
    });
  } catch {
    throw new ApiError(
      "Cannot reach the PlaceMate API. Check that the backend is running.",
      0,
      "network_error",
    );
  }

  if (response.status === 401 && retry && !path.startsWith("/auth/")) {
    const refreshed = await refreshSession();
    if (refreshed) return request<T>(path, options, false);
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    let code = "error";
    try {
      const payload = (await response.json()) as { detail?: string; code?: string };
      detail = payload.detail || detail;
      code = payload.code || code;
    } catch {
      /* non-JSON error */
    }
    throw new ApiError(detail, response.status, code);
  }

  if (response.status === 204) return undefined as T;
  if (options.raw) return (await response.blob()) as T;
  return (await response.json()) as T;
}

export const api = {
  get: <T>(path: string) => apiFetch<T>(path),
  post: <T>(path: string, body?: unknown) => apiFetch<T>(path, { method: "POST", body }),
  patch: <T>(path: string, body?: unknown) => apiFetch<T>(path, { method: "PATCH", body }),
  put: <T>(path: string, body?: unknown) => apiFetch<T>(path, { method: "PUT", body }),
  delete: <T>(path: string, body?: unknown) => apiFetch<T>(path, { method: "DELETE", body }),
  upload: <T>(path: string, form: FormData) => apiFetch<T>(path, { method: "POST", body: form }),
  blob: (path: string) => apiFetch<Blob>(path, { raw: true }),
};

export async function login(email: string, password: string): Promise<AuthResponse> {
  return apiFetch<AuthResponse>("/auth/login", {
    method: "POST",
    body: { email, password },
    auth: false,
  });
}

export async function demoLogin(role: "student" | "officer" | "admin"): Promise<AuthResponse> {
  return apiFetch<AuthResponse>(`/auth/demo-login?role=${role}`, {
    method: "POST",
    auth: false,
  });
}

export async function logout(): Promise<void> {
  try {
    await apiFetch<void>("/auth/logout", { method: "POST", auth: false });
  } finally {
    useAuthStore.getState().clear();
  }
}

// --------------------------------------------------------------------------- //
// Phase 2 endpoints. Thin typed wrappers so pages never hand-write URLs.
// --------------------------------------------------------------------------- //
import type {
  Assessment,
  Attempt,
  AttemptResult,
  Booking,
  ConsentState,
  DeliveryMetrics,
  GDSession,
  GDTopic,
  IntegritySummary,
  Language,
  LegalDocument,
  MentorReviewView,
  MentorSlot,
  PeerRound,
  RevealPayload,
  ReviewRequest,
  Roadmap,
  RoadmapRole,
  Track,
  VoiceTranscript,
} from "@/lib/types";

export const phase2Api = {
  consent: () => api.get<ConsentState>("/consent"),
  setConsent: (purpose: string, granted: boolean) =>
    api.post<ConsentState>("/consent", { purpose, granted }),
  consentHistory: () => api.get<Array<Record<string, unknown>>>("/privacy/consent-history"),
  exportData: () => api.get<Record<string, unknown>>("/privacy/export"),
  legal: () => api.get<LegalDocument[]>("/legal"),
  legalDoc: (slug: string) => api.get<LegalDocument>(`/legal/${slug}`),
  declareAge: (date_of_birth: string, guardian_consent = false) =>
    api.post<ConsentState>("/consent/age", { date_of_birth, guardian_consent }),
  feedback: (kind: string, message: string, page: string) =>
    api.post<{ status: string }>("/feedback", { kind, message, page }),

  tracks: () => api.get<Track[]>("/tracks"),
  recommendedTrack: () => api.get<Track | null>("/tracks/recommended"),
  selectTrack: (slug: string, sub_track?: string) =>
    api.post<Track>("/tracks/select", { slug, sub_track }),
  bridgeResume: (resume_id: string, track_slug: string, target_role: string) =>
    api.post<Record<string, unknown>>("/tracks/bridge-resume", {
      resume_id,
      track_slug,
      target_role,
    }),

  roadmapRoles: () => api.get<RoadmapRole[]>("/roadmap/roles"),
  roadmap: () => api.get<Roadmap | null>("/roadmap"),
  generateRoadmap: (body: {
    role_slug?: string | null;
    daily_minutes?: number;
    deadline?: string | null;
  }) => api.post<Roadmap>("/roadmap", body),
  replan: () => api.post<Roadmap>("/roadmap/replan"),
  updateTask: (taskId: string, status: string, snooze_days = 1) =>
    api.patch<{ id: string; status: string }>(`/roadmap/tasks/${taskId}`, {
      status,
      snooze_days,
    }),

  reviewsMine: () => api.get<ReviewRequest[]>("/reviews/mine"),
  requestReview: (interview_id: string, share_consent = true) =>
    api.post<ReviewRequest>("/reviews/request", {
      interview_id,
      reason: "requested",
      share_consent,
    }),
  reveal: (id: string) => api.get<RevealPayload>(`/reviews/${id}/reveal`),
  rateReview: (id: string, usefulness: number, comment = "") =>
    api.post<{ status: string }>(`/reviews/${id}/rating`, { usefulness, comment }),
  reviewQueue: () =>
    api.get<{ queued: number; mentors: number; estimated_wait_hours: number | null }>(
      "/reviews/queue",
    ),

  mentorQueue: () => api.get<ReviewRequest[]>("/mentor/reviews"),
  mentorReview: (id: string) => api.get<MentorReviewView>(`/mentor/reviews/${id}`),
  submitBlindScore: (
    id: string,
    criteria: Array<{ key: string; score: number; note: string }>,
    comments: string,
  ) => api.post<{ status: string }>(`/mentor/reviews/${id}/score`, { criteria, comments }),
  mentorProfile: () => api.get<Record<string, unknown> | null>("/mentors/me"),
  applyMentor: (body: Record<string, unknown>) =>
    api.post<Record<string, unknown>>("/mentors/apply", body),
  acceptConduct: (version = "2026-01") =>
    api.post<Record<string, unknown>>("/mentors/conduct", { version }),
  calibrate: (answers: Array<Record<string, unknown>>) =>
    api.post<{ agreement: number; passed: boolean; message: string }>("/mentors/calibration", {
      answers,
    }),

  peerInvite: (partner_email: string, track_slug = "swe", language = "en") =>
    api.post<PeerRound>("/peer/invite", { partner_email, track_slug, language }),
  peerMatch: (track_slug = "swe", language = "en") =>
    api.post<PeerRound>("/peer/match", { track_slug, language }),
  peerMine: () => api.get<PeerRound[]>("/peer/mine"),
  peerFeedback: (
    id: string,
    ratings: Array<{ key: string; score: number; note: string }>,
    comment: string,
  ) => api.post<PeerRound>(`/peer/${id}/feedback`, { ratings, comment }),

  slots: () => api.get<MentorSlot[]>("/slots"),
  createSlot: (starts_at: string, minutes = 45) =>
    api.post<MentorSlot>("/slots", { starts_at, minutes }),
  book: (slot_id: string, timezone: string) =>
    api.post<{ id: string; status: string; meeting_url: string }>("/bookings", {
      slot_id,
      timezone,
    }),
  bookings: () => api.get<Booking[]>("/bookings/mine"),
  cancelBooking: (id: string, reason = "") =>
    api.post<{ status: string }>(`/bookings/${id}/cancel?reason=${encodeURIComponent(reason)}`),
  reportUser: (reported_id: string, reason: string, detail = "") =>
    api.post<{ id: string }>("/reports", { reported_id, reason, detail, session_kind: "peer" }),

  assessments: () => api.get<Assessment[]>("/assessments/available"),
  startAttempt: (assessmentId: string) => api.post<Attempt>(`/assessments/${assessmentId}/attempt`),
  acceptIntegrity: (assessmentId: string) =>
    api.post<Assessment>(`/assessments/${assessmentId}/consent`, { version: "2026-01" }),
  answerAttempt: (
    attemptId: string,
    question_id: string,
    answer: number | string,
    signals?: Record<string, unknown>,
  ) =>
    api.post<{ saved: boolean }>(`/attempts/${attemptId}/answer`, {
      question_id,
      answer,
      signals,
    }),
  submitAttempt: (attemptId: string) => api.post<AttemptResult>(`/attempts/${attemptId}/submit`),
  codeProblems: () => api.get<Array<Record<string, unknown>>>("/coding/problems"),
  runCode: (body: {
    problem_id: string;
    language: "python" | "java" | "cpp";
    source: string;
    is_submission?: boolean;
    attempt_id?: string;
  }) =>
    api.post<{
      verdict: string;
      passed: number;
      total: number;
      runtime_ms: number;
      output: string;
      error: string;
      visible_cases: Array<Record<string, unknown>>;
    }>("/coding/run", body),

  integrityInterview: (id: string) => api.get<IntegritySummary>(`/integrity/interviews/${id}`),
  contestIntegrity: (id: string, explanation: string) =>
    api.post<{ status: string }>(`/integrity/interviews/${id}/contest`, { explanation }),
  accommodations: () =>
    api.get<{ signals: string[]; available: string[]; note: string }>("/integrity/accommodations"),
  setAccommodations: (signals: string[]) =>
    api.put<{ signals: string[] }>("/integrity/accommodations", { signals }),

  gdTopics: () => api.get<GDTopic[]>("/gd/topics"),
  gdStart: (topic_id?: string, language: Language = "en") =>
    api.post<GDSession>("/gd", { topic_id, language }),
  gdTurn: (id: string, message: string) => api.post<GDSession>(`/gd/${id}/turn`, { message }),
  gdEnd: (id: string) => api.post<GDSession>(`/gd/${id}/end`),
  gdMine: () => api.get<Array<Record<string, unknown>>>("/gd/mine"),

  speak: async (text: string, language: Language = "en"): Promise<Blob> => {
    const token = useAuthStore.getState().accessToken;
    const response = await fetch(`${API_URL}/voice/speak`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ text, language }),
    });
    if (!response.ok) throw new ApiError("Could not load the question audio", response.status);
    return response.blob();
  },
  transcribe: async (
    audio: Blob,
    language: Language = "en",
    durationSeconds = 0,
  ): Promise<VoiceTranscript> => {
    const form = new FormData();
    form.append("file", audio, "answer.webm");
    return api.upload<VoiceTranscript>(
      `/voice/transcribe?language=${language}&duration_seconds=${Math.round(durationSeconds)}`,
      form,
    );
  },
  delivery: (text: string, language: Language = "en") =>
    api.post<DeliveryMetrics>("/voice/delivery", { text, language }),

  // --- B2: structured project evidence -----------------------------------
  // Every route is gated by PROJECT_INTERVIEW_ENABLED server-side (404 when off).
  projects: () => api.get<ProjectProfile[]>("/projects"),
  syncProjects: () => api.post<ProjectProfile[]>("/projects/sync"),
  project: (id: string) => api.get<ProjectProfile>(`/projects/${id}`),
  confirmProject: (
    id: string,
    claims: Partial<Record<string, { text: string }>>,
    confirm = true,
  ) => api.post<ProjectProfile>(`/projects/${id}/confirm`, { claims, confirm }),
  deleteProject: (id: string) => api.delete<{ status: string }>(`/projects/${id}`),
};

export async function submitDispute(interviewId: string, reason: string) {
  return api.post<{ id: string; status: string; message: string }>(
    `/interviews/${interviewId}/dispute`,
    { reason },
  );
}

export async function completeInterview(interviewId: string) {
  return api.post<Feedback>(`/interviews/${interviewId}/complete`);
}

export async function updatePreferences(body: {
  locale?: string;
  interview_language?: string;
  notifications?: Record<string, boolean>;
}) {
  return api.patch<User>("/auth/preferences", body);
}
