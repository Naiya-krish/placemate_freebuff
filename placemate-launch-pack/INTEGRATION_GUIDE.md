# Integration Guide: Using the Prompt Pack With Your Existing Phase 1 Build

You already have a Phase 1 project (the zip). It was built from the old single prompt, so its folders, table names and features may differ from what the new slices assume. **Do not paste Phase 2 slices straight onto it.** Do this first. It takes a few sessions and saves many broken ones.

The rule that governs everything: **your existing working code wins.** The pack adapts to your project, not the other way round. Nothing gets rewritten unless it blocks a feature or fails a security item.

## Step 0: Protect the project (do this yourself, 15 minutes)

1. Keep the original zip untouched as a backup.
2. Unzip into a new folder `placemate/`.
3. **Check for secrets before anything else.** Search the folder for `.env` files with real values, service-account JSON files, private keys, and API keys inside code. If you find any, remove them and **rotate those credentials in Google Cloud** (create new ones and disable the old ones), because they were inside a file you may have shared.
4. `git init` if there is no repository. Make sure `.gitignore` covers `.env`, key files, `node_modules`, `.venv`, `__pycache__`, uploads and build output.
5. Run the app and its tests the way the README says. Write down what works and what fails. This is your baseline.
6. Commit and tag: `git add -A && git commit -m "phase 1 baseline" && git tag phase1-baseline`.
7. Create a branch for the integration work: `git checkout -b integration`.

## Step 1: Add the pack files

Copy these into the project root and commit:

- `00_PROJECT_RULES.md` content → `AGENTS.md` and `CLAUDE.md` (identical copies)
- `CHECKLIST.md` and `SECURITY_CHECKLIST.md`
- empty folders `docs/adr/` and a file `docs/BACKLOG.md`

If the project already has its own AGENTS.md, CLAUDE.md or similar notes, keep them: ask the tool in Step 2 to merge them into the new rules, not overwrite them.

## Step 2: Audit prompt (read-only, no code changes)

Open your coding tool in `placemate/` and paste:

```
Read AGENTS.md. This is a READ-ONLY audit. Do not change, move, rename or delete any code. You may only create two new files: docs/PHASE1_GAP_REPORT.md and docs/PROJECT_MAP.md.

Context: this project was built earlier from a single large prompt. A new set of build slices (1A to 1G) now describes the intended Phase 1. Existing working code wins; I do not want a rewrite.

Do:
1. Map the real project. Create docs/PROJECT_MAP.md with: real folder layout; where each of these actually lives (file paths): auth, roles and tenant filtering, models and migrations, resume upload and parsing, LLM provider code (including the Vertex AI / Google Cloud wiring), prompts, interview WebSocket, scoring, dashboards, background workers, config and feature flags, Docker and CI files, tests. Also list: the exact commands to run the app, the tests, lint and migrations; the auth library; the real table names; the environment variables actually used.
2. Compare against slices 1A to 1G. For each slice, list every requirement as Done, Partial or Missing, with a one-line evidence note (file path or test name). Create docs/PHASE1_GAP_REPORT.md with that table.
3. Run the test suite, lint and type checks. Record the exact results.
4. Run these security checks and record the findings: secrets in the repo or git history; .env handling; tenant isolation (are queries filtered by college in the data layer?); route-by-route authorisation; upload validation; prompt-injection handling; rate limiting; CORS and security headers; PII in logs; whether any user code is executed in the API process.
5. Check the Vertex AI / Google Cloud integration: which SDK, which auth method (service-account key file, ADC or workload identity), which project, location and model environment variables, and whether calls go through one provider class or are scattered. Do not call the API and do not print any credential value.
6. Check whether a mock LLM provider exists, and whether the app runs end to end without paid keys.
7. Finish with a prioritised list of gaps: P0 (security or data-loss risk, or broken core flow), P1 (missing Phase 1 feature), P2 (structure and polish). Group the gaps into small fix batches of at most 5 related items each.

Report honestly. Do not claim something works unless you ran it or read the code that proves it.
```

## Step 3: Read the report yourself

Open `docs/PHASE1_GAP_REPORT.md` and `docs/PROJECT_MAP.md`. Check:

- Does the map match what you know about your project? Correct anything that is wrong.
- Are there P0 items? Those come first.
- Is the Vertex AI wiring in one place? If it is scattered, one of the fix batches should gather it behind a single provider class **without changing your Google Cloud setup**.

## Step 4: Close the gaps in small batches

For each fix batch from the report, in priority order, paste:

```
Read AGENTS.md, docs/PROJECT_MAP.md and docs/PHASE1_GAP_REPORT.md. Existing code wins: follow the real folder layout and naming. Do not refactor anything outside this batch.

Fix batch: <paste the batch name and its items from the report>.

Rules for this batch:
- Make the smallest change that satisfies each item.
- Keep Vertex AI / Google Cloud as the default LLM provider with the same SDK, auth method and environment variables. Only add what is missing: a mock provider, a single provider interface (if scattered), and tests.
- Any new table or column goes in a new Alembic migration. Never edit an old migration.
- Add or update tests for every change. Run lint, type checks and the full test suite.
- Update docs/PROJECT_MAP.md and docs/PHASE1_GAP_REPORT.md (mark items Done with evidence).

Finish with the end-of-slice report.
```

Commit after every batch. When no P0 or P1 item is open and `SECURITY_CHECKLIST.md` sections 1 to 7 pass, tag `phase1-reconciled`. That is your Gate 1.

## Step 5: Continue with Phase 2 and later slices

Paste this **one line before every slice prompt** from now on:

```
Existing code wins: use docs/PROJECT_MAP.md for real paths and names, keep Vertex AI / Google Cloud as the default provider, and update PROJECT_MAP.md when you add new modules.
```

Then run 2A, 2B, 2B2, 2C and so on, in the order in `02_PHASE2_DEPTH.md`.

## What to expect from an old-prompt build

| Likely situation | What to do |
|---|---|
| Features exist but folders or table names differ from the slices | Keep yours; the tool follows PROJECT_MAP.md |
| No mock LLM provider | A fix batch adds it; required so tests run free of cost |
| Scores stored without rubric or prompt version | Fix batch adds columns and backfills "legacy" |
| Tenant filter applied only in some routes | P0 fix batch: move it to the data layer |
| No feature flags | Add a small flags module, then every later slice uses it |
| Human scores or peer scores would need new tables | Added in a new migration in slice 2C; no change to existing score tables |
| Tests are thin | Fix batches add tests for each item touched, not a full test rewrite |
| Frontend design differs from the style guide | P2; restyle later with screenshots |

## Google Cloud and Vertex AI: kept as they are

- The pack defaults to the same stack you already use: Vertex AI (Gemini) for the LLM, Google Cloud Speech-to-Text and Text-to-Speech for voice in slice 2E, and Google Cloud services for hosting and storage in Phase 4.
- The tool must not change your SDK, model names, project, location or auth method unless you ask.
- It wraps calls in a provider interface only so that a **mock provider** can replace them in tests and demos. Real calls still go to Vertex AI when `LLM_PROVIDER` is set to it.
- If the tool needs a real credential, a project ID or an API to be enabled in Google Cloud, it must **stop and tell you exactly what to create**. It must never invent keys.
- Production should use workload identity or Secret Manager, not a JSON key file in the repository.

## Quick checklist for this guide

- [ ] Original zip backed up
- [ ] Secret scan done; any exposed credentials rotated in Google Cloud
- [ ] Baseline run and tagged `phase1-baseline`
- [ ] Pack files added and committed
- [ ] Audit run; `PROJECT_MAP.md` and `PHASE1_GAP_REPORT.md` reviewed by you
- [ ] P0 and P1 batches fixed; tests green
- [ ] Tagged `phase1-reconciled`
- [ ] The one-line prefix is pasted before every later slice
