"use client";

import { useEffect, useRef } from "react";
import { pointer } from "@/lib/pointer";

/**
 * Skills constellation: the live background behind every page.
 *
 * It is PlaceMate's own story drawn as a graph. Skills and rubric terms drift
 * as nodes, nearby ones link up the way a resume links to roles, small pulses
 * travel along the links (evidence flowing into a score), and nodes near the
 * cursor light up and connect to it.
 *
 * Reactive to the input device, not just a mouse:
 *  - mouse / pen -> the field parallaxes toward the cursor and nodes near it
 *    light up and link to it.
 *  - touch       -> no hover exists, so the field parallaxes with scroll
 *    instead. The graph still drifts and pulses, so the page never looks dead.
 *  - keyboard    -> a static field, exactly like reduced motion.
 *
 * Cost control: plain 2D canvas, <= 64 nodes (fewer on small screens), DPR
 * capped at 1.5, paused when the tab is hidden, a single static frame for
 * prefers-reduced-motion, and colours read from the CSS variables so light and
 * dark themes both work.
 */

const SKILLS = [
  "Resume",
  "DSA",
  "System design",
  "SQL",
  "React",
  "Python",
  "OS",
  "DBMS",
  "Networks",
  "Java",
  "Node.js",
  "Git",
  "REST APIs",
  "Projects",
  "Internship",
  "STAR method",
  "Clarity",
  "Depth",
  "Role fit",
  "Rubric",
  "ATS",
  "Aptitude",
  "Communication",
  "Trade-offs",
];

const TAU = Math.PI * 2;
const CURSOR_RADIUS = 200;

interface GraphNode {
  x: number;
  y: number;
  vx: number;
  vy: number;
  r: number;
  depth: number;
  label?: string;
  sx: number;
  sy: number;
  glow: number;
}

interface Pulse {
  a: number;
  b: number;
  t: number;
  speed: number;
}

interface Palette {
  primary: string;
  accent: string;
  muted: string;
}

function readPalette(): Palette {
  const style = getComputedStyle(document.documentElement);
  const pick = (name: string, fallback: string) => style.getPropertyValue(name).trim() || fallback;
  return {
    primary: pick("--primary", "258 100% 70%"),
    accent: pick("--accent", "187 92% 55%"),
    muted: pick("--muted", "232 10% 63%"),
  };
}

const hsl = (value: string, alpha: number) => `hsl(${value} / ${alpha})`;

function shuffled<T>(items: readonly T[]): T[] {
  const copy = [...items];
  for (let i = copy.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j] as T, copy[i] as T];
  }
  return copy;
}

export function BackgroundScene() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const reducedQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    let width = 0;
    let height = 0;
    let nodes: GraphNode[] = [];
    let pulses: Pulse[] = [];
    let palette = readPalette();
    let raf = 0;
    let lastTime = 0;
    let spawnIn = 600;
    const parallax = { x: 0, y: 0 };
    // Phones have no cursor, so scroll becomes the parallax source instead.
    let scrollY = 0;

    const makeNode = (label?: string): GraphNode => {
      const depth = 0.35 + Math.random() * 0.65;
      const angle = Math.random() * TAU;
      const speed = (0.05 + Math.random() * 0.17) * depth;
      const x = Math.random() * width;
      const y = Math.random() * height;
      return {
        x,
        y,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed,
        r: 1.3 + depth * 1.7,
        depth,
        label,
        sx: x,
        sy: y,
        glow: 0,
      };
    };

    // A phone screen is ~1/6 the area of a laptop, so the area formula already
    // yields fewer nodes; the cap keeps a tablet from drawing a full desktop.
    const nodeCount = () => Math.round(Math.min(64, Math.max(16, (width * height) / 26000)));

    const resize = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      const count = nodeCount();
      if (nodes.length > count) nodes = nodes.slice(0, count);
      const labels = shuffled(SKILLS);
      const labelled = Math.min(labels.length, Math.floor(count * 0.45));
      while (nodes.length < count) {
        const index = nodes.length;
        nodes.push(makeNode(index < labelled ? labels[index] : undefined));
      }
      if (reducedQuery.matches) draw(0, 0);
    };

    const linkDistance = () => Math.min(170, Math.max(110, width / 9));

    const update = (dt: number) => {
      const k = dt / 16.67;
      const cursor = pointer.mode === "fine" && pointer.active;
      const touch = pointer.mode === "coarse";

      // Whole-field parallax: cursor on a mouse, scroll on a phone.
      const targetX = cursor ? -pointer.nx * 16 : 0;
      const targetY = cursor ? pointer.ny * 16 : touch ? (scrollY / height) * -10 : 0;
      parallax.x += (targetX - parallax.x) * 0.05 * k;
      parallax.y += (targetY - parallax.y) * 0.05 * k;

      for (const n of nodes) {
        n.x += n.vx * k;
        n.y += n.vy * k;
        if (n.x < -30) n.x = width + 30;
        else if (n.x > width + 30) n.x = -30;
        if (n.y < -30) n.y = height + 30;
        else if (n.y > height + 30) n.y = -30;

        n.sx = n.x + parallax.x * n.depth;
        n.sy = n.y + parallax.y * n.depth;

        if (cursor) {
          const dx = pointer.x - n.sx;
          const dy = pointer.y - n.sy;
          const d = Math.hypot(dx, dy);
          const g = d < CURSOR_RADIUS ? 1 - d / CURSOR_RADIUS : 0;
          n.glow += (g - n.glow) * 0.15;
          // Gentle pull, never closer than 70px so nodes do not pile up.
          if (g > 0 && d > 70) {
            const pull = g * 0.35 * k;
            n.x += (dx / d) * pull;
            n.y += (dy / d) * pull;
          }
        } else {
          n.glow *= 0.92;
        }
      }

      // Pulses travel along links.
      spawnIn -= dt;
      if (spawnIn <= 0 && pulses.length < 6 && nodes.length > 2) {
        spawnIn = 500 + Math.random() * 900;
        const L = linkDistance();
        const a = Math.floor(Math.random() * nodes.length);
        const from = nodes[a] as GraphNode;
        const offset = Math.floor(Math.random() * nodes.length);
        for (let step = 0; step < nodes.length; step += 1) {
          const b = (offset + step) % nodes.length;
          if (b === a) continue;
          const to = nodes[b] as GraphNode;
          if (Math.hypot(from.sx - to.sx, from.sy - to.sy) < L) {
            pulses.push({ a, b, t: 0, speed: 0.012 + Math.random() * 0.01 });
            break;
          }
        }
      }
      const L = linkDistance();
      pulses = pulses.filter((pulse) => {
        pulse.t += pulse.speed * k;
        const from = nodes[pulse.a];
        const to = nodes[pulse.b];
        if (!from || !to || pulse.t >= 1) return false;
        return Math.hypot(from.sx - to.sx, from.sy - to.sy) < L * 1.3;
      });
    };

    function draw(_dt: number, _now: number) {
      ctx!.clearRect(0, 0, width, height);
      const L = linkDistance();
      const L2 = L * L;
      const active = pointer.mode === "fine" && pointer.active && !reducedQuery.matches;

      // Soft glow under the cursor.
      if (active) {
        const g = ctx!.createRadialGradient(pointer.x, pointer.y, 0, pointer.x, pointer.y, 240);
        g.addColorStop(0, hsl(palette.accent, 0.1));
        g.addColorStop(1, hsl(palette.accent, 0));
        ctx!.fillStyle = g;
        ctx!.fillRect(pointer.x - 240, pointer.y - 240, 480, 480);
      }

      // Links between nearby nodes.
      ctx!.lineWidth = 1;
      for (let i = 0; i < nodes.length; i += 1) {
        const a = nodes[i] as GraphNode;
        for (let j = i + 1; j < nodes.length; j += 1) {
          const b = nodes[j] as GraphNode;
          const dx = a.sx - b.sx;
          const dy = a.sy - b.sy;
          const d2 = dx * dx + dy * dy;
          if (d2 > L2) continue;
          const base = (1 - Math.sqrt(d2) / L) * 0.2;
          const boost = Math.max(a.glow, b.glow);
          ctx!.strokeStyle =
            boost > 0.05 ? hsl(palette.accent, base + boost * 0.35) : hsl(palette.primary, base);
          ctx!.beginPath();
          ctx!.moveTo(a.sx, a.sy);
          ctx!.lineTo(b.sx, b.sy);
          ctx!.stroke();
        }
      }

      // Links from the cursor to the nodes around it.
      if (active) {
        for (const n of nodes) {
          if (n.glow < 0.05) continue;
          ctx!.strokeStyle = hsl(palette.accent, n.glow * 0.35);
          ctx!.beginPath();
          ctx!.moveTo(pointer.x, pointer.y);
          ctx!.lineTo(n.sx, n.sy);
          ctx!.stroke();
        }
      }

      // Pulses.
      for (const pulse of pulses) {
        const from = nodes[pulse.a];
        const to = nodes[pulse.b];
        if (!from || !to) continue;
        const x = from.sx + (to.sx - from.sx) * pulse.t;
        const y = from.sy + (to.sy - from.sy) * pulse.t;
        ctx!.fillStyle = hsl(palette.accent, 0.22);
        ctx!.beginPath();
        ctx!.arc(x, y, 5, 0, TAU);
        ctx!.fill();
        ctx!.fillStyle = hsl(palette.accent, 0.9);
        ctx!.beginPath();
        ctx!.arc(x, y, 1.8, 0, TAU);
        ctx!.fill();
      }

      // Nodes and labels.
      ctx!.font = "11px 'Plus Jakarta Sans', ui-sans-serif, system-ui, sans-serif";
      // On a narrow screen the headline sits right on top of the labels, so they
      // are drawn fainter there: texture, not something to read through text.
      const labelAlpha = width < 640 ? 0.22 : 0.3;
      for (const n of nodes) {
        const color = n.glow > 0.05 ? palette.accent : palette.primary;
        ctx!.fillStyle = hsl(color, 0.45 + n.glow * 0.5);
        ctx!.beginPath();
        ctx!.arc(n.sx, n.sy, n.r * (1 + n.glow * 0.6), 0, TAU);
        ctx!.fill();
        if (n.label) {
          ctx!.strokeStyle = hsl(color, 0.22 + n.glow * 0.4);
          ctx!.beginPath();
          ctx!.arc(n.sx, n.sy, n.r + 3.5, 0, TAU);
          ctx!.stroke();
          ctx!.fillStyle = hsl(palette.muted, labelAlpha + n.glow * 0.6);
          ctx!.fillText(n.label, n.sx + n.r + 8, n.sy + 3.5);
        }
      }
    }

    const loop = (time: number) => {
      const dt = Math.min(50, lastTime ? time - lastTime : 16.67);
      lastTime = time;
      update(dt);
      draw(dt, time);
      raf = requestAnimationFrame(loop);
    };

    const stop = () => {
      if (raf) cancelAnimationFrame(raf);
      raf = 0;
      lastTime = 0;
    };
    const start = () => {
      stop();
      if (reducedQuery.matches) {
        for (const n of nodes) {
          n.sx = n.x;
          n.sy = n.y;
        }
        draw(0, 0);
      } else if (!document.hidden) {
        raf = requestAnimationFrame(loop);
      }
    };

    const onScroll = () => {
      scrollY = window.scrollY;
    };

    resize();
    start();

    const onVisibility = () => start();
    const themeObserver = new MutationObserver(() => {
      palette = readPalette();
      if (reducedQuery.matches) draw(0, 0);
    });
    themeObserver.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["class", "data-theme"],
    });

    window.addEventListener("resize", resize);
    window.addEventListener("scroll", onScroll, { passive: true });
    document.addEventListener("visibilitychange", onVisibility);
    reducedQuery.addEventListener("change", start);
    // Only now hide the static CSS gradient (see body.scene-on in globals.css).
    document.body.classList.add("scene-on");
    return () => {
      stop();
      themeObserver.disconnect();
      document.body.classList.remove("scene-on");
      window.removeEventListener("resize", resize);
      window.removeEventListener("scroll", onScroll);
      document.removeEventListener("visibilitychange", onVisibility);
      reducedQuery.removeEventListener("change", start);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden
      className="pointer-events-none fixed inset-0 -z-10 print:hidden"
    />
  );
}
