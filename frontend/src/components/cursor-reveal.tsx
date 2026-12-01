"use client";

import { useEffect, useRef, type ReactNode } from "react";
import { cn } from "@/lib/utils";

/**
 * Cursor reveal: two copies of the text sit in the same grid cell.
 *  - `base` is the readable headline. A circular hole follows the cursor.
 *  - `reveal` is the second line. It is visible only inside that circle.
 *
 * Position and radius are eased in a requestAnimationFrame loop and written
 * straight to CSS variables (--mx, --my, --r), so React never re-renders on
 * mouse move. The loop stops itself when nothing is moving.
 *
 * Reactive to the input device: a mouse reveals under the cursor, and a finger
 * tap opens the circle where it touched (via pointerdown, then it closes on
 * release). Keyboard users and reduced-motion users simply never get a hole,
 * so they read the plain `base` headline.
 *
 * Accessibility: `base` is the only text announced to screen readers; the
 * reveal layer is aria-hidden, so the message in `reveal` must also appear
 * somewhere readable — on the landing page it is the `revealLine` subtitle.
 *
 * Both layers are <span>s so this is valid inside an <h1>.
 */
export function CursorReveal({
  base,
  reveal,
  radius = 120,
  className,
  revealClassName,
}: {
  base: ReactNode;
  reveal: ReactNode;
  /** Size of the circle in px at full hover. */
  radius?: number;
  className?: string;
  revealClassName?: string;
}) {
  const rootRef = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const el = rootRef.current;
    if (!el) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    const pos = { x: -999, y: -999 };
    const target = { x: -999, y: -999 };
    let r = 0;
    let targetR = 0;
    let raf = 0;

    const paint = () => {
      pos.x += (target.x - pos.x) * 0.18;
      pos.y += (target.y - pos.y) * 0.18;
      r += (targetR - r) * 0.14;

      const settled =
        Math.abs(target.x - pos.x) < 0.5 &&
        Math.abs(target.y - pos.y) < 0.5 &&
        Math.abs(targetR - r) < 0.5;
      if (settled) {
        pos.x = target.x;
        pos.y = target.y;
        r = targetR;
      }

      el.style.setProperty("--mx", `${pos.x}px`);
      el.style.setProperty("--my", `${pos.y}px`);
      el.style.setProperty("--r", `${Math.max(r, 0.1)}px`);

      raf = settled ? 0 : requestAnimationFrame(paint);
    };
    const kick = () => {
      if (!raf) raf = requestAnimationFrame(paint);
    };

    const move = (event: PointerEvent) => {
      const box = el.getBoundingClientRect();
      target.x = event.clientX - box.left;
      target.y = event.clientY - box.top;
      // First entry: start under the pointer and grow, instead of flying in.
      if (targetR === 0) {
        pos.x = target.x;
        pos.y = target.y;
      }
      targetR = radius;
      kick();
    };
    const onMove = (event: PointerEvent) => {
      // A finger only reveals where it lands; following a drag would fight scroll.
      if (event.pointerType === "touch") return;
      move(event);
    };
    const onDown = (event: PointerEvent) => move(event);
    const onLeave = () => {
      targetR = 0;
      kick();
    };

    el.addEventListener("pointermove", onMove);
    el.addEventListener("pointerdown", onDown);
    el.addEventListener("pointerup", onLeave);
    el.addEventListener("pointerleave", onLeave);
    el.addEventListener("pointercancel", onLeave);
    return () => {
      el.removeEventListener("pointermove", onMove);
      el.removeEventListener("pointerdown", onDown);
      el.removeEventListener("pointerup", onLeave);
      el.removeEventListener("pointerleave", onLeave);
      el.removeEventListener("pointercancel", onLeave);
      cancelAnimationFrame(raf);
    };
  }, [radius]);

  // Nearly hard edge (90% -> 100%): a wide feather would overlap both lines and
  // read as garbled half-letters. The two masks are exact complements.
  const at = "circle var(--r, 0.1px) at var(--mx, -999px) var(--my, -999px)";
  const showInside = `radial-gradient(${at}, #000 90%, transparent 100%)`;
  const hideInside = `radial-gradient(${at}, transparent 90%, #000 100%)`;

  return (
    <span
      ref={rootRef}
      className={cn(
        "grid cursor-default touch-pan-y [&>span]:col-start-1 [&>span]:row-start-1",
        className,
      )}
    >
      <span style={{ maskImage: hideInside, WebkitMaskImage: hideInside }}>{base}</span>
      <span
        aria-hidden
        className={cn("pointer-events-none select-none", revealClassName)}
        style={{ maskImage: showInside, WebkitMaskImage: showInside }}
      >
        {reveal}
      </span>
    </span>
  );
}
