import { describe, expect, it } from "vitest";
import {
  coveredDimensions,
  DIMENSION_LABELS,
  FOCUS_PREVIEWS,
  previewSections,
} from "@/lib/interview-plan";
import type { InterviewFocus } from "@/lib/types";

const FOCUSES: InterviewFocus[] = ["mixed", "project", "technical", "system_design"];

// Mirrors MIN_DIMENSIONS in backend/app/services/interview_planner.py.
const MIN_DIMENSIONS = 4;

describe("interview plan preview", () => {
  it("covers at least four distinct dimensions for every focus", () => {
    for (const focus of FOCUSES) {
      const dimensions = coveredDimensions(previewSections(focus, true));
      expect(dimensions.length, `${focus} coverage`).toBeGreaterThanOrEqual(MIN_DIMENSIONS);
    }
  });

  it("never drops to a single round", () => {
    for (const focus of FOCUSES) {
      const rounds = new Set(previewSections(focus, true).map((s) => s.round));
      expect(rounds.size, `${focus} rounds`).toBeGreaterThan(1);
    }
  });

  it("keeps sections in round order (project before technical before hr)", () => {
    const order: Record<string, number> = { project: 0, technical: 1, hr: 2 };
    for (const focus of FOCUSES) {
      const indexes = previewSections(focus, true).map((s) => order[s.round]);
      expect(indexes, `${focus} ordering`).toEqual([...indexes].sort((a, b) => a - b));
    }
  });

  it("drops project sections when the resume has no projects", () => {
    const withProjects = previewSections("project", true);
    const without = previewSections("project", false);
    expect(withProjects.some((s) => s.dimension.startsWith("project_"))).toBe(true);
    expect(without.some((s) => s.dimension.startsWith("project_"))).toBe(false);
    expect(without.length).toBeLessThan(withProjects.length);
  });

  it("technical focus reaches the engineering dimensions the audit requires", () => {
    const dimensions = new Set(coveredDimensions(previewSections("technical", true)));
    for (const required of ["conceptual", "tradeoffs", "security"] as const) {
      expect(dimensions.has(required), required).toBe(true);
    }
  });

  it("system design focus reaches performance, scalability and system design", () => {
    const dimensions = new Set(coveredDimensions(previewSections("system_design", true)));
    for (const required of ["performance", "scalability", "system_design"] as const) {
      expect(dimensions.has(required), required).toBe(true);
    }
  });

  it("labels every dimension used by a focus", () => {
    for (const focus of FOCUSES) {
      for (const section of FOCUS_PREVIEWS[focus]) {
        expect(DIMENSION_LABELS[section.dimension], section.dimension).toBeTruthy();
      }
    }
  });

  it("falls back to the mixed plan for an unknown focus", () => {
    const unknown = previewSections("unknown" as InterviewFocus, true);
    expect(unknown).toEqual(FOCUS_PREVIEWS.mixed);
  });
});
