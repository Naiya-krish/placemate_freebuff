/**
 * Shared, mutable pointer state. One global listener (`PointerEffects`) writes to
 * it; anything that animates reads it inside its own requestAnimationFrame loop,
 * so movement never triggers a React re-render.
 *
 * Input sources (see `setInputMode`):
 *  - "fine"    a real mouse / pen. Hover effects are on.
 *  - "coarse"  touch. There is no hover, so cursor effects stay off and the
 *              touch-driven tilt / parallax paths take over instead.
 *  - "none"    keyboard or no input at all. Every cursor effect stays off.
 *
 * - x / y   pixels, viewport coordinates
 * - nx / ny normalised -1..1 (ny is +1 at the top, matching CSS and canvas)
 * - active  true while a real mouse/pen is over the window (never for touch)
 */
export type InputMode = "fine" | "coarse" | "none";

export interface PointerState {
  x: number;
  y: number;
  nx: number;
  ny: number;
  active: boolean;
  mode: InputMode;
}

export const pointer: PointerState = {
  x: -9999,
  y: -9999,
  nx: 0,
  ny: 0,
  active: false,
  mode: "fine",
};

export function getPointer(): PointerState {
  return pointer;
}

/** Updates `mode` and clears `active` whenever the kind of input changes. */
export function setInputMode(mode: InputMode): void {
  if (pointer.mode === mode) return;
  pointer.mode = mode;
  if (mode !== "fine") pointer.active = false;
}

/** True when cursor-driven effects should run. */
export function isCursorActive(): boolean {
  return pointer.mode === "fine" && pointer.active;
}
