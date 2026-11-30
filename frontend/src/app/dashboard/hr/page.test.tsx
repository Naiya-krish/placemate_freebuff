import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import en from "@/messages/en.json";
import type { AnswerStory, HrCompetencies, StoryLibrary } from "@/lib/types";

/**
 * `/dashboard/hr` (slice B5).
 *
 * The page has to be honest in three ways: it shows the taxonomy the interview plans
 * from, it reports an incomplete story as incomplete instead of hiding it, and it never
 * invents a competency or a story. These tests drive the real component with a stubbed
 * API, and one of them reads the source because a mocked shell cannot reveal a double
 * mount (the B2 regression).
 */

const mockUseRequireAuth = vi.fn();

vi.mock("@/hooks/use-session", () => ({
  useRequireAuth: () => mockUseRequireAuth(),
}));

const apiMock = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  delete: vi.fn(),
}));

vi.mock("@/lib/api", () => ({ api: apiMock }));

// The page body is what B5 adds. `AppShell` chrome is covered by the navigation tests.
vi.mock("@/components/app-shell", () => ({
  PageHeading: ({ title, subtitle }: { title: string; subtitle?: string }) => (
    <header>
      <h1>{title}</h1>
      {subtitle ? <p>{subtitle}</p> : null}
    </header>
  ),
  ErrorState: ({ message, onRetry }: { message: string; onRetry?: () => void }) => (
    <div role="alert">
      {message}
      {onRetry ? (
        <button type="button" onClick={onRetry}>
          Retry
        </button>
      ) : null}
    </div>
  ),
}));

import HrDepthPage from "@/app/dashboard/hr/page";

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return (
    <NextIntlClientProvider locale="en" messages={en}>
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    </NextIntlClientProvider>
  );
}

const COMPETENCIES: HrCompetencies = {
  star_parts: ["situation", "task", "action", "result"],
  competencies: [
    { key: "ownership", label: "Ownership and accountability", goal: "Owned an outcome", prompts: [] },
    { key: "teamwork", label: "Collaboration and conflict", goal: "Handled a disagreement", prompts: [] },
  ],
};

function story(overrides: Partial<AnswerStory> = {}): AnswerStory {
  return {
    id: "s1",
    competency: "teamwork",
    competency_label: "Collaboration and conflict",
    title: "The demo week",
    situation: "Our demo was two days away.",
    task: "",
    action: "I split the work.",
    result: "",
    star: { situation: true, task: false, action: true, result: false },
    missing: ["result"],
    approved: false,
    created_at: "2026-11-30T00:00:00Z",
    updated_at: "2026-11-30T00:00:00Z",
    ...overrides,
  } as AnswerStory;
}

function library(stories: AnswerStory[]): StoryLibrary {
  const covered = Array.from(new Set(stories.map((s) => s.competency)));
  const all = COMPETENCIES.competencies.map((c) => c.key);
  return { stories, covered, uncovered: all.filter((k) => !covered.includes(k)) } as StoryLibrary;
}

function routeGet() {
  apiMock.get.mockImplementation((path: string) =>
    path === "/hr/competencies" ? Promise.resolve(COMPETENCIES) : Promise.resolve(library([])),
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  mockUseRequireAuth.mockReturnValue({ user: { id: "u1", role: "student" }, ready: true });
});

describe("HrDepthPage", () => {
  it("does not mount the app shell itself", async () => {
    const { readFileSync } = await import("node:fs");
    const { join } = await import("node:path");
    const source = readFileSync(join(process.cwd(), "src/app/dashboard/hr/page.tsx"), "utf8");
    const jsx = source.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "");
    expect(jsx).not.toMatch(/<AppShell\b/);
  });

  it("lists the competencies the interview plans from, with coverage", async () => {
    routeGet();
    render(<HrDepthPage />, { wrapper });
    expect(await screen.findByText("Ownership and accountability")).toBeInTheDocument();
    expect(screen.getByText("Collaboration and conflict")).toBeInTheDocument();
    expect(screen.getByText("0/2")).toBeInTheDocument();
  });

  it("shows an incomplete draft as missing its result, not as complete", async () => {
    apiMock.get.mockImplementation((path: string) =>
      path === "/hr/competencies"
        ? Promise.resolve(COMPETENCIES)
        : Promise.resolve(library([story()])),
    );
    render(<HrDepthPage />, { wrapper });
    const item = await screen.findByTestId("story-item");
    expect(item).toHaveTextContent(`${en.hr.missing}: result`);
    expect(screen.queryByText(en.hr.complete)).not.toBeInTheDocument();
  });

  it("shows a complete story as complete", async () => {
    apiMock.get.mockImplementation((path: string) =>
      path === "/hr/competencies"
        ? Promise.resolve(COMPETENCIES)
        : Promise.resolve(library([story({ result: "We shipped on time.", missing: [] })])),
    );
    render(<HrDepthPage />, { wrapper });
    expect(await screen.findByText(en.hr.complete)).toBeInTheDocument();
  });

  it("saves only the student's own words for the chosen competency", async () => {
    routeGet();
    apiMock.post.mockResolvedValue(story());
    render(<HrDepthPage />, { wrapper });

    fireEvent.click(await screen.findByText("Collaboration and conflict"));
    const areas = screen.getAllByRole("textbox");
    // title, situation, task, action, result — fill situation and action only.
    fireEvent.change(areas[1], { target: { value: "Our demo was two days away." } });
    fireEvent.change(areas[3], { target: { value: "I split the work." } });
    fireEvent.click(screen.getByRole("button", { name: en.hr.save }));

    await waitFor(() =>
      expect(apiMock.post).toHaveBeenCalledWith("/hr/stories", {
        competency: "teamwork",
        title: "",
        situation: "Our demo was two days away.",
        task: "",
        action: "I split the work.",
        result: "",
      }),
    );
  });

  it("deletes a story by id", async () => {
    apiMock.get.mockImplementation((path: string) =>
      path === "/hr/competencies"
        ? Promise.resolve(COMPETENCIES)
        : Promise.resolve(library([story()])),
    );
    apiMock.delete.mockResolvedValue(undefined);
    render(<HrDepthPage />, { wrapper });
    await screen.findByTestId("story-item");
    fireEvent.click(screen.getByRole("button", { name: en.hr.delete }));
    await waitFor(() => expect(apiMock.delete).toHaveBeenCalledWith("/hr/stories/s1"));
  });

  it("shows an error state, not an empty list, when the API fails", async () => {
    apiMock.get.mockRejectedValue(new Error("boom"));
    render(<HrDepthPage />, { wrapper });
    expect(await screen.findByRole("alert")).toHaveTextContent(en.hr.unavailable);
  });
});
