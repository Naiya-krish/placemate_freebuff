"use client";

import { useRef } from "react";
import { motion, useMotionValue, useReducedMotion, useSpring } from "framer-motion";
import { cn } from "@/lib/utils";

/**
 * Magnetic wrapper: the child drifts a little toward the cursor while it is
 * nearby and springs back when it leaves. Wrap a Button (or any link):
 *
 *   <Magnetic><Button asChild>...</Button></Magnetic>
 *
 * Reactive to the input device:
 *  - mouse -> the drift described above.
 *  - touch -> no hover exists, so the child instead presses in slightly while
 *    a finger is down. This is the same "it noticed me" feedback, without a
 *    hover state that would never arrive on a phone.
 *  - keyboard / reduced motion -> the child is rendered untouched.
 */
export function Magnetic({
  children,
  strength = 0.28,
  className,
}: {
  children: React.ReactNode;
  /** Fraction of the cursor offset the child follows (0.2 - 0.4 feels right). */
  strength?: number;
  className?: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const reduced = useReducedMotion();
  const x = useMotionValue(0);
  const y = useMotionValue(0);
  const z = useMotionValue(1);
  const springX = useSpring(x, { stiffness: 220, damping: 16, mass: 0.4 });
  const springY = useSpring(y, { stiffness: 220, damping: 16, mass: 0.4 });
  const springZ = useSpring(z, { stiffness: 420, damping: 28, mass: 0.3 });

  if (reduced) return <div className={cn("inline-block", className)}>{children}</div>;

  const release = () => {
    x.set(0);
    y.set(0);
    z.set(1);
  };

  return (
    <motion.div
      ref={ref}
      className={cn("inline-block", className)}
      style={{ x: springX, y: springY, scale: springZ }}
      onPointerMove={(event) => {
        if (event.pointerType !== "mouse" || !ref.current) return;
        const box = ref.current.getBoundingClientRect();
        x.set((event.clientX - (box.left + box.width / 2)) * strength);
        y.set((event.clientY - (box.top + box.height / 2)) * strength);
      }}
      onPointerDown={(event) => {
        if (event.pointerType === "mouse") return;
        z.set(0.96);
      }}
      onPointerUp={release}
      onPointerCancel={release}
      onPointerLeave={release}
    >
      {children}
    </motion.div>
  );
}
