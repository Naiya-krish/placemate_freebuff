"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { cn } from "@/lib/utils";

/**
 * Ready-made home for a future three.js / react-three-fiber scene.
 *
 * It decides WHEN a 3D scene should run, so heavy WebGL never burns battery on
 * a phone (this is a PWA):
 *   active = on screen  AND  tab visible  AND  not prefers-reduced-motion
 *
 * `prefers-reduced-data` is honoured too: a scene that would download several
 * megabytes stays off for users who asked for less data.
 *
 * Usage once three is installed:
 *
 *   const HeroScene = dynamic(() => import("./hero-scene"), { ssr: false });
 *
 *   <SceneSlot className="h-80" fallback={<StaticPoster />}>
 *     {(active) => <HeroScene frameloop={active ? "always" : "never"} />}
 *   </SceneSlot>
 *
 * Inside the scene read the cursor with getPointer() from "@/lib/pointer".
 */
export function SceneSlot({
  children,
  fallback = null,
  className,
}: {
  children: (active: boolean) => ReactNode;
  /** Shown for reduced-motion users and until the slot mounts. */
  fallback?: ReactNode;
  className?: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [inView, setInView] = useState(false);
  const [tabVisible, setTabVisible] = useState(true);
  const [reduced, setReduced] = useState(true);
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
    const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    const dataQuery = window.matchMedia("(prefers-reduced-data: reduce)");
    const syncReduced = () => setReduced(motionQuery.matches || dataQuery.matches);
    const syncVisible = () => setTabVisible(!document.hidden);
    syncReduced();
    syncVisible();
    motionQuery.addEventListener("change", syncReduced);
    dataQuery.addEventListener("change", syncReduced);
    document.addEventListener("visibilitychange", syncVisible);

    const el = ref.current;
    const observer = new IntersectionObserver(
      ([entry]) => setInView(Boolean(entry?.isIntersecting)),
      { rootMargin: "80px" },
    );
    if (el) observer.observe(el);

    return () => {
      motionQuery.removeEventListener("change", syncReduced);
      dataQuery.removeEventListener("change", syncReduced);
      document.removeEventListener("visibilitychange", syncVisible);
      observer.disconnect();
    };
  }, []);

  const active = mounted && inView && tabVisible && !reduced;
  return (
    <div ref={ref} className={cn("relative", className)}>
      {mounted && !reduced ? children(active) : fallback}
    </div>
  );
}
