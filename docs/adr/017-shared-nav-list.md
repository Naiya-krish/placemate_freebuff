# ADR-017 — Sidebar, mobile bar and command palette read one nav list

**Date:** 2026-11-18 · **Status:** Accepted · **Slice:** A4

## Context

`app-shell.tsx` built a flag-aware student nav with 12 destinations. `command-palette.tsx` built its
own list of 6. The result: a page could be visible in the sidebar and unreachable from ⌘K — and
every new page had to be added in two places, which is how the gap opened.

## Decision

Extract `useNavItems(role)` in `frontend/src/hooks/use-nav-items.ts`. It is the only decision about
which destinations a role can reach. The sidebar, the mobile bottom bar (via `mobileNavItems`, capped
at 5) and the palette all read it.

Flag gates live in the hook, not in a component, so a gated page is gated everywhere.

## Consequences

**Good**
* Adding a page is one edit; it appears in all three surfaces or in none.
* The palette can no longer be a stale subset — a Vitest suite asserts the flag matrix.

**Bad**
* The hook is now a well-trafficked file; a mistake there affects all navigation.

**Neutral**
* The palette still adds its own action (toggle theme), which is not a destination and stays local.
