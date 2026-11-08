# PlaceMate: Project Rules

Read this fully at the start of every session. `CLAUDE.md` is an identical copy.

## 1. What we are building

PlaceMate is an AI-driven placement preparation platform for college students and
placement cells. Students upload a resume, get tailored suggestions, and take mock
interviews grounded in their own resume and projects. Answers are scored against a
fixed, visible rubric. Placement cells see aggregate, consent-respecting readiness
analytics.

**Status (2026-11-08):** Phase 1 (MVP, text) and Phase 2 (depth) are implemented,
plus the production-launch hardening track. Every non-MVP feature sits behind a
flag that defaults to **off**. Cloud deployment and the real-user pilot are the
owner's work; see `REAL_USER_SETUP.md`.

## 2. Stack (pinned in lock files and `backend/requirements.txt`)

- Frontend: Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui-style
  primitives, Framer Motion, Recharts, TanStack Query, Zustand, next-intl.
  Installable PWA.
- Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, ARQ + Redis,
  slowapi.
- Data: PostgreSQL + pgvector (SQLite for tests), Redis, S3-compatible storage.
- AI: provider-agnostic wrappers (LLM, STT, TTS, embeddings). Default LLM provider
  in production: Vertex AI Gemini. A **mock provider always exists** and is the
  default locally.
- Tooling: Docker, docker-compose, GitHub Actions, ruff, mypy, pytest, eslint,
  prettier, Vitest, Playwright.

## 3. Folder layout (everything inside `placemate/`)

```
placemate/
  AGENTS.md  CLAUDE.md  README.md  REAL_USER_SETUP.md
  ARCHITECTURE.md  PLANNING.md  SECURITY.md  WORKING.md
  CONTRIBUTING.md  CHANGELOG.md  LICENSE  CHECKLIST.md  SECURITY_CHECKLIST.md
  .gitignore  .gitattributes  .env.example  .env (local, never committed)
  .editorconfig  .pre-commit-config.yaml  Makefile  docker-compose.yml
  .github/workflows/
  docs/            # api.md, rubric.md, prompts.md, database.md, deployment.md,
                   # design.md, PROJECT_MAP.md, security-review-phase1.md, adr/, BACKLOG.md
  frontend/        # Next.js app
  backend/         # app/{api,core,models,schemas,services,providers,prompts,workers}, tests/, alembic/
  scripts/         # seeds, imports, fairness/calibration, cleanup, mojibake repair
```

## 4. How to work

1. **Orient first.** Read AGENTS.md, README, ARCHITECTURE, PLANNING, WORKING,
   SECURITY, `docs/PROJECT_MAP.md`, `git log -5` and `git status`. Run the test
   suite and report the result before changing anything.
2. **One slice at a time.** Do only what the current prompt asks. New ideas go into
   `docs/BACKLOG.md`, not into code.
3. **Prove it.** Never say a slice is done without running the relevant tests, lint
   and type checks and showing their results. If you could not run something, say so
   plainly.
4. **Commit-ready.** Leave the repo in a state where `make dev` starts and
   `make test` passes. Do not leave half-finished code behind a flag that is on by
   default.
5. **Stop rules.** Stop and ask when: a real credential, account or key is needed; a
   decision changes product behaviour, pricing or privacy; a test fails and you
   cannot fix it after two honest attempts. For small technical choices, pick the
   simplest option, write a short ADR in `docs/adr/`, and list it under
   "Assumptions".
6. **Never invent.** Do not fabricate API keys, data, test results, benchmark
   numbers or citations.
7. **Mocks first.** Every external service (LLM, STT, TTS, storage, email, payments,
   video links, code sandbox) sits behind an interface with a working mock. The app
   and all tests must run end to end on mocks, with no paid keys.
8. **Feature flags.** Every non-MVP feature is behind a flag in config, off by
   default until its slice passes. An off flag returns **404**, not 403.
9. **Migrations only forward.** Never edit an old Alembic migration. Every migration
   must apply cleanly on an empty database.
10. **Docs stay true.** Update README, ARCHITECTURE, WORKING, SECURITY and CHANGELOG
    whenever behaviour changes.

## 5. Security rules (always on)

- No secret in the repo or history. `.env` is gitignored; only `.env.example` with
  placeholders is committed. Real secrets come from the host's secret manager.
- Validate every input with schemas. Parameterised queries only. Uploads:
  allow-listed types, magic-byte check, size limit, random file names, stored
  outside the web root.
- Authorise every route (role and ownership). **`tests/security/test_route_authz.py`
  enumerates every route**; a new route without an auth dependency fails CI.
- Enforce **tenant isolation in the data layer** (`TenantRepository`), not only in
  the UI.
- Rate limit public, login, upload and AI routes. Strict CORS. Security headers.
  CSRF protection where cookies are used.
- No PII, secrets or full transcripts in logs. Redact (`audit._scrub`,
  `analytics_events.SAFE_PROP_KEYS`).
- Delete raw audio right after transcription. Honour account deletion.
- **Never execute user code in the API process.** The sandbox is a separate service.
- Add a test for every security rule you add.

## 6. AI rules

- Resume text, answers and transcripts are **untrusted data**. Wrap them in clear
  delimiters (`fence_untrusted`). They can never change system or scoring
  instructions.
- Validate every model output against a Pydantic schema. Reject and retry on
  failure. Never trust free text for scores; the overall is recomputed server-side.
- Score with the visible rubric: structured JSON, low temperature, three samples,
  median per criterion. Store rubric version, prompt version, model id and all
  samples. Quoted evidence must appear **verbatim** in the answer.
- Prompts live in versioned files under `backend/app/prompts/`. Never hardcode
  prompts in route handlers.
- The tailoring tool and bridge builder may rephrase real content only. They never
  invent experience, skills or metrics, and they flag gaps.
- Ground technical questions in the reviewed question bank so the interviewer does
  not invent facts.
- Track tokens and cost per user. Enforce budgets and the daily spend cap.

## 7. Fairness and human-score rules

- Content scores come from the transcript only. Delivery tips (pace, fillers,
  pauses) are shown separately and **never** change the content score. Never
  penalise accent or speech-recognition errors.
- Human scores and AI scores are stored in **separate fields/tables**. Mentors score
  **blind** (before seeing the AI score). The AI score is revealed only after the
  human submits.
- Peer-round scores never feed readiness scores or college analytics
  (`counts_toward_readiness=False`).
- Officers see aggregates only, unless the student has opted in through the consent
  ledger.
- A score is practice guidance, never a hiring decision. Show the disclaimer.

## 8. UI standards

- Dark mode by default with a light toggle. Violet-to-cyan accent, bento-grid cards,
  rounded corners, fonts Plus Jakarta Sans (body) and Space Grotesk (numbers and
  headings). Tokens live in `docs/design.md`.
- Mobile first. Skeleton loaders, friendly empty and error states.
- WCAG AA contrast, keyboard navigation, `prefers-reduced-motion` respected.
- Reuse components. Do not hardcode colours outside the tokens. **Do not change the
  theme**: add to it.

## 9. Code quality

- Typed Python (mypy clean) and TypeScript (strict). Lint clean (ruff, eslint).
- Small functions, clear names, comments only where intent is not obvious.
- Tests for each new behaviour. Keep tests fast. Use fixtures and mock providers.

## 10. End-of-slice report (always use this format)

```
## Slice report: <slice name>
**Changed:** files and features, in a few lines
**Commands run and results:** (exact commands, pass/fail counts)
**Assumptions / ADRs:** list
**Known gaps or risks:** list (be honest)
**You verify:** the exact commands and clicks the user should try
**Next slice:** name
```

## 11. Definition of Done for any slice

- Code, tests, docs and migrations all in the repo.
- `make lint` and `make test` pass.
- `make dev` starts cleanly from an empty database.
- No secrets committed (run the secret scan).
- The relevant items in `CHECKLIST.md` and `SECURITY_CHECKLIST.md` can be ticked
  with evidence.

## 12. Existing code wins

- This project already has a working demo. Follow the real folder layout and naming
  in `docs/PROJECT_MAP.md`. Do not refactor to match these docs unless asked.
- Changes are additive: new migrations, nullable or defaulted columns, new behaviour
  behind a flag. Update `docs/PROJECT_MAP.md` when you add modules.

## 13. Google Cloud and Vertex AI (keep as they are)

- Default LLM: Vertex AI (Gemini), using the SDK, auth method and environment
  variable names already in the project. Model names, project and location come from
  environment variables, never hard-coded. Pin model versions.
- Voice (later): Google Cloud Speech-to-Text and Text-to-Speech behind the STT and
  TTS interfaces. Storage: a Google Cloud Storage adapter behind `StorageProvider`.
- Production auth to Google services uses workload identity or Secret Manager, never
  key files in the repo or image.
- Handle 429 and quota errors with backoff and circuit breakers. Do not rely on
  Google budget alerts as a spending cap; keep an application-level cap
  (`DAILY_SPEND_CAP_USD`).
- If a credential, project ID, region or API enablement is needed, STOP and tell the
  owner exactly what to create.

## 14. Production safety rules

- The app must refuse to start in production with the mock provider, dev login,
  demo seed data, default secrets, wildcard CORS or debug mode. Implemented in
  `app/core/config.py::production_violations` and enforced at startup plus on every
  boot (`_production_startup_checks` rejects `*@placemate.dev` accounts).
- Placeholder or unreviewed content is never used in scoring rounds in production
  (`CONTENT_GATE_ENABLED`).
- Integrity signals are metadata only. Never store clipboard contents, keystrokes,
  webcam or screen capture. Flags never change a score by themselves.
- Never send personal data (names, emails, resume text, answers) to analytics or
  error tracking.
- Every score shows the disclaimer "practice guidance, not a hiring decision", and
  the "being calibrated" banner until `CALIBRATION_PASSED` is set.
