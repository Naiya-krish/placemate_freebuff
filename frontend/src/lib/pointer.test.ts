import { describe, expect, it } from "vitest";
import { getPointer, isCursorActive, pointer, setInputMode } from "@/lib/pointer";

function reset() {
  pointer.mode = "fine";
  pointer.active = false;
}

describe("pointer store", () => {
  it("starts inactive so nothing animates before the first move", () => {
    reset();
    expect(isCursorActive()).toBe(false);
  });

  it("only reports an active cursor in fine (mouse) mode", () => {
    reset();
    setInputMode("fine");
    pointer.active = true;
    expect(isCursorActive()).toBe(true);
  });

  it("treats touch as inactive even if a stale active flag is set", () => {
    reset();
    pointer.active = true;
    setInputMode("coarse");
    expect(pointer.active).toBe(false);
    expect(isCursorActive()).toBe(false);
  });

  it("clears the cursor when the user switches to the keyboard", () => {
    reset();
    setInputMode("fine");
    pointer.active = true;
    setInputMode("none");
    expect(pointer.active).toBe(false);
    expect(isCursorActive()).toBe(false);
  });

  it("exposes the same object through getPointer (no copies, no re-renders)", () => {
    expect(getPointer()).toBe(pointer);
  });

  it("does not re-report a mode that is already set", () => {
    reset();
    pointer.active = true;
    setInputMode("fine");
    // Staying in fine must not wipe an active cursor.
    expect(pointer.active).toBe(true);
  });
});
