# PlaceMate Prompt Pack

A set of build prompts for an AI coding tool (Claude Code, Codex, Cursor). They replace the single large prompts I gave you earlier. Each phase is now split into small **slices**, because tools finish and test small slices far more reliably than one huge request.

## Files

| File | What it is | When to use |
|---|---|---|
| `PROMPT_REVIEW.md` | Honest review of the earlier prompts and what changed | Read once |
| `00_PROJECT_RULES.md` | Permanent rules every session must follow | Save into your project **once** (see below) |
| `01_PHASE1_MVP.md` | Phase 1 in slices 1A to 1G | Build first |
| `02_PHASE2_DEPTH.md` | Phase 2 in slices 2A to 2H, **including human mock interviews** | After Gate 1 and the pilot |
| `02_ADDENDUM_ROADMAP_AND_INTEGRITY.md` | Two extra Phase 2 slices: 2B2 domain roadmap, 2F2 assessment integrity | Run 2B2 after 2B and 2F2 after 2F |
| `START_HERE.md` | The ordered step-by-step plan from demo to production, plus the one-line stage-runner prompt | **Read this first** |
| `SETUP_GUIDE.md` | Tools, Google Cloud, OAuth, domain, email and CI setup (things the agent cannot create) | Steps 2 and 10 of START_HERE |
| `06_UX_POLISH.md` | Stages UX1 and UX2 plus a five-student usability test | After L4, before L5 |
| `INTEGRATION_GUIDE.md` | How to bring your existing Phase 1 build (the zip) into this pack | Do first if you already have a demo |
| `05_PRODUCTION_LAUNCH.md` | Stages L0 to L8: demo to real-user website (privacy, integrity, calibration, hardening, deploy, beta) | After the integration guide; replaces Phase 4 |
| `03_PHASE3_SCALE.md` | **Not written yet.** Billing, college hierarchy, recruiters, public API | Only when a college asks for it |
| `04_PHASE4_HARDEN.md` | **Not needed.** Hardening now lives in `05_PRODUCTION_LAUNCH.md` (L7) | n/a |

## One-time setup

1. Create the project folder `placemate/` and run `git init`.
2. Copy the content of `00_PROJECT_RULES.md` into two files in the project root: `AGENTS.md` (read by Codex and many tools) and `CLAUDE.md` (read by Claude Code). Keep them identical.
3. Open your coding tool inside `placemate/`.

Because the rules live in those files, each slice prompt stays short and the tool re-reads the rules at the start of every session.

## How to run a slice

1. Open a **fresh session** for each slice (or at least each phase).
2. Paste the slice prompt exactly as written.
3. Let the tool finish and read its **end-of-slice report** (what changed, tests run with results, assumptions, risks).
4. Run the commands in the slice's **"You verify"** list yourself. Do not trust the report alone.
5. If something fails, paste the error back and ask the tool to fix it. Repeat until the slice's tests pass.
6. Commit: `git add -A && git commit -m "slice 1C done"` and tag if it's a gate.
7. Tick the matching items in `CHECKLIST.md`.
8. Move to the next slice.

## Gates

Do not start the next phase until the current phase's gate in `CHECKLIST.md` and the matching security items in `SECURITY_CHECKLIST.md` are ticked.

## Things the prompts cannot do for you

- Create your cloud, database, payment or email accounts, and real API keys. The tool will stop and tell you what to create.
- Write good interview questions and rubric wording. Mentors must review them.
- Prove scoring quality. You need 30-50 mentor-rated interviews.
- Run the pilot or find buyers.

## If a session stops midway

Open a fresh session and paste:

```
Continue the current slice. First read AGENTS.md, PLANNING.md and `git status` / `git log -5`.
List what is already done and what is missing for the slice named "<slice name>".
Finish only the missing parts, run the tests, and give the end-of-slice report.
```
