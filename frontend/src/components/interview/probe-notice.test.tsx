import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it } from "vitest";

import { ProbeNotice } from "@/components/interview/probe-notice";
import en from "@/messages/en.json";
import type { ProbeIntent } from "@/lib/types";

/**
 * Slice B3 — the "why this follow-up" chip.
 *
 * Two things must stay true in the room: the student is told why a probe was asked, and
 * an invented scenario is unmistakably labelled as hypothetical. The third test is the
 * backward-compatibility guarantee: with no probe intent (flag off, or a pre-B3 server)
 * the component renders nothing at all.
 */
function renderNotice(probe?: ProbeIntent) {
  return render(
    <NextIntlClientProvider locale="en" messages={en}>
      <ProbeNotice probe={probe} />
    </NextIntlClientProvider>,
  );
}

describe("ProbeNotice", () => {
  it("renders nothing when there is no probe intent", () => {
    const { container } = renderNotice(undefined);
    expect(container).toBeEmptyDOMElement();
  });

  it("shows the interviewer's reason so a follow-up never feels arbitrary", () => {
    renderNotice({
      trigger: "metric_credibility",
      reason: "A number was claimed without saying how it was measured.",
      hypothetical: false,
    });
    const reason = screen.getByTestId("probe-reason");
    expect(reason).toHaveTextContent(en.interviews.whyThisFollowUp);
    expect(reason).toHaveTextContent("A number was claimed without saying how it was measured.");
    expect(screen.queryByTestId("hypothetical-badge")).not.toBeInTheDocument();
  });

  it("labels an invented scenario as hypothetical", () => {
    renderNotice({
      trigger: "technical_depth",
      reason: "A technical claim was made without the mechanism behind it.",
      hypothetical: true,
    });
    expect(screen.getByTestId("hypothetical-badge")).toHaveTextContent(
      en.interviews.hypotheticalBadge,
    );
  });

  it("never renders a score, a grade or a classification label", () => {
    const { container } = renderNotice({
      trigger: "quantified_claim",
      reason: "A number was claimed without saying how it was measured.",
      hypothetical: true,
    });
    const text = (container.textContent ?? "").toLowerCase();
    expect(text).not.toMatch(/\b\d+\s*\/\s*10\b/);
    expect(text).not.toContain("quantified_claim");
    expect(text).not.toContain("score");
  });

  it("stays quiet when the intent carries no usable detail", () => {
    const { container } = renderNotice({ trigger: "", reason: "", hypothetical: false });
    expect(container).toBeEmptyDOMElement();
  });
});
