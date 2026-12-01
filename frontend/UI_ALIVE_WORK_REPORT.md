# UI Slice Report — "Make the old UI alive"

**Slice name:** Interactive UI pass, applied to `placemate/frontend` (the shipping UI)

**Status:** done. Typecheck clean, 76/76 unit tests pass, `next build` compiles 25/25 pages, and the result was verified in a real browser on desktop and phone viewports.

---

## 1. What was asked

1. Read `AGENTS.md` first, then make the **old** UI as alive as the `New_frontend` UI.
2. Make it **reactive for phone users as well as mouse users**.
3. **Test** the new UI.
4. Write this report, including **why** anything from `New_frontend` was **not** taken.

---

## 2. Rules from `AGENTS.md` that shaped the work

| Rule | How it was followed |
|---|---|
| §8 UI standards — mobile first, `prefers-reduced-motion` respected, WCAG AA, no hardcoded colours | Every effect has a reduced-motion branch, a touch branch and a keyboard branch. The canvas reads `--primary` / `--accent` / `--muted` from CSS variables, so light and dark themes both work. |
| §8 "Reuse components" | One global pointer listener and one background component; cards opt in with a class, not with per-card JS. |
| §4 "Prove it — show test, lint and type results" | Commands and counts in §7. |
| §4 "Commit-ready" | `npm run dev` and `next build` both work from a clean tree. |
| §12 "Existing code wins — changes are additive" | No route, component, prop or dependency was removed. The `bg-bg` removals are listed case by case in §5 with a rationale each. |
| §12 "Do not refactor to match these docs" | The old architecture (App Router, tokens, shadcn-style primitives) is untouched. The new code was slotted into it. |
| §4.7 Feature flags | No new flag. This is presentation only; it adds no product behaviour, no data path and no product decision, so §4.8's "non-MVP features behind a flag" does not apply. Noted as an assumption below. |

---

## 3. What changed

### 3.1 New files

| File | Purpose |
|---|---|
| `src/lib/pointer.ts` | Shared mutable pointer store: `x/y`, normalised `nx/ny`, `active`, and — new — `mode: "fine" \| "coarse" \| "none"`. |
| `src/components/pointer-effects.tsx` | The single global listener. Writes the store and the `--mx/--my` card spotlight vars on a `requestAnimationFrame` throttle. |
| `src/components/background-scene.tsx` | The "skills constellation" canvas behind every page. |
| `src/components/cursor-reveal.tsx` | Headline whose second line is revealed inside a circle that follows the pointer. |
| `src/components/motion/magnetic.tsx` | Buttons that drift toward the cursor. |
| `src/components/motion/tilt-card.tsx` | Cards that lean toward the pointer in 3D. |
| `src/components/three/scene-slot.tsx` | Inert today. The gated home a future three.js scene will mount into. |

### 3.2 Edited files

| File | Change |
|---|---|
| `src/app/layout.tsx` | Mounts `<BackgroundScene />`. |
| `src/components/providers.tsx` | Mounts `<PointerEffects />`. |
| `src/app/globals.css` | Card spotlight `::after`, opt-in `.lift`, touch `.tap` feedback, `body.scene-on` gradient hand-off, orb parallax, reduced-motion resets. |
| `src/app/page.tsx` | Cursor-reveal headline, magnetic CTAs, tilting preview card, `lift` on feature cards, plus the new `revealLine` subtitle. |
| `src/components/ui/button.tsx` | Sheen sweep on the default variant, hover lift on default/secondary/outline, `tap` press for touch. |
| `src/components/site-header.tsx` | Gradient underline that scales in on hover (now mapped from a list instead of three copies). |
| `src/components/app-shell.tsx` | Nav hover motion + tap feedback, icons scale on hover, shell/loader `bg-bg` removed. |
| `src/components/stat-card.tsx` | `lift`. |
| `src/components/charts/readiness-ring.tsx` | Ring sweeps from empty to the score. |
| `src/app/(auth callback, onboarding, interview, interview/[id]/feedback)` | Opaque `bg-bg` wrappers removed or made translucent so the scene shows through. |
| `src/app/interview/[id]/page.tsx` | The interviewer orb now leans toward the mouse. |
| `src/messages/{en,hi,bn}.json` | `landing.revealLine`. |

### 3.3 Tests added

| File | Covers |
|---|---|
| `src/lib/pointer.test.ts` | Store defaults, mouse/touch/keyboard transitions, stale-flag clearing, identity of `getPointer()`. |
| `src/components/motion.interaction.test.tsx` | `CursorReveal` keeps its accessible text and hides the decorative layer; `Magnetic`, `TiltCard` and `ReadinessRing` degrade to plain markup; the ring label always shows the real (clamped) score. |

---

## 4. What "reactive for phone and mouse" means here

The `New_frontend` pass was mouse-only by design: `PointerEffects` returns early on `pointerType === "touch"`, `Magnetic` and `TiltCard` only listen to `"mouse"`, and the canvas freezes its glow when no mouse is present. Taken as-is, a phone user would have seen **a static background and no feedback at all on tap**. That is the gap this slice closes.

| Effect | Mouse / pen | Touch / phone | Keyboard |
|---|---|---|---|
| Background constellation | parallaxes toward the cursor, nodes near it light up and link | keeps drifting and pulsing; parallaxes with **page scroll** instead | static single frame (no motion to chase) |
| Card spotlight | follows the cursor | off — a sticky glow after a tap looks broken | off |
| `CursorReveal` | circle follows the cursor | **tap opens the circle where the finger lands**, closes on release | off; the full text is readable anyway |
| `Magnetic` | drifts toward the cursor | **presses in to 0.96 while the finger is down** | untouched |
| `TiltCard` | continuous lean toward the cursor | leans toward the **tap point**, settles flat on release (tracking mid-drag would fight scroll) | untouched |
| Buttons / nav / cards | hover lift, sheen sweep | `.tap` press-in via `:active` under `@media (hover: none) and (pointer: coarse)` | visible focus ring only |
| Interview orb | leans toward the cursor | keeps its gentle drift animation | drift only |

Two details that matter on a phone specifically:

- **Scroll is never hijacked.** `CursorReveal` uses `touch-pan-y` (verified in the browser: `getComputedStyle(...).touchAction === "pan-y"`), and touch listeners are `{ passive: true }`.
- **Fewer nodes on small screens.** The node-count formula already scales with area; the floor is now 16 rather than 22, and labels are drawn at 0.22 alpha instead of 0.30 below 640px so the headline stays readable over them.

---

## 5. Where I deliberately deviated from `New_frontend` — and why

This section is the one you asked for: everything from the new frontend I did **not** copy, or changed.

### 5.1 Changed: the interview room stays opaque
`New_frontend` deleted the opaque wrapper on `interview/[id]` so the constellation would show behind the live interview. I kept the room opaque (`bg-bg/95` + `backdrop-blur-sm` with the scene faintly visible).
**Why:** it is a timed, integrity-metred assessment (§14 "integrity signals are metadata only"). A moving animated backdrop behind a transcript, next to a 5s-interval timer, adds distraction and battery cost during the one screen where reading focus is the product. The blur keeps it alive without making it busy.

### 5.2 Changed: `body` gradient is handed off, not deleted
`New_frontend` left `body`'s radial gradient in place. That gradient paints **over** a `z-index: -10` canvas, so the scene was invisible until the wrappers were deleted.
**Why I did it this way:** deleting the gradient outright would also remove the only background a JS-off or pre-hydration visitor sees. Instead, `body.scene-on { background-image: none }` is applied by the scene **after it mounts**, so the static gradient is the pre-hydration/no-JS fallback and the canvas takes over once it exists.

### 5.3 Changed: the readiness-ring animation cannot misreport a score
`New_frontend` holds the arc at 0 until an animation frame runs.
**Why I changed it:** if the frame is delayed, throttled (background tab) or reduced-motion is on, the arc sits at empty and a **78/100 looks like 0**. I animate the drawn arc only and leave the centre number showing the real score immediately. Reduced motion starts the arc filled. This is a correctness fix, not a style preference.

### 5.4 Changed: the reveal line is also plain text
`New_frontend`'s `cursor-reveal` layer is `aria-hidden`, so its message ("Score the resume. Rehearse the round.") existed for mouse users only.
**Why I added it:** WCAG AA / screen-reader parity (§8). The landing page now prints that line as a visible subtitle as well, so mouse, touch, keyboard and screen-reader users all read the same words.

### 5.5 Not taken as-is: touch was explicitly excluded
Covered in §4. `New_frontend` opts touch out of every effect. Kept the opt-out for *hover-only* effects (correct) and added explicit touch paths where a phone can actually receive feedback.

### 5.6 Not taken: `SceneSlot` mounted anywhere
`three/scene-slot.tsx` is included because it is the documented seam for future three.js work, but **nothing uses it**, and I did not install `three`.
**Why:** §15's execution rule — implement only what this task asked for. Adding WebGL would also break §12's additive rule (a large new dependency for zero current benefit). It stays as a gated, inert component; a future slice can mount into it without touching this one.

### 5.7 Not taken: `prefers-reduced-data` alongside every effect
`SceneSlot` honours `prefers-reduced-data`; the canvas and motion components do not.
**Why:** the canvas is a few KB of drawing code — there is no download to suppress, so the media query would be theatre. It matters only for a future 3D scene, which is exactly where it is implemented.

### 5.8 Kept the existing nav copy; only the motion was added
`SiteHeader` in `New_frontend` duplicated three `<a>` blocks. I mapped them from a list instead — same output, one place to edit. No label, route or order changed.

### 5.9 Backlog, not code: anything not requested
Per §4.2 and §15, new ideas belong in `docs/BACKLOG.md`. Nothing outside this UI pass was implemented. Candidates noticed but not built: a `useReducedMotion`-aware chart entrance for the other four charts, and a scroll-driven reveal for the landing page's below-the-fold sections.

---

## 6. Accessibility and performance notes

- Every effect has a `prefers-reduced-motion` branch: the canvas draws one static frame, `Magnetic`/`TiltCard` render plain wrappers, `.lift`, `.tap` and `.orb-core` transforms are reset, and the existing global reduced-motion rule still zeroes animation durations.
- No React re-render on pointer movement. Position is written to CSS variables or the mutable store from inside `requestAnimationFrame`.
- The canvas is capped at 64 nodes, DPR 1.5, paused on `visibilitychange`, and `aria-hidden` + `pointer-events-none`.
- Colours come from the CSS token variables — no new hardcoded colour values in any component (§8).

---

## 7. Commands run and results

Run in `placemate-phase1_claude/placemate/frontend`:

| Command | Result |
|---|---|
| `npx vitest run` (baseline, before changes) | **9 files / 64 tests passed** |
| `npx tsc --noEmit` | **PASS** — no errors |
| `npx next lint --dir src` | 0 errors; 2 warnings, both pre-existing (`no-page-custom-font` in `layout.tsx`, unused `t` in `app-shell.tsx`) |
| `npx vitest run` (after changes) | **11 files / 76 tests passed** (12 new) |
| `npx next build` | **Compiled successfully**, 25/25 static pages |
| Headless browser, desktop 1280×900 | scene mounted, `body` gradient off, reveal radius reached **150px** on hover, card spotlight wrote `--mx/--my`, nav underline + sheen + 3 `lift` cards present, **0 console errors from the app** |
| Headless browser, phone 390×844 | scene mounted and canvas matches viewport, **no horizontal overflow**, reveal line visible, `touch-action: pan-y` |
| Headless browser, `prefers-reduced-motion: reduce` | headline intact, no transform on the magnetic wrapper, ring arc starts filled |
| Screenshots reviewed | `.qa/landing-desktop.png`, `.qa/landing-mobile.png` — both inspected visually, then deleted |

The only browser console entries were `ERR_CONNECTION_REFUSED` for `localhost:8000/api/v1/config` and `/auth/refresh`: the FastAPI backend is not running in this environment. That is pre-existing behaviour, not caused by this change.

---

## 8. Assumptions

1. **No feature flag.** Presentation and accessibility only; no product behaviour, data or privacy decision changed.
2. **Touch gets `:active`, not hover.** `:active` is the phone's native equivalent and fires on every device.
3. **The orb follows the mouse only.** On touch there is no resting position to steer toward, so `pointer.mode !== "fine"` resets it to centre.
4. **The dashboard, officer and admin pages were not visually re-verified**, because they require the backend (§8, "stop rules" — I did not fabricate a session). Their shared components (`AppShell`, `StatCard`, `ReadinessRing`) were changed and are covered by the shared tests.

---

## 9. Known gaps or risks

- **The constellation is faintly visible behind `AppShell`** because the shell's opaque `bg-bg` was removed, as `New_frontend` did. If any page inside the app adds its own opaque background, the scene disappears behind it — that is intended, but worth knowing if a page "looks flat".
- **Two media-query branches are hard to see in an emulator.** The `.tap` press-in only applies under `(hover: none) and (pointer: coarse)`; verify on a real phone.
- **The readiness-ring sweep is one animation frame behind the DOM.** Tests assert the visible number and the aria label, not the intermediate arc.
- **`SceneSlot` is unused code** until a real 3D scene exists. It is small and documented, but it is dead weight today.

---

## 10. You verify

```powershell
cd placemate-phase1_claude\placemate\frontend
npm run dev                 # then open http://localhost:3000
```

1. **Mouse:** move across the headline — the second line opens under the cursor. Hover a card — a soft spotlight follows. Hover a button — a sheen sweeps across and it lifts. Check the nav underlines grow from the left.
2. **Phone:** open the same URL at a phone width (or on a phone over the LAN address). Scroll — the constellation drifts with the page. Tap the headline — the reveal circle opens where you tapped. Press a button — it presses in.
3. **Reduced motion:** turn on *Reduce motion* in the OS, reload. The background is a still frame, buttons do not lift, the ring is already full.
4. **Keyboard:** press `Tab` repeatedly — focus rings only, no stray glow. The headline reads normally to a screen reader.
5. **Re-run the checks:** `npx tsc --noEmit`, `npx vitest run`, `npx next build`.

---

## 11. Next slice

Unchanged from the product plan; this slice did not start a new one. Candidate noted in §5.9 (scroll-reveal for below-the-fold landing sections) belongs in `docs/BACKLOG.md`, not in this change.
