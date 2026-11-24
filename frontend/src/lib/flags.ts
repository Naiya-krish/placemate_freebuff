"use client";

import { create } from "zustand";

import { api } from "@/lib/api";

export type FlagName =
  | "INTEGRITY_ENABLED"
  | "ANALYTICS_ENABLED"
  | "STUDY_ENABLED"
  | "OCR_FALLBACK_ENABLED"
  | "SIGNUP_ENABLED"
  | "I18N_ENABLED"
  | "TRACKS_ENABLED"
  | "ROADMAP_ENABLED"
  | "HUMAN_MOCK_ENABLED"
  | "MENTOR_REVIEW_ENABLED"
  | "PEER_ROUNDS_ENABLED"
  | "LIVE_SESSIONS_ENABLED"
  | "VOICE_ENABLED"
  | "APTITUDE_ENABLED"
  | "CODING_TESTS_ENABLED"
  | "GD_ENABLED"
  | "ASSESSMENT_MODE_ENABLED"
  | "INTEGRITY_SIGNALS_ENABLED"
  | "INTERVIEW_PLAN_ENABLED"
  | "PROJECT_INTERVIEW_ENABLED";

export interface RuntimeConfig {
  app_name: string;
  api_version: string;
  env: string;
  demo_mode: boolean;
  policy_version: string;
  calibration_passed: boolean;
  flags: Record<string, boolean>;
  languages: string[];
  limits: {
    max_upload_mb: number;
    min_group_size: number;
    voice_max_utterance_seconds: number;
    code_max_bytes: number;
    interview_question_seconds: number;
  };
  score_disclaimer: string;
}

interface FlagsState {
  config: RuntimeConfig | null;
  loaded: boolean;
  load: () => Promise<void>;
  enabled: (flag: FlagName) => boolean;
}

/**
 * Runtime feature flags come from `GET /config`, so a flag flipped in the
 * backend takes effect on the next page load without a frontend deploy.
 * Unknown flags default to **off**: a missing config never enables a feature.
 */
export const useFlags = create<FlagsState>((set, get) => ({
  config: null,
  loaded: false,
  load: async () => {
    if (get().loaded) return;
    try {
      const config = await api.get<RuntimeConfig>("/config");
      set({ config, loaded: true });
    } catch {
      set({ loaded: true });
    }
  },
  enabled: (flag) => Boolean(get().config?.flags?.[flag]),
}));

export function useFlag(flag: FlagName): boolean {
  return useFlags((state) => Boolean(state.config?.flags?.[flag]));
}

export const SCORE_DISCLAIMER = "Practice guidance, not a hiring decision.";
