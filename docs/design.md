# PlaceMate — Design tokens and UI standards

> `AGENTS.md` §8 says "Tokens live in `docs/design.md`". This file is that document.
> **The code is still the source of truth:** `frontend/tailwind.config.ts` and
> `frontend/src/app/globals.css`. If the two disagree, the code wins and this file is the bug.

---

## 1. Where tokens are defined

| Layer | File | Holds |
| --- | --- | --- |
| Colour values | `frontend/src/app/globals.css` | `--bg`, `--surface`, `--card`, `--border`, `--fg`, `--muted`, `--primary`, `--accent`, `--success`, `--warning`, `--danger` as `H S% L%` triplets, for dark and light |
| Tailwind mapping | `frontend/tailwind.config.ts` | maps each CSS variable to a utility (`bg-surface`, `text-muted`, …) with `<alpha-value>` |
| Gradients, shadows, radii, fonts | `frontend/tailwind.config.ts` | `brand-gradient`, `brand-soft`, `card-sheen`, `shadow-glow`, `shadow-soft`, `rounded-2xl/3xl` |
| Fonts | `frontend/src/app/layout.tsx` | `--font-body` (Plus Jakarta Sans), `--font-display` (Space Grotesk) |

---

## 2. Colour

**Identity:** violet → cyan. Dark mode is the default; a light theme is a first-class toggle
(`class` strategy on `<html>`).

| Token | Utility | Role |
| --- | --- | --- |
| `--bg` | `bg-bg` | page background |
| `--surface` | `bg-surface` | raised sections, inputs, hover states |
| `--card` | `bg-card` | cards and dialogs |
| `--border` | `border-border` | all hairlines; `/70` for softer dividers |
| `--fg` | `text-fg` | primary text |
| `--muted` | `text-muted` | secondary text, labels, captions |
| `--primary` | `text-primary`, `bg-primary/10` | violet accent: primary actions, emphasis |
| `--accent` | `text-accent`, `bg-accent/10` | cyan accent: secondary emphasis, in-progress states |
| `--success` / `--warning` / `--danger` | `text-success` etc. | score tones, badges, error surfaces |

**The gradient** (`brand-gradient`) runs `#7c5cff → #4f8bff → #22d3ee`. It is reserved for the
brand mark, the active round pill in the interview room, and one hero element per page. It is not a
background for body content.

### Hard rules

* **No hard-coded colours in components.** Use a token utility. The only exceptions are the gradient
  stops in `tailwind.config.ts` and `white` on top of the gradient for contrast.
* **Opacity is the emphasis mechanism** — `bg-primary/5`, `bg-primary/10`, `border-primary/20` —
  never a second colour.
* **Status never relies on colour alone**: pair with an icon or a label (WCAG AA, `AGENTS.md` §8).

---

## 3. Typography

| Use | Family | Utility |
| --- | --- | --- |
| Body, UI, prose | Plus Jakarta Sans | `font-sans` (default) |
| Headings | Space Grotesk | `font-display` |
| **Numbers** (scores, percentages, metrics) | Space Grotesk | `font-display` + `font-semibold` |

Sizes follow Tailwind's scale. The UI runs dense on purpose: `text-xs` for primary UI text,
`text-[10px]`/`text-[11px]` for metadata and captions, `text-sm` for body prose in dialogs and chat.
Do not introduce a new type size outside the scale.

---

## 4. Shape, spacing, elevation

* **Radii:** `rounded-xl` for rows and inputs, `rounded-2xl` for cards and dialogs, `rounded-3xl`
  for hero panels, `rounded-full` for pills and chips (`2xl` = 1rem, `3xl` = 1.5rem).
* **Spacing:** Tailwind's 4px scale. Card interior is `p-3` / `p-3.5` / `p-4`; page gutters come
  from the shell.
* **Elevation:** prefer borders over shadows. `shadow-glow` is for one focal card; `shadow-soft` for
  modals. Never stack both.

---

## 5. Component conventions

* Primitives live in `frontend/src/components/ui/` (shadcn-style): `button`, `card`, `badge`,
  `input`, `dialog`, `progress`, `skeleton`, `empty-state`, `tabs`.
* **Reuse before creating.** A new visual pattern needs a reason; a new component needs two call
  sites.
* **Nav is derived, not duplicated:** `hooks/use-nav-items.ts` is the only list of destinations. The
  sidebar, mobile bar and ⌘K palette all read it (slice A4).
* Icons are `lucide-react`, 14–16px in dense UI, `aria-hidden` when decorative.

---

## 6. Motion

* Framer Motion for the interview orb and first-win confetti only.
* Durations 150–300 ms for UI transitions; nothing loops in the background.
* **`prefers-reduced-motion` is respected globally** — any new animation must honour it.

---

## 7. Layout

* **Bento grid** on dashboards: `grid gap-4 xl:grid-cols-12` with a 8/4 split for
  primary/secondary. Mobile is single-column.
* Student shell: fixed sidebar (desktop) + bottom bar (mobile, max 5 items) + ⌘K.
* The interview room is a full-screen overlay, deliberately not inside the shell.

---

## 8. Accessibility (non-negotiable, `AGENTS.md` §8)

* WCAG AA contrast in **both** themes.
* Visible focus rings on every interactive element; full keyboard operation, including the palette
  (arrows + Enter) and dialogs (Escape).
* Every icon-only button has an `aria-label`.
* Loading uses `Skeleton`; empty and error states use `EmptyState` with a retry action.

---

## 9. Adding a page — checklist

1. Compose existing primitives; do not introduce a new layout system or UI kit.
2. Use token utilities only; check dark **and** light.
3. Add the destination to `use-nav-items.ts` behind its flag — never to a component directly.
4. Add an empty state and a skeleton.
5. Verify keyboard navigation and that `prefers-reduced-motion` still holds.
