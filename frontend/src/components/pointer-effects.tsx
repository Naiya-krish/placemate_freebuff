"use client";

import { useEffect } from "react";
import { pointer, setInputMode } from "@/lib/pointer";

/**
 * The single global pointer listener (mounted once in <Providers>).
 *
 *  1. Updates the shared `pointer` store used by the background scene and the
 *     tilt / spotlight effects.
 *  2. Sets --mx / --my on the `.surface-card` under the cursor, which powers the
 *     spotlight glow defined in globals.css. Cards need no JS of their own.
 *
 * Reactive to every kind of input, not just a mouse:
 *  - mouse / pen  -> mode "fine", glow and spotlight follow the cursor.
 *  - touch        -> mode "coarse". Nothing is tracked: a phone has no hover,
 *                    and following a finger would leave glows stuck on screen.
 *                    Touch users get their feedback from the tap feedback in
 *                    globals.css instead (see `.tap`).
 *  - keyboard     -> mode "none". Focus rings are the only affordance; a stale
 *                    cursor glow must never hover over nothing.
 */
export function PointerEffects() {
  useEffect(() => {
    let raf = 0;
    let latest: PointerEvent | null = null;

    const flush = () => {
      raf = 0;
      const event = latest;
      if (!event) return;

      pointer.x = event.clientX;
      pointer.y = event.clientY;
      pointer.nx = (event.clientX / window.innerWidth) * 2 - 1;
      pointer.ny = -((event.clientY / window.innerHeight) * 2 - 1);
      pointer.active = true;

      const card =
        event.target instanceof Element ? event.target.closest<HTMLElement>(".surface-card") : null;
      if (card) {
        const box = card.getBoundingClientRect();
        card.style.setProperty("--mx", `${event.clientX - box.left}px`);
        card.style.setProperty("--my", `${event.clientY - box.top}px`);
      }
    };

    const onMove = (event: PointerEvent) => {
      if (event.pointerType === "touch") {
        setInputMode("coarse");
        return;
      }
      setInputMode("fine");
      latest = event;
      if (!raf) raf = requestAnimationFrame(flush);
    };
    const onLeave = () => {
      pointer.active = false;
    };
    const onTouchStart = () => {
      setInputMode("coarse");
      pointer.active = false;
    };
    const onKeyDown = (event: KeyboardEvent) => {
      // Tab is the signal that someone is navigating without a pointer.
      if (event.key === "Tab") {
        setInputMode("none");
        pointer.active = false;
      }
    };

    window.addEventListener("pointermove", onMove, { passive: true });
    window.addEventListener("touchstart", onTouchStart, { passive: true });
    window.addEventListener("keydown", onKeyDown);
    document.documentElement.addEventListener("mouseleave", onLeave);
    window.addEventListener("blur", onLeave);
    return () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("touchstart", onTouchStart);
      window.removeEventListener("keydown", onKeyDown);
      document.documentElement.removeEventListener("mouseleave", onLeave);
      window.removeEventListener("blur", onLeave);
      if (raf) cancelAnimationFrame(raf);
      pointer.active = false;
    };
  }, []);

  return null;
}
