# UX Polish: Making PlaceMate Clear, Attractive and Trustworthy for Real Students

Run these after stage L4 (privacy and legal) and before L5 (staging). They keep the theme you like and fix what would confuse or mislead a first-time user.

## What to keep

Dark-first with a light toggle, violet-to-cyan accent, bento cards, rounded corners, Plus Jakarta Sans and Space Grotesk, readiness ring, streak and XP, Hindi and English switch, PWA install, bottom navigation on mobile.

## Known issues from your screenshots (fix these first)

| # | Where | What I can see | Why it matters |
|---|---|---|---|
| 1 | Landing page, sample readiness card | The text "dashboard built for late-night prep on a phone" sits on top of the score ring and collides with it | Looks broken on the first screen |
| 2 | Landing page, stats row | Values read like `02:41`, `3`, `100%` under "resume score", "interview rounds", "of your data stays private". The first looks like a time, not a score, and may be an animation caught mid-count | Confusing; numbers without meaning |
| 3 | Landing page copy | "100% of your data stays private" and "DPDP-aligned" | Absolute promises you cannot prove yet, and a legal risk before review. Also, the integrity signals collect some metadata, so "100%" is not accurate |
| 4 | Landing page, privacy card | "Sequential-tenant isolation enforced in the data layer" | Jargon, probably a wrong word; students will not understand it |
| 5 | Landing page | "Explore the demo", a fake persona "Aarav Sharma" without a "sample" label | Real users may think it is their data, or that the demo is the product |
| 6 | Dashboard, next action card | "Hint costs are off today? No — keep it honest." | Unclear sentence; looks like unfinished copy |
| 7 | Dashboard, sidebar | "AI BUDGET 0%" next to "$1.50 / $1.50" | Dollars mean nothing to most students, and 0% beside a full amount is ambiguous. Show "interviews left this month" |
| 8 | Dashboard, streak card | "5" and "5 days" shown twice | Redundant |
| 9 | Dashboard | Demo email `student@placemate.dev` in the footer | Demo account details in the UI |
| 10 | Dashboard, readiness card | "70% interview + 30% resume" is a good idea (transparent), but it needs the official readiness definition and a "what does this mean?" help link | Students need to know what 63 means and what to do next |
| 11 | Landing page, body text and the "01 02 03" numerals | Grey text on near-black and very dim numerals | Likely below accessibility contrast; verify with a tool |
| 12 | Landing page | Badge "Interview-ready" on a sample score of 78 | A label that sounds like a promise; define the band or rename it ("Building", "Getting close", "Strong") |
| 13 | Technical terms visible to users | "median-scored feedback", "subscores", "rubric", "Phase 1" | Jargon. Say "scoring guide", explain once, never mention phases |

## Rules for UX stages

```
1. Existing code wins. Keep the current theme, layout and components; change copy, structure and bugs, not the whole design.
2. Every user-facing string goes through the i18n files. Do not hard-code text. Mark Hindi and Bengali strings you produce as "needs human review".
3. Plain language: about Grade 8 reading level, short sentences, no jargon. Same word for the same thing everywhere (resume score, interview score, readiness).
4. One clear primary action per screen, and a line saying what happens next.
5. Never make a claim that the product cannot prove. If unsure, say less.
6. Test visually: take screenshots (Playwright) at 360x800, 768x1024 and 1366x768, in dark and light mode, in English and Hindi, and look at them yourself before reporting.
7. Do this stage only. Finish with the end-of-slice report, including before and after screenshots.
```

---

## UX1: First-run experience and plain-language copy

```
Stage UX1. Follow the Rules for UX stages in docs/launch-pack/06_UX_POLISH.md.

1. Journey map. Walk the whole journey as a brand-new student: landing, sign up, consent, onboarding, first resume upload, first score, first interview, report, return visit. For each screen write one line in docs/ux-journey.md: the goal, the primary action, what happens next. Fix any screen that has more than one competing main button or no clear next step.
2. Copy audit. List every user-facing string in a table (screen, current text, new text) and rewrite them in plain language. Fix at least these: "Hint costs are off today? No — keep it honest.", "Sequential-tenant isolation...", "median-scored feedback", "subscores", "rubric" (use "scoring guide" and explain it once), and remove any mention of "Phase 1".
3. Claims audit. Replace unproven or absolute claims with accurate ones:
   - "100% of your data stays private": replace with "Your college only sees group summaries unless you choose to share."
   - "DPDP-aligned": remove until the legal review in L4 is signed off; use "Built with your privacy in mind" instead.
   - "Scored in under 60 seconds": keep only if measured on real-mode runs; otherwise say "in about a minute" or remove.
   - "Interview-ready" label: tie it to the readiness bands in docs/readiness.md or rename the bands.
4. Remove demo-only UI in production mode: the "Explore the demo" button (replace with a clearly labelled sample screen showing "Sample data" or remove it), the fake persona without a "Sample" label, the demo email, and any dev login button. Verify with the production config guard.
5. Replace the dollar AI budget with "Interviews left this month" plus a friendly message when the limit is reached ("You have used this month's practice interviews. They reset on <date>."). Admins can still see cost.
6. First-time checklist card on the dashboard: "3 steps to your first score" (upload resume, review your score, take a practice interview) with progress. Hide it when done.
7. Empty, loading and error states for every screen with a suggested next step. Friendly, specific error messages (what happened, what to do).
8. Trust moments in plain words: a short "How your score works" panel (visible scoring guide, practice guidance not a hiring decision, being calibrated banner), a privacy summary next to the upload button ("Only you see your resume unless you choose to share"), and the integrity-monitoring notice before the interview (from stage L2).
9. Help: a simple FAQ page, a contact link, and a "Send feedback" button on every page.

Tests: no hard-coded user-facing strings; Hindi and English keys match; production mode hides demo UI; interview-left message at the limit; first-time checklist logic; screenshots saved in docs/ux-screenshots/.
```

**You verify:** read every screen on your phone as if you were a first-year student. Can you tell what to press next without help?

---

## UX2: Visual QA, accessibility and performance

```
Stage UX2. Follow the Rules for UX stages in docs/launch-pack/06_UX_POLISH.md.

1. Fix the known layout bugs first: the text overlapping the readiness ring on the landing page card, the unlabeled stat row (give every number a clear label; animated counters must end on the real value and must not show time-like values), the duplicated streak number, and any text clipped or overflowing on small screens.
2. Visual regression suite: Playwright screenshots of landing, sign in, consent, onboarding, dashboard, resume, interview room, report, settings, officer dashboard, admin; at 360x800, 768x1024 and 1366x768; dark and light; English and Hindi. Save baselines; fail CI on unexpected differences. Report every overlap, clipped text or broken layout you find, and fix them.
3. Accessibility: WCAG AA contrast for all text, including grey body text and the dim 01/02/03 numerals (raise contrast or mark purely decorative); visible focus on all controls; labels and error text linked to form fields; touch targets of at least 44 px on mobile; prefers-reduced-motion respected for the orb, confetti and counters; correct fonts for Devanagari and Bengali. Run axe in CI and fix serious issues.
4. Performance: Lighthouse on mobile for landing and dashboard with throttled 4G. Targets: LCP 2.5 s or better, CLS 0.1 or less, INP 200 ms or better. Optimise fonts (swap, subset), images, code splitting, and avoid layout shift with skeletons. Record before and after numbers in docs/performance.md.
5. Interaction polish: one consistent button hierarchy (primary, secondary, quiet), clear hint-cost explanation inside the interview room, confetti only for real milestones, and no animation that blocks reading.
6. Landing page for real users: truthful hero and claims (from UX1), FAQ, contact, Privacy and Terms links, a "Sample" label on the example card, a clear "who is this for" line for students and for placement cells.

Tests: screenshot suite, axe in CI, Lighthouse thresholds as a CI warning (not a blocker on first run), no horizontal scroll at 360 px on any page.
```

**You verify:** open the site on your phone on mobile data; scroll every page; switch language and theme; install it as an app.

---

## Human step: five-student usability test

Do this during the alpha (after stage L6). You need 5 students who have not seen the product.

1. Give each student a phone or laptop and **do not explain** anything.
2. Ask them to do these tasks while you watch silently and note where they hesitate:
   - Create an account and understand what the site is for.
   - Upload a resume and say what they think the score means.
   - Start an interview and finish one round.
   - Find where the report is and say what they would practise next.
   - Find how to delete their data.
3. After each task ask: "How easy was that, from 1 (very hard) to 5 (very easy)?" and "What confused you?"
4. At the end ask them to describe PlaceMate to a friend in one sentence, and say what they trust or distrust.

| Measure | Target |
|---|---|
| Students who finish tasks 1 to 4 without help | At least 4 of 5 |
| Average ease score | 4 or higher |
| Students who correctly say what the score means | At least 4 of 5 |
| Students who can find data deletion | At least 4 of 5 |

Write every confusion into a list, group them, and give the top five to the agent as a new fix batch (stage UX3: "fix these five problems, no other changes").
