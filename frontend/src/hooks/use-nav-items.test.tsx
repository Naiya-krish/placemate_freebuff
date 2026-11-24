import { renderHook } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it } from "vitest";
import en from "@/messages/en.json";
import { mobileNavItems, useNavItems } from "@/hooks/use-nav-items";
import { useFlags } from "@/lib/flags";
import type { Role } from "@/lib/types";

function wrapper({ children }: { children: ReactNode }) {
  return (
    <NextIntlClientProvider locale="en" messages={en}>
      {children}
    </NextIntlClientProvider>
  );
}

function setFlags(flags: Record<string, boolean>) {
  useFlags.setState({
    config: { flags } as unknown as ReturnType<typeof useFlags.getState>["config"],
  });
}

function hrefs(role: Role) {
  return renderHook(() => useNavItems(role), { wrapper }).result.current.map((i) => i.href);
}

const ALL_OFF = {};
const ALL_ON = {
  ROADMAP_ENABLED: true,
  TRACKS_ENABLED: true,
  HUMAN_MOCK_ENABLED: true,
  PEER_ROUNDS_ENABLED: true,
  LIVE_SESSIONS_ENABLED: true,
  APTITUDE_ENABLED: true,
  CODING_TESTS_ENABLED: true,
  GD_ENABLED: true,
  MENTOR_REVIEW_ENABLED: true,
  PROJECT_INTERVIEW_ENABLED: true,
};

describe("useNavItems", () => {
  beforeEach(() => setFlags(ALL_OFF));

  it("gives students the ungated destinations with every flag off", () => {
    expect(hrefs("student")).toEqual([
      "/dashboard",
      "/dashboard/resume",
      "/dashboard/interviews",
      "/settings/privacy",
      "/settings",
    ]);
  });

  it("adds every gated destination when its flag is on", () => {
    setFlags(ALL_ON);
    const student = hrefs("student");
    for (const href of [
      "/dashboard/roadmap",
      "/dashboard/tracks",
      "/dashboard/reviews",
      "/dashboard/peer",
      "/dashboard/sessions",
      "/dashboard/tests",
      "/dashboard/discussion",
      "/dashboard/projects",
    ]) {
      expect(student, href).toContain(href);
    }
  });

  it("hides the projects page until PROJECT_INTERVIEW_ENABLED is on", () => {
    // B2 ships dark: the route exists but the nav must not advertise it.
    expect(hrefs("student")).not.toContain("/dashboard/projects");
    setFlags({ PROJECT_INTERVIEW_ENABLED: true });
    expect(hrefs("student")).toContain("/dashboard/projects");
  });

  it("hides a destination when only its flag is off", () => {
    setFlags({ ...ALL_ON, ROADMAP_ENABLED: false });
    expect(hrefs("student")).not.toContain("/dashboard/roadmap");
    // Everything else stays reachable.
    expect(hrefs("student")).toContain("/dashboard/tracks");
  });

  it("gives officer and admin only their own console", () => {
    expect(hrefs("officer")).toEqual(["/officer", "/settings"]);
    expect(hrefs("admin")).toEqual(["/admin", "/officer", "/settings"]);
  });

  it("hides the mentor console when mentor review is off", () => {
    expect(hrefs("mentor")).toEqual(["/settings"]);
    setFlags(ALL_ON);
    expect(hrefs("mentor")).toContain("/mentor");
  });

  it("keeps the mobile bar to five entries at most", () => {
    setFlags(ALL_ON);
    const items = renderHook(() => useNavItems("student"), { wrapper }).result.current;
    const mobile = mobileNavItems(items);
    expect(mobile.length).toBeLessThanOrEqual(5);
    expect(mobile.length).toBeGreaterThan(0);
  });
});
