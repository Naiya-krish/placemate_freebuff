import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CursorReveal } from "@/components/cursor-reveal";
import { Magnetic } from "@/components/motion/magnetic";
import { TiltCard } from "@/components/motion/tilt-card";
import { ReadinessRing } from "@/components/charts/readiness-ring";

/**
 * These tests pin the part of the interaction layer that must hold for every
 * input device: the accessible text is always present, reduced motion degrades
 * to plain markup, and the readiness ring never shows a misleading number.
 */

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function stubReducedMotion(reduced: boolean) {
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: reduced && query.includes("prefers-reduced-motion"),
    media: query,
    onchange: null,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    addListener: vi.fn(),
    removeListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }));
}

describe("CursorReveal", () => {
  it("renders the base headline for everyone and hides the reveal layer from a11y", () => {
    stubReducedMotion(false);
    render(
      <CursorReveal
        base={<span>Walk into placement season ready.</span>}
        reveal={<span>Score the resume.</span>}
      />,
    );
    expect(screen.getByText("Walk into placement season ready.")).toBeInTheDocument();
    // The second line is decorative; its wrapper must never be announced twice.
    const reveal = screen.getByText("Score the resume.").parentElement;
    expect(reveal).toHaveAttribute("aria-hidden", "true");
  });

  it("still renders both layers when reduced motion is requested", () => {
    stubReducedMotion(true);
    render(<CursorReveal base={<span>Base line</span>} reveal={<span>Reveal line</span>} />);
    expect(screen.getByText("Base line")).toBeInTheDocument();
    expect(screen.getByText("Reveal line")).toBeInTheDocument();
  });
});

describe("Magnetic", () => {
  it("renders a plain wrapper (no motion props) under reduced motion", () => {
    stubReducedMotion(true);
    render(
      <Magnetic>
        <button type="button">Start free</button>
      </Magnetic>,
    );
    const button = screen.getByRole("button", { name: "Start free" });
    expect(button).toBeInTheDocument();
    // The reduced-motion branch is a plain div, so no transform style is applied.
    expect(button.parentElement?.getAttribute("style")).toBeFalsy();
  });
});

describe("TiltCard", () => {
  it("renders its children unchanged under reduced motion", () => {
    stubReducedMotion(true);
    render(
      <TiltCard className="surface-card">
        <p>Preview card</p>
      </TiltCard>,
    );
    expect(screen.getByText("Preview card")).toBeInTheDocument();
  });
});

describe("ReadinessRing", () => {
  it("always shows the real score, even before the arc animates", () => {
    stubReducedMotion(true);
    render(<ReadinessRing score={78} label="Readiness" />);
    // A paused animation must never make 78 look like 0.
    expect(screen.getByText("78")).toBeInTheDocument();
    expect(screen.getByLabelText("Readiness: 78 out of 100")).toBeInTheDocument();
  });

  it("clamps out-of-range scores in the label", () => {
    stubReducedMotion(true);
    render(<ReadinessRing score={140} label="Readiness" />);
    expect(screen.getByLabelText("Readiness: 100 out of 100")).toBeInTheDocument();
  });
});
