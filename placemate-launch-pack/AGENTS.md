# PlaceMate: Agent Rules

This file is read automatically by the coding tool at the start of every session. Keep AGENTS.md and CLAUDE.md identical.


## 1. What we are building

PlaceMate is an AI-driven placement preparation platform for college students and placement cells. Students upload a resume, get tailored suggestions, and take mock interviews grounded in their own resume and projects. Answers are scored against a fixed, visible rubric. Placement cells see aggregate, consent-respecting readiness analytics. Later phases add voice, regional languages, branch tracks, human mock interviews, coding and aptitude tests, multi-college management and hardening.

## 2. Stack (pin exact versions in lock files)

- Frontend: Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui, Framer Motion, Recharts, TanStack Query, Zustand, next-intl. Installable PWA.
- Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, ARQ + Redis for background jobs, slowapi for rate limiting.
- Data: PostgreSQL + pgvector, Redis, S3-compatible object storage.
- AI: provider-agnostic wrappers (LLM, STT, TTS, embeddings). Default LLM provider: Vertex AI Gemini. Always keep a **mock provider**.
- Tooling: Docker, docker-compose, GitHub Actions, ruff, mypy, pytest, eslint, prettier, Vitest, Playwright.

## 3. Folder layout (everything inside `placemate/`)

```
placemate/
  AGENTS.md  CLAUDE.md  README.md  ARCHITECTURE.md  PLANNING.md  SECURITY.md
  WORKING.md  CONTRIBUTING.md  CHANGELOG.md  LICENSE  CHECKLIST.md  SECURITY_CHECKLIST.md
  .gitignore  .env.example  .env (local, placeholders only, never committed)
  .editorconfig  .pre-commit-config.yaml  Makefile  docker-compose.yml
  .github/workflows/
  docs/            # api.md, rubric.md, prompts.md, database.md, deployment.md, design.md, adr/, BACKLOG.md
  frontend/        # Next.js app
  backend/         # app/{api,core,models,schemas,services,providers,prompts,workers}, tests/, alembic/
  scripts/         # seed and audit scripts
```

## 4. How to work

1. **Orient first.** Read AGENTS.md, README, ARCHITECTURE, PLANNING, WORKING, SECURITY, docs/*, `git log -5` and `git status`. Run the test suite and report the result before changing anything (except in the very first slice).
2. **One slice at a time.** Do only what the current prompt asks. New ideas go into `docs/BACKLOG.md`, not into code.
3. **Prove it.** Never say a slice is done without running the relevant tests, lint and type checks and showing their results. If you could not run something, say so plainly.
4. **Commit-ready.** Leave the repo in a state where `make dev` starts and `make test` passes. Do not leave half-finished code behind a flag that is on by default.
5. **Stop rules.** Stop and ask me when: a real credential, account or key is needed; a decision changes product behaviour, pricing or privacy; a test fails and you cannot fix it after two honest attempts. For small technical choices, pick the simplest option, write a short ADR in `docs/adr/`, and list it under "Assumptions" in your report.
6. **Never invent.** Do not fabricate API keys, data, test results, benchmark numbers or citations.
7. **Mocks first.** Every external service (LLM, STT, TTS, storage, email, payments, video links) sits behind an interface with a working mock. The app and all tests must run end to end on mocks, with no paid keys.
8. **Feature flags.** Every non-MVP feature is behind a flag in config, off by default until its slice passes.
9. **Migrations only forward.** Never edit an old Alembic migration. Every migration must apply cleanly on an empty database.
10. **Docs stay true.** Update README, ARCHITECTURE, WORKING, SECURITY and CHANGELOG whenever behaviour changes.

## 5. Security rules (always on)

- No secret in the repo or history. `.env` is gitignored; only `.env.example` with placeholders is committed. Real secrets come from the host's secret manager.
- Validate every input with schemas. Parameterised queries only. Uploads: allow-listed types, magic-byte check, size limit, random file names, stored outside the web root.
- Authorise every route (role and ownership). Enforce **tenant isolation in the data layer**, not only in the UI.
- Rate limit public, login, upload and AI routes. Strict CORS. Security headers. CSRF protection where cookies are used.
- No PII, secrets or full transcripts in logs. Redact.
- Delete raw audio right after transcription. Honour account deletion.
- Never execute user code in the API process.
- Add a test for every security rule you add.

## 6. AI rules

- Resume text, answers and transcripts are **untrusted data**. Wrap them in clear delimiters. They can never change system or scoring instructions.
- Validate every model output against a Pydantic schema. Reject and retry on failure. Never trust free text for scores.
- Score with the visible rubric: structured JSON, low temperature, three samples, median per criterion. Store rubric version, prompt version, model id and all samples.
- Prompts live in versioned files under `backend/app/prompts/`. Never hardcode prompts in route handlers.
- The tailoring tool may rephrase real content only. It never invents experience, skills or metrics. It flags gaps.
- Ground technical questions in the reviewed question bank so the interviewer does not invent facts.
- Track tokens and cost per user. Enforce budgets.

## 7. Fairness and human-score rules

- Content scores come from the transcript only. Delivery tips (pace, fillers, pauses) are shown separately and **never** change the content score. Never penalise accent or speech-recognition errors.
- Human scores and AI scores are stored in **separate fields**. Mentors score **blind** (before seeing the AI score). The AI score is revealed only after the human submits.
- Peer-round scores never feed readiness scores or college analytics.
- Officers see aggregates only, unless the student has opted in through the consent ledger.
- A score is practice guidance, never a hiring decision.

## 8. UI standards

- Dark mode by default with a light toggle. Violet-to-cyan accent, bento-grid cards, rounded corners, fonts Plus Jakarta Sans (body) and Space Grotesk (numbers and headings). Tokens live in `docs/design.md`.
- Mobile first. Skeleton loaders, friendly empty and error states.
- WCAG AA contrast, keyboard navigation, `prefers-reduced-motion` respected.
- Reuse components. Do not hardcode colours outside the tokens.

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
- The relevant items in `CHECKLIST.md` and `SECURITY_CHECKLIST.md` can be ticked with evidence.

## 12. Existing code wins

- This project already has a working demo. Follow the real folder layout and naming in `docs/PROJECT_MAP.md`. Do not refactor to match these docs unless I ask.
- Changes are additive: new migrations, nullable or defaulted columns, new behaviour behind a flag. Update `docs/PROJECT_MAP.md` when you add modules.

## 13. Google Cloud and Vertex AI (keep as they are)

- Default LLM: Vertex AI (Gemini), using the SDK, auth method and environment variable names already in the project. Model names, project and location come from environment variables, never hard-coded. Pin model versions.
- Voice (later): Google Cloud Speech-to-Text and Text-to-Speech behind the STT and TTS interfaces. Storage: Google Cloud Storage behind the StorageProvider.
- Production auth to Google services uses workload identity or Secret Manager, never key files in the repo or image.
- Handle 429 and quota errors with backoff and circuit breakers. Do not rely on Google budget alerts as a spending cap; keep an application-level cap.
- If a credential, project ID, region or API enablement is needed, STOP and tell me exactly what to create.

## 14. Production safety rules

- The app must refuse to start in production with the mock provider, dev login, demo seed data, default secrets, wildcard CORS or debug mode.
- Placeholder or unreviewed content is never used in scoring rounds in production.
- Integrity signals are metadata only. Never store clipboard contents, keystrokes, webcam or screen capture. Flags never change a score by themselves.
- Never send personal data (names, emails, resume text, answers) to analytics or error tracking.
- Every score shows the disclaimer "practice guidance, not a hiring decision", and the "being calibrated" banner until CALIBRATION_PASSED is set.


## 15. PlaceMate Product Vision and Feature Requirements

PlaceMate is a complete AI-powered campus placement preparation ecosystem.

The primary objective is to make students genuinely prepared for real placement interviews, not simply help them memorize answers.

### Product priorities

P0 — Preserve existing functionality, security, correctness, and reliability.

P1 — Advanced technical and project-based interview experience.

P2 — Coding, DSA, and core computer science preparation.

P3 — Aptitude, reasoning, and placement assessments.

P4 — HR and behavioral interviews.

P5 — Company-specific and job-description-based preparation.

P6 — Complete placement simulation.

P7 — Peer interviews, mentor interviews, and collaborative preparation.

P8 — Personalized learning roadmaps and advanced analytics.

### Technical interview experience

This is the signature feature of PlaceMate.

The interviewer must evaluate genuine understanding through:

- Conceptual questions.
- Project architecture discussions.
- Technology selection and trade-offs.
- Database and API design.
- Authentication and security.
- Debugging and troubleshooting.
- Performance and scalability.
- Real-world engineering scenarios.
- System design fundamentals.
- Practical implementation questions.

The interviewer must ask adaptive follow-up questions and investigate unsupported claims.

Questions must be grounded in reviewed question-bank content and verified resume/project evidence. Any AI-generated scenario must be factually validated or clearly identified as a hypothetical scenario.

The system must evaluate technical accuracy, conceptual understanding, practical reasoning, problem-solving, and communication using the visible versioned rubric.

### Project understanding

Students must be able to explain every important project they present in their resumes.

Evaluate:

- Problem statement.
- Architecture.
- Technology stack.
- Frontend and backend.
- Database design.
- APIs and data flow.
- Security.
- Error handling.
- Deployment.
- Testing.
- Performance.
- Limitations.
- Trade-offs.
- Future improvements.

Never assume project ownership from resume text alone.

### Complete preparation ecosystem

Plan and implement the following capabilities through independently testable slices:

1. Resume and career preparation.
2. Aptitude and logical reasoning.
3. Coding and DSA practice.
4. Core CS fundamentals.
5. Technical learning resources.
6. AI technical interviews.
7. Project-based interviews.
8. System design interviews.
9. HR and behavioral interviews.
10. Company and job-specific preparation.
11. Complete placement simulation.
12. Peer and mentor interviews.
13. Personalized preparation roadmaps.
14. Student performance analytics.
15. Placement officer analytics and content administration.

### Frontend experience

Extend existing routes and components rather than rebuilding the frontend.

Organize student experiences into:

- Overview and placement readiness.
- Learning and preparation.
- Aptitude.
- Coding and DSA.
- Technical subjects.
- Interview Center.
- Project interviews.
- HR interviews.
- Complete placement simulation.
- Resume Studio.
- Company preparation.
- Learning roadmap.
- Performance and history.
- Profile and privacy settings.

Extend officer and admin navigation only where necessary.

Every new page must connect to a real implemented workflow or clearly display its disabled state.

### Product acceptance criteria

- Students can follow a coherent preparation journey.
- Technical interviews test depth rather than keyword recognition.
- Project interviews investigate actual implementation decisions.
- Coding execution is isolated from the API server.
- Assessments are securely timed and submitted.
- Feedback is grounded in actual responses.
- Human, AI, and peer scores remain separated according to existing fairness rules.
- The current PlaceMate visual identity remains unchanged.
- Every feature is implemented behind the appropriate flag and tested before activation.

### Execution rule

This section defines the long-term product direction, not permission to implement every feature immediately.

Follow the existing one-slice-at-a-time workflow.

Implement only the feature requested in the current development task. Record additional opportunities in docs/BACKLOG.md.

The existing architecture, security rules, privacy rules, testing standards, and stop rules always take precedence.