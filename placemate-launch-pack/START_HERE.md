# START HERE: From Working Demo to Production Website

You have a working Phase 1 demo (the dark violet-to-cyan theme, landing page, dashboard, demo login). This file is the one place that tells you what to do, in order. Each step points to the file that holds the details.

**Goal:** real students at a pilot college use PlaceMate safely, with an interface that is attractive, clear and easy to understand.

**Keep:** the look and feel you like (dark first, violet-to-cyan accent, bento cards, light mode, Hindi and English switch, PWA install).
**Change:** everything that makes it a demo (demo login, fake personas, placeholder content, mock AI, unproven claims) and everything that could confuse a first-time user.

## How the prompts work now

Do not paste long prompts. Put the pack inside your repo, then give the agent one short instruction per stage.

1. Copy the whole `placemate-prompts/` folder into your project as `docs/launch-pack/`.
2. Put `AGENTS.md` and `CLAUDE.md` in the project root (they hold the permanent rules).
3. For each stage, open a **fresh session** and paste this, changing only the last line:

```
You are the engineer on PlaceMate, an existing working demo. Read AGENTS.md first.
Open docs/launch-pack/<FILE> and follow its section "Paste before every stage" (for the UX file, follow its "Rules for UX stages").
Run ONLY the stage named below. Do not start any other stage.
If the stage says STOP, stop and tell me exactly what you need.
End with the end-of-slice report described in AGENTS.md.

STAGE: <STAGE ID>
```

Examples: `FILE = 05_PRODUCTION_LAUNCH.md`, `STAGE: L2` or `FILE = 06_UX_POLISH.md`, `STAGE: UX1`.

## The steps, in order

| # | Step | Where the details are | You do | Agent does |
|---|---|---|---|---|
| 1 | **Protect the project**: back up the zip, check for real secrets, rotate any you find, make a Git repo, tag `phase1-baseline` | `INTEGRATION_GUIDE.md` Step 0 | Yes | No |
| 2 | **Set up tools and accounts**: tools on your PC, Google Cloud project with a budget alert, OAuth client | `SETUP_GUIDE.md` parts A to C | Yes | No |
| 3 | **Put the pack in the repo** (`docs/launch-pack/`, `AGENTS.md`, `CLAUDE.md`), commit | This file | Yes | No |
| 4 | **Integration audit** (read-only): maps your real code and lists gaps against Phase 1 | `INTEGRATION_GUIDE.md` Step 2 | Review the two reports | Yes |
| 5 | **Fix batches**: close P0 and P1 gaps in groups of 5 or fewer; tag `phase1-reconciled` | `INTEGRATION_GUIDE.md` Step 4 | Run the checks | Yes |
| 6 | **L0a and L0b**: reality audit with real AI, two quick fixes | `05_PRODUCTION_LAUNCH.md` | Provide credentials when asked | Yes |
| 7 | **L1 Scoring integrity**, **L2 Interview integrity**, **L3 Aggregation, readiness, parsing** | `05_PRODUCTION_LAUNCH.md` | Test by hand | Yes |
| 8 | **L4 Privacy, consent, legal pages** | `05_PRODUCTION_LAUNCH.md` | Get legal and college review | Yes |
| 9 | **UX1 First-run experience and plain-language copy**, **UX2 Visual QA, accessibility, performance** | `06_UX_POLISH.md` | Check on your phone | Yes |
| 10 | **L5 Production guards and staging** | `05_PRODUCTION_LAUNCH.md` and `SETUP_GUIDE.md` parts D to G | Create cloud resources | Yes |
| 11 | **L6 Content and calibration tooling**, then **Alpha** with 15-20 volunteers on staging | `05_PRODUCTION_LAUNCH.md` | Mentors write content and score interviews | Yes |
| 12 | **Student usability test** (5 students) | `06_UX_POLISH.md` (human section) | Yes | No |
| 13 | **L7A to L7D** reliability, observability, security, accessibility | `05_PRODUCTION_LAUNCH.md` | Review results | Yes |
| 14 | **L8 Production deploy and private beta** | `05_PRODUCTION_LAUNCH.md` | Invite the first students | Yes |
| 15 | **Learn and iterate**: fix what beta shows; then add Phase 2 slices (start with the roadmap engine, 2B2) | `02_PHASE2_DEPTH.md`, `02_ADDENDUM_ROADMAP_AND_INTEGRITY.md` | Yes | Yes |

Each stage takes one or two sessions. Do not skip the "You verify" steps: run the app yourself after every stage.

## The loop for every stage

1. `git status` is clean, and tests pass before you start.
2. New session. Paste the stage-runner prompt with the stage ID.
3. Let the agent finish. Read its report.
4. Do the "You verify" checks in the browser and on your phone.
5. If something fails, paste the exact error back. After two failed attempts the agent must stop and ask.
6. Commit with a clear message (for example `L2 interview integrity done`). Tag at each gate.
7. Tick the matching items in `CHECKLIST.md` and `SECURITY_CHECKLIST.md`.

## What "production ready" means for PlaceMate (go or no-go)

- [ ] No demo login, demo persona, mock AI or seed data in production (the app refuses to start if they are on)
- [ ] Real Gemini scoring, with the scoring guide visible, disclaimers shown and the "being calibrated" banner on until mentors confirm quality
- [ ] Consent, data export and account deletion work; legal pages exist and have been reviewed
- [ ] Questions used in scoring were reviewed by mentors
- [ ] Interview survives a dropped connection; limits and errors show friendly messages
- [ ] Officers see only suppressed, aggregate data
- [ ] Backups restore-tested; alerts and error tracking on; a named person handles incidents
- [ ] Staging and production deploy from CI with manual approval; secrets in Secret Manager; no key files
- [ ] 5 students completed the usability test without help on the main journey
- [ ] No open P0 or P1 security items; all tests pass

## What only you can do

- Accounts and money: Google Cloud billing and budget, domain, email sender.
- People: mentors for content and scoring, alpha volunteers, one officer, five testers.
- Decisions: college approval, who is the data controller, guardian-consent wording for under-18 students, integrity policy.
- Legal review of Terms, Privacy Policy and consent text.

## If you get stuck

| Problem | What to do |
|---|---|
| Agent says "done" but the app is broken | Ask it to run the tests and show the output; paste the error back |
| Agent wants a key or setting | That is correct behaviour: create it yourself (`SETUP_GUIDE.md`), never paste keys into the chat |
| A stage is too big and the session stops | Open a fresh session and paste the "continue" prompt from `README.md` |
| Two stages conflict with your real code | Say so; "existing code wins", so the agent adapts the stage to your layout |
| You are unsure about a legal or college question | Do not let the agent guess; ask your college or a lawyer |
