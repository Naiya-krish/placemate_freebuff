import { describe, expect, it } from "vitest";

import messages from "@/messages/en.json";

/**
 * Slice B5 - the STAR builder's client contract.
 *
 * The detector itself lives on the server (`services/competencies.py`) and is tested
 * there, because the interview and the library must share one definition of
 * "complete". The UI only ever *displays* the server's `missing` list, so there is no
 * second copy of the regex that could drift and tell a student a story is complete when
 * the interview will still ask for the missing part.
 *
 * What this file pins is the part the UI does own: the four field names, that each has a
 * label and a placeholder, and that the page never claims more than it can.
 */
const STAR_FIELDS = ["situation", "task", "action", "result"] as const;

describe("STAR builder contract", () => {
  it("uses exactly the four STAR parts the server checks", () => {
    for (const part of STAR_FIELDS) {
      expect(messages.hr.star[part]).toBeTruthy();
      expect(messages.hr.starPlaceholder[part]).toBeTruthy();
    }
  });

  it("tells the student the STAR check is advisory, not a gate", () => {
    expect(messages.hr.starAdvisory).toMatch(/advisory/i);
  });

  it("states that the library is never generated and never shown to an interviewer", () => {
    expect(messages.hr.privacyNote).toMatch(/never generated/i);
    expect(messages.hr.privacyNote).toMatch(/never shown/i);
  });

  it("asks the Result for an observable change, not a feeling", () => {
    expect(messages.hr.starPlaceholder.result.toLowerCase()).toContain("number");
  });
});
