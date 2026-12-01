"use client";

import { useEffect, useId, useState } from "react";
import { cn, clamp } from "@/lib/utils";

export function ReadinessRing({
  score,
  label = "Readiness",
  hint,
  size = 176,
  stroke = 12,
  className,
}: {
  score: number;
  label?: string;
  hint?: string;
  size?: number;
  stroke?: number;
  className?: string;
}) {
  const gradientId = useId().replace(/:/g, "");
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const value = clamp(score);
  // Start empty, then sweep to the score so the ring visibly "fills".
  // This is applied to the drawn arc only: the number in the middle still shows
  // the real score immediately, so a slow or paused animation can never make a
  // 78 look like a 0. With reduced motion the arc simply starts filled.
  const [shown, setShown] = useState(0);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setShown(value);
      return;
    }
    const id = requestAnimationFrame(() => setShown(value));
    return () => cancelAnimationFrame(id);
  }, [value]);
  const offset = circumference - (shown / 100) * circumference;

  return (
    <div className={cn("relative inline-flex flex-col items-center justify-center", className)}>
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${size} ${size}`}
        role="img"
        aria-label={`${label}: ${Math.round(value)} out of 100`}
        className="-rotate-90"
      >
        <defs>
          <linearGradient id={`ring-${gradientId}`} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#7c5cff" />
            <stop offset="55%" stopColor="#4f8bff" />
            <stop offset="100%" stopColor="#22d3ee" />
          </linearGradient>
        </defs>
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="hsl(var(--border))"
          strokeWidth={stroke}
          opacity={0.55}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={`url(#ring-${gradientId})`}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          className="transition-[stroke-dashoffset] duration-1000 ease-out motion-reduce:transition-none"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        <span className="font-display text-4xl font-semibold tabular-nums">
          {Math.round(value)}
          <span className="ml-0.5 text-base text-muted">/100</span>
        </span>
        <span className="mt-1 text-[10px] font-semibold uppercase tracking-[0.18em] text-muted">
          {label}
        </span>
        {hint ? <span className="mt-1 text-[10px] text-muted/80">{hint}</span> : null}
      </div>
    </div>
  );
}
