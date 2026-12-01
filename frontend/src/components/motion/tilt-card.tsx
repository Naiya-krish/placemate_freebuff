"use client";

import { useRef } from "react";
import { motion, useMotionValue, useReducedMotion, useSpring, useTransform } from "framer-motion";

/**
 * 3D tilt: the card leans toward the cursor (perspective rotateX / rotateY) and
 * eases flat again on leave.
 *
 * Reactive to the input device:
 *  - mouse -> the card leans toward the cursor continuously.
 *  - touch -> the card leans toward the point you tap and settles flat on
 *    release. Tracking a finger mid-drag would fight the page scroll, so the
 *    tilt is set on press only.
 *  - keyboard / reduced motion -> a plain div, no transform at all.
 */
export function TiltCard({
  children,
  className,
  max = 7,
}: {
  children: React.ReactNode;
  className?: string;
  /** Maximum tilt in degrees. */
  max?: number;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const reduced = useReducedMotion();
  const px = useMotionValue(0);
  const py = useMotionValue(0);
  const sx = useSpring(px, { stiffness: 160, damping: 18, mass: 0.5 });
  const sy = useSpring(py, { stiffness: 160, damping: 18, mass: 0.5 });
  const rotateY = useTransform(sx, [-0.5, 0.5], [-max, max]);
  const rotateX = useTransform(sy, [-0.5, 0.5], [max, -max]);

  if (reduced) return <div className={className}>{children}</div>;

  const aim = (clientX: number, clientY: number) => {
    if (!ref.current) return;
    const box = ref.current.getBoundingClientRect();
    px.set((clientX - box.left) / box.width - 0.5);
    py.set((clientY - box.top) / box.height - 0.5);
  };
  const flatten = () => {
    px.set(0);
    py.set(0);
  };

  return (
    <motion.div
      ref={ref}
      className={className}
      style={{ rotateX, rotateY, transformPerspective: 1000, willChange: "transform" }}
      onPointerMove={(event) => {
        if (event.pointerType !== "mouse") return;
        aim(event.clientX, event.clientY);
      }}
      onPointerDown={(event) => {
        if (event.pointerType === "mouse") return;
        aim(event.clientX, event.clientY);
      }}
      onPointerUp={flatten}
      onPointerCancel={flatten}
      onPointerLeave={flatten}
    >
      {children}
    </motion.div>
  );
}
