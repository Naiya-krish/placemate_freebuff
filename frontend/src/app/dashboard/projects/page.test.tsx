import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import en from "@/messages/en.json";
import type { ProjectProfile } from "@/lib/types";

/**
 * `/dashboard/projects` (slice B2).
 *
 * The page's whole job is honesty: show what the resume claimed, mark it
 * unconfirmed until the student confirms it, and never invent a project or a
 * number. These tests drive the real component with a stubbed API.
 */

const mockUseRequireAuth = vi.fn();

vi.mock("@/hooks/use-session", () => ({
  useRequireAuth: () => mockUseRequireAuth(),
}));

const apiMock = vi.hoisted(() => ({
  projects: vi.fn(),
  confirmProject: vi.fn(),
  deleteProject: vi.fn(),
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, phase2Api: apiMock };
});

vi.mock("@/lib/flags", () => ({
  useFlag: () => true,
}));

// The page body is what B2 adds. ``AppShell`` (chrome, router, sidebar) is covered by
// the navigation tests; stubbing it keeps this suite about project evidence.
vi.mock("@/components/app-shell", () => ({
  AppShell: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  PageHeading: ({ title, subtitle }: { title: string; subtitle?: string }) => (
    <header>
      <h1>{title}</h1>
      {subtitle ? <p>{subtitle}</p> : null}
    </header>
  ),
  FullPageLoader: ({ label }: { label: string }) => <p role="status">{label}</p>,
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

import ProjectsPage from "@/app/dashboard/projects/page";

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return (
    <NextIntlClientProvider locale="en" messages={en}>
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    </NextIntlClientProvider>
  );
}

function profile(overrides: Partial<ProjectProfile> = {}): ProjectProfile {
  return {
    id: "p1",
    name: "CampusRide",
    ordinal: 0,
    claims: {
      architecture: { text: "A FastAPI monolith", source: "resume", confidence: "medium" },
    },
    artefacts: ["architecture"],
    missing: ["database", "deployment"],
    completeness: 0.5,
    unverified: [],
    confirmed: false,
    confirmed_at: null,
    source: "resume",
    disclaimer: "Practice guidance, not a hiring decision.",
    ...overrides,
  } as ProjectProfile;
}

beforeEach(() => {
  vi.clearAllMocks();
  mockUseRequireAuth.mockReturnValue({
    user: { id: "u1", name: "Aarav", role: "student" } as never,
    ready: true,
  });
});

describe("ProjectsPage", () => {
  it("does not mount the app shell itself", async () => {
    // Regression: the page used to wrap its body in <AppShell> while
    // app/dashboard/layout.tsx already does, so a real browser rendered two headers
    // and four navs (a doubled "PlaceMate" band). The layout owns the shell; this
    // page renders a body only. This test reads the source of the page component,
    // because the shell is mocked for every other test in this file and a mocked
    // shell can never reveal a double mount.
    const { readFileSync } = await import("node:fs");
    const { join } = await import("node:path");
    const source = readFileSync(join(process.cwd(), "src/app/dashboard/projects/page.tsx"), "utf8");
    // Strip comments: the page's own docblock names AppShell precisely to forbid it.
    const jsx = source.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "");
    expect(jsx).not.toMatch(/<AppShell\b/);
    // The layout is what must provide it.
    const layout = readFileSync(join(process.cwd(), "src/app/dashboard/layout.tsx"), "utf8");
    expect(layout).toMatch(/<AppShell\b/);
  });

  it("renders one card per project with the real artefact text", async () => {
    apiMock.projects.mockResolvedValue([
      profile(),
      profile({ id: "p2", name: "InsightBoard", claims: {}, artefacts: [], completeness: 0 }),
    ]);
    render(<ProjectsPage />, { wrapper });

    await screen.findAllByText("CampusRide");
    expect(screen.getAllByText("InsightBoard").length).toBeGreaterThan(0);
    // What the resume said is shown verbatim, attributed to the resume.
    expect(screen.getByText("A FastAPI monolith")).toBeInTheDocument();
    expect(screen.getAllByText(en.projects.sourceResume).length).toBeGreaterThan(0);
  });

  it("marks an unconfirmed project and offers confirmation", async () => {
    apiMock.projects.mockResolvedValue([profile()]);
    render(<ProjectsPage />, { wrapper });
    expect(await screen.findByText(en.projects.unconfirmedBadge)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: new RegExp(en.projects.confirm) })).toBeEnabled();
  });

  it("confirms a project and refreshes the list", async () => {
    apiMock.projects.mockResolvedValue([profile()]);
    apiMock.confirmProject.mockResolvedValue(profile({ confirmed: true }));
    render(<ProjectsPage />, { wrapper });

    const confirm = await screen.findByRole("button", {
      name: new RegExp(en.projects.confirm),
    });
    await fireEvent.click(confirm);
    await waitFor(() => expect(apiMock.confirmProject).toHaveBeenCalledWith("p1", {}));
    // Refetch after success, so the badge reflects the server, not local optimism.
    await waitFor(() => expect(apiMock.projects).toHaveBeenCalledTimes(2));
  });

  it("sends edited claim text and nothing else", async () => {
    apiMock.projects.mockResolvedValue([profile()]);
    apiMock.confirmProject.mockResolvedValue(profile({ confirmed: true }));
    render(<ProjectsPage />, { wrapper });

    fireEvent.click(
      await screen.findByRole("button", { name: new RegExp(en.projects.editClaims) }),
    );
    const area = screen.getByLabelText(en.projects.artefactLabels.architecture);
    fireEvent.change(area, { target: { value: "Two FastAPI services" } });
    fireEvent.click(screen.getByRole("button", { name: new RegExp(en.projects.saveAndConfirm) }));

    await waitFor(() =>
      expect(apiMock.confirmProject).toHaveBeenCalledWith("p1", {
        architecture: { text: "Two FastAPI services" },
      }),
    );
  });

  it("deletes a project only through the real endpoint", async () => {
    apiMock.projects.mockResolvedValue([profile()]);
    apiMock.deleteProject.mockResolvedValue({ status: "deleted" });
    render(<ProjectsPage />, { wrapper });

    fireEvent.click(await screen.findByTitle(en.projects.delete));
    await waitFor(() => expect(apiMock.deleteProject).toHaveBeenCalledWith("p1"));
  });

  it("shows the no-resume empty state on a 404 instead of an error", async () => {
    const { ApiError } = await import("@/lib/api");
    apiMock.projects.mockRejectedValue(new ApiError("Upload a resume first", 404));
    render(<ProjectsPage />, { wrapper });
    expect(await screen.findByText(en.projects.noResumeTitle)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: en.projects.noResumeAction })).toHaveAttribute(
      "href",
      "/dashboard/resume",
    );
  });

  it("shows a retryable error state for a real failure", async () => {
    const { ApiError } = await import("@/lib/api");
    // ``mockRejectedValueOnce`` would be consumed by the automatic retry; a stream
    // of failures models a genuinely down API, which must reach the student.
    apiMock.projects.mockRejectedValue(new ApiError("Server exploded", 500));
    render(<ProjectsPage />, { wrapper });
    // One retry, then the student sees the real failure - a swallowed error is worse
    // than a visible one.
    expect(await screen.findByText(/Server exploded/, {}, { timeout: 4000 })).toBeInTheDocument();
  });

  it("shows the empty state when the API returns no projects", async () => {
    apiMock.projects.mockResolvedValue([]);
    render(<ProjectsPage />, { wrapper });
    expect(await screen.findByText(en.projects.empty)).toBeInTheDocument();
  });

  it("surfaces a failed confirmation to the student", async () => {
    const { ApiError } = await import("@/lib/api");
    apiMock.projects.mockResolvedValue([profile()]);
    apiMock.confirmProject.mockRejectedValue(new ApiError("Unknown artefact", 422));
    render(<ProjectsPage />, { wrapper });

    fireEvent.click(await screen.findByRole("button", { name: new RegExp(en.projects.confirm) }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Unknown artefact");
  });

  it("labels an inferred claim as a weak match, not as a fact", async () => {
    apiMock.projects.mockResolvedValue([
      profile({
        claims: {
          architecture: { text: "Maybe a monolith", source: "inferred", confidence: "medium" },
        },
      }),
    ]);
    render(<ProjectsPage />, { wrapper });
    expect(await screen.findByText(en.projects.inferredBadge)).toBeInTheDocument();
  });

  it("never renders a score without the practice disclaimer", async () => {
    apiMock.projects.mockResolvedValue([profile()]);
    render(<ProjectsPage />, { wrapper });
    await screen.findByText("CampusRide");
    expect(screen.getByText(en.phase2.disclaimer)).toBeInTheDocument();
  });
});
