import { render, screen } from "@testing-library/react";
import { fireEvent } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it } from "vitest";

import { QuestionCoaching } from "@/components/interview/question-coaching";
import en from "@/messages/en.json";
import type { QuestionScore } from "@/lib/types";

/**
 * Slice B4 â€” per-question coaching.
 *
 * The tests defend the promises that matter to a student: coaching is clearly not the
 * score, every criterion is backed by a quote, generated guidance is labelled, and a
 * report with no coaching is byte-for-byte the old report.
 */
function item(overrides: Partial<QuestionScore> = {}): QuestionScore {
  return {
    answer_turn_id: "a1",
    question_turn_id: "q1",
    position: 1,
    round: "technical",
    dimension: "database_design",
    question: "What index did you add to the feed query?",
    score: 62,
    criteria: [
      {
        key: "technical_correctness",
        score: 6,
        quote: "I added a composite index on (user_id, created_at)",
        note: "The mechanism is right but the column order is unexplained.",
      },
    ],
    missed: ["the column order, and why it matters"],
    model_answer: "A composite index on (user_id, created_at) matching the filter order.",
    model_answer_source: "guidance",
    status: "evaluated",
    is_coaching_only: true,
    ...overrides,
  };
}

function renderCoaching(items?: QuestionScore[]) {
  return render(
    <NextIntlClientProvider locale="en" messages={en}>
      <QuestionCoaching items={items} />
    </NextIntlClientProvider>,
  );
}

describe("QuestionCoaching", () => {
  it("renders nothing when there is no coaching", () => {
    const { container } = renderCoaching(undefined);
    expect(container).toBeEmptyDOMElement();
  });

  it("renders nothing for an empty list", () => {
    const { container } = renderCoaching([]);
    expect(container).toBeEmptyDOMElement();
  });

  it("says plainly that this is coaching and not the score", () => {
    renderCoaching([item()]);
    expect(screen.getByText(en.feedback.coachingTitle)).toBeInTheDocument();
    expect(screen.getByText(en.feedback.coachingHint)).toBeInTheDocument();
    expect(screen.getByText(en.feedback.coachingOnly)).toBeInTheDocument();
  });

  it("shows the quote behind every criterion when the row is opened", async () => {
    renderCoaching([item()]);
    expect(screen.queryByText("I added a composite index on (user_id, created_at)")).toBeNull();

    fireEvent.click(screen.getByRole("button", { expanded: false }));

    expect(
      screen.getByText("I added a composite index on (user_id, created_at)"),
    ).toBeInTheDocument();
    expect(screen.getByText("the column order, and why it matters")).toBeInTheDocument();
  });

  it("labels a generated model answer as guidance, never as reviewed", async () => {
    renderCoaching([item({ model_answer_source: "guidance" })]);
    fireEvent.click(screen.getByRole("button", { expanded: false }));
    expect(screen.getByText(en.feedback.coachingGuidance)).toBeInTheDocument();
    expect(screen.queryByText(en.feedback.coachingFromBank)).toBeNull();
  });

  it("labels bank content as reviewed", async () => {
    renderCoaching([item({ model_answer_source: "bank" })]);
    fireEvent.click(screen.getByRole("button", { expanded: false }));
    expect(screen.getByText(en.feedback.coachingFromBank)).toBeInTheDocument();
  });

  it("marks a failed evaluation instead of showing a score of zero", () => {
    renderCoaching([
      item({ status: "failed", criteria: [], missed: [], model_answer: "", score: 0 }),
    ]);
    expect(screen.getByText(en.feedback.coachingFailed)).toBeInTheDocument();
    expect(screen.queryByText("0")).toBeNull();
  });

  it("keeps the accordion accessible: one control per question, expanded state tracked", async () => {
    renderCoaching([item(), item({ answer_turn_id: "a2", position: 2 })]);
    const controls = screen.getAllByRole("button");
    expect(controls).toHaveLength(2);
    expect(controls[0]).toHaveAttribute("aria-expanded", "false");

    fireEvent.click(controls[0]);
    expect(controls[0]).toHaveAttribute("aria-expanded", "true");
    // Opening one closes the other: only one panel is ever open.
    expect(screen.getAllByRole("button")[1]).toHaveAttribute("aria-expanded", "false");
  });
});

