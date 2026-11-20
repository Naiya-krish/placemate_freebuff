# PlaceMate — Complete Setup Guide

Everything needed to go from a fresh checkout to a running PlaceMate (API + web +
worker) and a green test suite, on **Windows PowerShell**, **macOS/Linux** or
**Docker**. Every command below was executed and verified for this repository.

- Verified versions: **Python 3.12**, **Node.js 20+ (tested 24.21)**, npm 10+,
  Docker Desktop (optional), Git.
- Python **3.12 or newer is required**: `backend/app/services/llm/resilience.py`
  uses PEP 695 generics (`def call_with_resilience[T](...)`) and
  `backend/pyproject.toml` targets `py312`. Python 3.11 fails at import time
  with `SyntaxError`.
- Mock providers are the default: **no API keys are needed** to run everything.
  Real AI / voice / email / code execution are opt-in — see section 9.

> Never commit `.env` or `.env.local`. Both are gitignored. Keep real secrets on
> the machine only.

---

## Contents

1. [Folder layout](#1-folder-layout)
2. [Prerequisites](#2-prerequisites)
3. [Fastest path — Docker Compose](#3-fastest-path--docker-compose-one-command)
4. [Local path — no Docker (SQLite)](#4-local-path--no-docker-sqlite)
5. [Local path — with PostgreSQL + Redis](#5-local-path--with-postgresql--redis)
6. [Environment reference](#6-environment-reference)
7. [Demo accounts](#7-demo-accounts)
8. [Feature flags (important)](#8-feature-flags-important)
9. [Turning on real providers](#9-turning-on-real-providers-optional)
10. [Running the checks](#10-running-the-checks-tests-lint-typecheck-build)
11. [Smoke check against a running API](#11-smoke-check-against-a-running-api)
12. [Scripts and Make targets](#12-scripts-and-make-targets)
13. [Troubleshooting](#13-troubleshooting)
14. [Production checklist](#14-production-checklist)

---

## 1. Folder layout

```
placemate/
├── backend/                  # FastAPI API, worker, scripts-facing app code
│   ├── app/
│   │   ├── main.py           # app factory, /healthz, /readyz
│   │   ├── api/routes/       # account, auth, resumes, interviews, dashboard,
│   │   │                     # officer, admin, config, tracks, roadmap,
│   │   │                     # reviews, voice, assessments, integrity, gd, privacy
│   │   ├── core/             # config, flags, security, rate limit, tenancy
│   │   ├── db/  models/  schemas/
│   │   ├── services/         # scoring, readiness, mentors, analytics, ...
│   │   ├── providers/        # stt, tts, email, meeting, sandbox
│   │   └── workers/worker.py # ARQ worker
│   ├── alembic/versions/     # 2 migrations (initial, phase2 + launch)
│   ├── tests/                # 319 pytest tests
│   ├── smoke_check.py        # live end-to-end endpoint check
│   ├── requirements.txt  pyproject.toml  Dockerfile  start.sh
├── frontend/                 # Next.js 15 (App Router) + Tailwind + next-intl
│   ├── src/app/              # pages (dashboard, mentor, officer, admin, ...)
│   ├── src/components/       # shell, UI primitives, phase2 components
│   ├── src/lib/              # api client, flags store, auth store
│   ├── src/messages/         # en.json, hi.json, bn.json
│   ├── e2e/                  # Playwright
│   └── Dockerfile  package.json
├── scripts/                  # seed, reset/cleanup, imports, fairness,
│                             # calibration, mojibake repair
├── docs/                     # api, database, deployment, reports, reviews
├── docker-compose.yml  Makefile  .env.example
└── SETUP.md  CHANGES.md  README.md  ...
```

The **working directory matters**: run backend commands from `placemate/backend`
and frontend commands from `placemate/frontend`. The Makefile assumes the
`placemate/` root.

---

## 2. Prerequisites

| Tool | Version | Why | Check |
| --- | --- | --- | --- |
| Python | **3.12+** | API, worker, scripts | `python --version` |
| Node.js | 20+ | Web app | `node --version` |
| npm | 10+ | Frontend deps | `npm --version` |
| Git | any | Clone / gitleaks | `git --version` |
| Docker Desktop | optional | Postgres + Redis + MinIO + Judge0 | `docker --version` |
| Make | optional | Short commands | `make --version` |

Check which Pythons are installed on Windows:

```powershell
py -0p
```

If 3.12 is missing, install it (no admin prompt needed):

```powershell
winget install -e --id Python.Python.3.12 --source winget
```

> During this repository's verification, Python 3.12 was installed with exactly
> this command and the full suite was run with it.

---

## 3. Fastest path — Docker Compose (one command)

This starts Postgres (pgvector), Redis, MinIO, the API, the background worker
and the web app. The API container runs `start.sh`, which applies migrations and
seeds demo data automatically when `DEMO_MODE=true`.

```powershell
cd placemate

# 1. Start Docker Desktop first and wait until "docker info" succeeds.
docker info --format "{{.ServerVersion}}"

# 2. Create your env file (optional; compose has safe local defaults).
copy .env.example .env

# 3. Build and start everything.
docker compose up --build
```

Open:

| URL | What |
| --- | --- |
| http://localhost:3000 | Web app |
| http://localhost:8000/healthz | API health (`{"status":"ok",...}`) |
| http://localhost:8000/readyz | API readiness (DB check) |
| http://localhost:8000/docs | OpenAPI docs (only when `ENV != production`) |
| http://localhost:9001 | MinIO console (`placemate` / `placemate-minio-local-secret`) |

Add the code sandbox (Phase 2F, profile `sandbox`, internal network only):

```powershell
docker compose --profile sandbox up --build
```

Then set `JUDGE0_ENABLED=true` in `.env` and restart the API/worker.

Common compose commands:

```powershell
docker compose logs -f --tail=120 api web worker
docker compose down                 # stop
docker compose down -v              # stop and delete volumes (fresh DB)
make docker-reset                   # same as above
```

> If `docker info` reports `500 Internal Server Error` or
> `dockerDesktopLinuxEngine ... not found`, Docker Desktop's engine is still
> starting. Wait 30–60 s and retry.

---

## 4. Local path — no Docker (SQLite)

Best for development and for running the tests. No Postgres, Redis or MinIO
needed.

### Step 1 — create the virtual environment

**Windows PowerShell**

```powershell
cd placemate
if (Test-Path ".venv") {
    Remove-Item -Recurse -Force ".venv"
}
py -3.12 -m venv .venv
python -m venv .venv
.\.venv\Scripts\Activate.ps1 
install: winget install -e --id Python.Python.3.12 --source winget
python --version                       # must print 3.12.x or newer
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
```

**macOS / Linux**

```bash
cd placemate
python3 -m venv .venv
source .venv/bin/activate
python --version                       # 3.12+ (a 3.13/3.14 install may lack
                                       # wheels for pinned deps; prefer 3.12)
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
```

If PowerShell blocks the activation script:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### Step 2 — create the backend env file

```powershell
copy .env.example .env
```

For the SQLite path, edit `.env` and set at least:

```dotenv
ENV=development
DEBUG=true
DATABASE_URL=sqlite:///./placemate-demo.db
JWT_SECRET=dev-only-change-this-to-a-64-char-random-string
LLM_PROVIDER=mock
DEMO_MODE=true
STORAGE_BACKEND=local
STORAGE_LOCAL_DIR=./storage/uploads
CORS_ORIGINS=http://localhost:3000
FRONTEND_URL=http://localhost:3000
API_PUBLIC_URL=http://localhost:8000
```

Generate a secret:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

> `REDIS_URL` is only needed by the ARQ worker. The API runs without it (SQLite
> + in-process tasks); background scoring jobs need Redis.

### Step 3 — create the schema and seed data

All backend commands need `PYTHONPATH=.` so `app` imports resolve.

```powershell
cd backend
$env:PYTHONPATH="."
python -m alembic upgrade head                 # applies both migrations
python ..\scripts\seed_questions.py --if-empty # interview question bank
python ..\scripts\seed_demo_data.py --if-empty # accounts + Phase 2 content
```

`--if-empty` makes both seeds idempotent — safe to re-run.

Expected output (verified):

```
seeded 21 questions (21 global total)
  phase 2 seed: {"questions": 51, "tracks": 5, "roadmap": {"roles": 5, "skills": 20,
  "resources": 12}, "assessments": {"aptitude_questions": 12, "coding_problems": 4},
  "gd_topics": 4, "mentor": "mentor@placemate.dev", ...}
```

### Step 4 — start the API

```powershell
cd placemate\backend                    # if not already there
$env:PYTHONPATH="."
python -m uvicorn app.main:app --reload --port 8000
```

Confirm it is up:

```powershell
curl.exe http://localhost:8000/healthz
```

### Step 5 — start the worker (optional, needs Redis)

```powershell
cd placemate\backend
$env:PYTHONPATH="."
arq app.workers.worker.WorkerSettings
```

Background scoring degrades gracefully without it: the API marks the interview
`scoring_failed` (never an invented score) and the job can be retried.

### Step 6 — start the web app

In a **second** terminal:

```powershell
cd placemate\frontend
copy .env.example .env.local
npm ci
npm run dev
when typescript error occure then do this in powershell 
1. $pids = (Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue).OwningProcess | Sort-Object -Unique

$pids | ForEach-Object {
    Stop-Process -Id $_ -Force
}

2. delete build cache 
Remove-Item -Recurse -Force .next -ErrorAction SilentlyContinue

3. againg next.js
npm run dev

4.If the problem continues, run a production build
npm run build

5. now then start 
npx next start -p 3000
```
```powershell 
Want to return to development mode afterward:
# Stop production server using Ctrl+C

Remove-Item -Recurse -Force .next -ErrorAction SilentlyContinue

npm run dev
```

`frontend/.env.local`:

```dotenv
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_WS_URL=ws://localhost:8000/api/v1
NEXT_PUBLIC_DEMO_MODE=true
NEXT_PUBLIC_APP_NAME=PlaceMate
```

Open http://localhost:3000 and sign in with a demo account (section 7).

> `NEXT_PUBLIC_*` values are baked in at **build time**. After changing them,
> re-run `npm run build` (or restart `npm run dev`).

### Step 7 — confirm the whole stack

```powershell
cd placemate
python backend\smoke_check.py --base http://127.0.0.1:8000
```

See section 11 for what a passing run looks like.

---

## 5. Local path — with PostgreSQL + Redis

Use this to match production (pgvector embeddings, ARQ worker, advisory locks).

1. Start only the infrastructure:

   ```powershell
   docker compose up -d postgres redis minio
   ```

2. Point `.env` at the host ports (the `.env.example` defaults already do):

   ```dotenv
   DATABASE_URL=postgresql+psycopg://placemate:placemate@localhost:5432/placemate
   REDIS_URL=redis://localhost:6379/0
   STORAGE_BACKEND=s3
   STORAGE_ENDPOINT=http://localhost:9000
   STORAGE_BUCKET=placemate-resumes
   STORAGE_KEY=placemate
   STORAGE_SECRET=replace-me-minio-secret
   ```

3. Create the MinIO bucket named in `STORAGE_BUCKET`
   (`placemate-resumes`) from http://localhost:9001, or set
   `STORAGE_BACKEND=local` to skip object storage entirely.

4. Then repeat section 4 steps 3–6 (migrations, seed, API, worker, web).

---

## 6. Environment reference

### Backend — `placemate/.env` (copy of `.env.example`)

| Group | Key | Default | Notes |
| --- | --- | --- | --- |
| Core | `APP_NAME` | `PlaceMate` | Shown in the UI |
| | `ENV` | `development` | `production` disables `/docs`, `/openapi.json` |
| | `DEBUG` | `true` | |
| | `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated, exact origins |
| | `FRONTEND_URL` / `API_PUBLIC_URL` | `localhost:3000` / `:8000` | OAuth redirect + links |
| Database | `DATABASE_URL` | Postgres URL | SQLite is fine locally |
| | `REDIS_URL` | `redis://localhost:6379/0` | Worker + rate limits |
| Auth | `JWT_SECRET` | placeholder | **Change it.** 48+ random chars |
| | `ACCESS_TOKEN_MINUTES` / `REFRESH_TOKEN_DAYS` | `15` / `14` | |
| | `AUTH_GOOGLE_CLIENT_ID` / `_SECRET` | empty | Optional Google OAuth |
| | `DEMO_MODE` | `true` | Seeded accounts + UI login buttons |
| LLM | `LLM_PROVIDER` | `mock` | `mock, gemini, vertex, openai, groq, ollama`; a chain `gemini\|mock` is allowed |
| | `GEMINI_API_KEY` | empty | Google AI Studio |
| | `LLM_API_KEY` | empty | OpenAI-compatible providers |
| | `GOOGLE_APPLICATION_CREDENTIALS`, `GOOGLE_CLOUD_PROJECT` | empty | Vertex AI (ADC) |
| | `LLM_MODEL_CHEAP` / `LLM_MODEL_SCORING` | `gemini-2.0-flash-001` / `gemini-2.5-pro` | |
| Cost / resilience | `PER_USER_MONTHLY_BUDGET` | `1.50` | USD |
| | `PER_COLLEGE_MONTHLY_BUDGET` | `250.0` | USD |
| | `DAILY_SPEND_CAP_USD` | `25.0` | **Hard** cap, stops calls |
| | `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`, `LLM_RETRY_BACKOFF_SECONDS` | `90`, `3`, `1.5` | |
| | `LLM_CIRCUIT_BREAKER_FAILURES`, `_COOLDOWN_SECONDS` | `5`, `60` | |
| | `SECOND_JUDGE_SAMPLE_RATE` | `0.0` | 0–1 |
| | `SCORING_VARIANCE_THRESHOLD` | `15.0` | |
| Storage | `STORAGE_BACKEND` | `s3` (`local` for dev) | |
| | `STORAGE_ENDPOINT`, `_BUCKET`, `_KEY`, `_SECRET`, `_SECURE` | MinIO local | |
| | `STORAGE_LOCAL_DIR` | `./storage/uploads` | Used when `local` |
| | `MAX_UPLOAD_MB` | `5` | |
| Privacy | `MIN_GROUP_SIZE` | `10` | Smaller officer cells are suppressed |
| Voice | `STT_PROVIDER` / `TTS_PROVIDER` | `mock` | `mock` or `google` |
| | `VOICE_MONTHLY_MINUTES` / `VOICE_MAX_UTTERANCE_SECONDS` | `60` / `180` | |
| Email | `EMAIL_PROVIDER` | `mock` | `mock` writes `storage/outbox.jsonl`; `smtp` sends |
| | `EMAIL_FROM`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | | |
| Meetings | `MEETING_PROVIDER` | `external_link` | `external_link` or `mock` |
| | `MEETING_EXTERNAL_URL_TEMPLATE` | empty | `{code}` is replaced |
| Sandbox | `JUDGE0_ENABLED` / `JUDGE0_URL` | `false` / `http://judge0:2358` | Never run user code in-process |
| Observability | `SENTRY_DSN`, `POSTHOG_KEY`, `LOG_LEVEL` | empty / `INFO` | |
| Flags | `*_ENABLED` | see section 8 | Every Phase 2 feature is off |

### Frontend — `placemate/frontend/.env.local`

| Key | Default | Notes |
| --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000/api/v1` | REST base |
| `NEXT_PUBLIC_WS_URL` | `ws://localhost:8000/api/v1` | WebSocket base |
| `NEXT_PUBLIC_DEMO_MODE` | `true` | Demo login buttons |
| `NEXT_PUBLIC_APP_NAME` | `PlaceMate` | |
| `NEXT_PUBLIC_POSTHOG_KEY` / `_HOST` | empty | Loaded only with analytics consent |

---

## 7. Demo accounts

`DEMO_MODE=true` plus `scripts/seed_demo_data.py` creates these. Password for
all of them: **`Demo@1234`**

| Role | Email | Lands on |
| --- | --- | --- |
| Student | `student@placemate.dev` | `/dashboard` |
| Officer | `officer@placemate.dev` | `/officer` (aggregate analytics, PDF) |
| Admin | `admin@placemate.dev` | `/admin` |
| Mentor | `mentor@placemate.dev` | `/mentor` (blind review console) |
"DATABASE_URL=postgresql+psycopg://placemate:placemate@localhost:5432/placemate"

Remove demo data before handing the app to real users:

```powershell
cd placemate/backend
$env:PYTHONPATH="."
python ..\scripts\cleanup_demo_data.py --dry-run   # review first
python ..\scripts\cleanup_demo_data.py             # then delete
```

---

## 8. Feature flags (important)

Every Phase 2 feature is **off by default**. A route whose flag is off answers
**404 by design** (`require_flag` never reveals that a feature exists), and the
web nav hides the page. If a Phase 2 page "is missing", check the flag first.

Enable them in `placemate/.env`, then **restart the API** (flags are read on
every request, but the process must be restarted to re-read `.env`):

```dotenv
INTERVIEW_PLAN_ENABLED=true     # declared interview plan + dimension coverage (B1)
INTEGRITY_ENABLED=true          # interview integrity metadata + review queue
ANALYTICS_ENABLED=true          # pseudonymous funnel counts
TRACKS_ENABLED=true             # branch tracks
ROADMAP_ENABLED=true            # domain roadmap engine
HUMAN_MOCK_ENABLED=true         # mentor review requests + reveal
MENTOR_REVIEW_ENABLED=true      # mentor console + blind scoring
PEER_ROUNDS_ENABLED=true        # peer practice
LIVE_SESSIONS_ENABLED=true      # live mentor sessions
VOICE_ENABLED=true              # voice interviews
APTITUDE_ENABLED=true           # aptitude tests
CODING_TESTS_ENABLED=true       # coding tests
GD_ENABLED=true                 # group discussion practice
ASSESSMENT_MODE_ENABLED=true    # assessment (proctored metadata) mode
INTEGRITY_SIGNALS_ENABLED=true  # signal collection for assessments
I18N_ENABLED=true               # locale switcher
STUDY_ENABLED=true              # declared, currently read by no route (see BACKLOG A3)
CONTENT_GATE_ENABLED=true       # reviewed-only questions in scoring rounds
OCR_FALLBACK_ENABLED=true       # OCR for scanned PDFs (needs the tesseract binary)
SIGNUP_ENABLED=true             # public self-signup
JUDGE0_ENABLED=true             # real code execution (see the Judge0 section)
```

Locally, to enable them **for one session only**:

```powershell
cd placemate\backend
$env:PYTHONPATH="."
$env:TRACKS_ENABLED="true"; $env:ROADMAP_ENABLED="true"; $env:HUMAN_MOCK_ENABLED="true"
$env:MENTOR_REVIEW_ENABLED="true"; $env:VOICE_ENABLED="true"; $env:APTITUDE_ENABLED="true"
$env:CODING_TESTS_ENABLED="true"; $env:GD_ENABLED="true"; $env:INTEGRITY_ENABLED="true"
python -m uvicorn app.main:app --reload --port 8000
```

Check what is on:

```powershell
curl.exe http://localhost:8000/api/v1/config
```

The tests always run with the flags on (see `backend/tests/conftest.py`), so a
green suite does **not** mean the flags are on in your running server.

---

## 9. Turning on real providers (optional)

Everything below is optional; the mock path is fully functional and is what CI
uses.

### AI (text) — cheapest real path

```dotenv
LLM_PROVIDER=gemini
GEMINI_API_KEY=<key from https://aistudio.google.com/apikey>
```

A chain falls back to the mock when credentials are missing:

```dotenv
LLM_PROVIDER=gemini|mock
```

Verify the provider is live (should fail loudly, never invent a score):

```powershell
cd placemate\backend
$env:PYTHONPATH="."
python -c "from app.services.llm.client import get_provider; print(type(get_provider()).__name__)"
```

### Voice

```dotenv
VOICE_ENABLED=true
STT_PROVIDER=google
TTS_PROVIDER=google
GOOGLE_STT_LANGUAGE=en-IN
GOOGLE_TTS_VOICE=en-IN-Wavenet-A
```

Requires Google Cloud ADC (`gcloud auth application-default login`) with Speech
and Text-to-Speech APIs enabled. Audio is transcribed and deleted immediately;
only the transcript is stored.

### Email (reminders, invites)

```dotenv
EMAIL_PROVIDER=smtp
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USER=...
SMTP_PASSWORD=...
EMAIL_FROM=no-reply@yourdomain.com
```

Leave `EMAIL_PROVIDER=mock` locally — messages are appended to
`storage/outbox.jsonl` and nothing is sent.

### Code sandbox (coding tests)

```powershell
docker compose --profile sandbox up -d judge0 judge0-db judge0-redis
```

```dotenv
JUDGE0_ENABLED=true
JUDGE0_URL=http://judge0:2358
```

Judge0 runs on its own **internal** network with no outbound access. User code
never executes inside the API process.

### Answer keys / calibration

Fairness and calibration reports read anonymised exports — no extra keys:

```powershell
make calibration    # -> docs/calibration-report.md
make fairness       # -> docs/fairness-report.md
```

---

## 10. Running the checks (tests, lint, typecheck, build)

### The one command (Unix/macOS/Git Bash — needs `make`)

```bash
make install        # venv + npm ci
make test           # pytest + vitest
make lint           # ruff, ruff format --check, mypy, eslint, prettier --check
make typecheck      # tsc --noEmit
make production-check
```

### Windows PowerShell equivalents

Activate `.venv` first (`cd backend` for the Python ones):

```powershell
# backend
cd placemate\backend
$env:PYTHONPATH="."
ruff check . ; ruff format --check . ; mypy app ; python -m pytest -q

# frontend
cd ..\frontend
npm run typecheck
npm run test -- --run
npm run lint
npm run format:check
npm run build
```

Expected (verified for this repository):

| Check | Result |
| --- | --- |
| `pytest -q` | **319 passed** (~40 s) |
| `ruff check .` | All checks passed |
| `ruff format --check .` | 122 files already formatted |
| `mypy app` | Success: no issues found in 103 source files |
| `npm run typecheck` | no output (clean) |
| `npm run test -- --run` | 2 files, **11 tests passed** |
| `npm run format:check` | All matched files use Prettier code style |
| `npm run build` | Compiled successfully, 23 routes |
| `alembic upgrade head` | `616424cdc5cd (head)` |

Test suite notes:

- `tests/conftest.py` sets its own `DATABASE_URL`, `JWT_SECRET`, generous rate
  limits and **all Phase 2 flags on**. No `.env` is required for tests, and the
  suite never touches your dev database.
- `tests/security/test_route_authz.py` enumerates **every registered route**, so
  a new route is covered automatically.
- E2E (needs both servers running and Chromium):

  ```powershell
  cd placemate\frontend
  npx playwright install --with-deps chromium
  npm run test:e2e
  ```

---

## 11. Smoke check against a running API

`backend/smoke_check.py` logs in as a student and an officer and gets the main
Phase 1 + Phase 2 endpoints from a **live** server (pytest already covers them
with `TestClient`; this is the manual confidence check).

```powershell
cd placemate
python backend\smoke_check.py --base http://127.0.0.1:8000
```

Options:

| Flag | Default | Meaning |
| --- | --- | --- |
| `--base` | `http://127.0.0.1:8011` | API base URL |
| `--email` | `student@placemate.dev` | Student login |
| `--password` | `Demo@1234` | Password |
| `--officer-email` | the `--email` with `student` → `officer` | Account for `/officer/*` |

Exit code is `0` on PASS, `1` on any failure, so it works in a shell pipeline.

Flagged routes are **skipped with a note** when their flag is off (they return
404 by design). Verified output with flags off:

```
config: 200 flags=18 on=OCR_FALLBACK_ENABLED,SIGNUP_ENABLED
login: 200 student@placemate.dev role=student locale=en
login: 200 officer@placemate.dev role=officer locale=en
  OK   GET /healthz -> 200
  OK   GET /api/v1/config -> 200 score_disclaimer=Practice guidance, not a hiring decision.
  OK   GET /api/v1/languages -> 200 3 item(s)
  OK   GET /api/v1/legal -> 200 0 item(s)
  OK   GET /api/v1/rubrics/active -> 200 version=v2
  SKIP GET /api/v1/tracks (feature flag TRACKS_ENABLED is off)
  ...
  OK   GET /api/v1/officer/overview -> 200
PASS
```

With the Phase 2 flags on, all 14 endpoints return 200 (`tracks 5 item(s)`,
`roadmap/roles 5 item(s)`, `gd/topics 4 item(s)`, `reviews/queue queued=0`, ...).

Equivalent Make target:

```bash
make smoke                       # defaults to http://127.0.0.1:8000
make smoke API_URL=http://127.0.0.1:8011
```

---

## 12. Scripts and Make targets

| Command | What it does |
| --- | --- |
| `scripts/seed_demo_data.py [--if-empty]` | Colleges, users, interviews, tracks, roadmap, tests, GD topics, mentor |
| `scripts/seed_questions.py [--if-empty]` | Interview question bank |
| `scripts/cleanup_demo_data.py [--dry-run]` | Delete seeded demo accounts |
| `scripts/import_questions_csv.py` | Import questions from CSV |
| `scripts/import_aptitude_csv.py` | Import aptitude items from CSV |
| `scripts/calibration_report.py` | AI vs blind human → `docs/calibration-report.md` |
| `scripts/fairness_audit.py --synthetic` | Fairness audit → `docs/fairness-report.md` |
| `scripts/fix_mojibake.py` | Repair mis-encoded text |
| `make help` | List every target |

Make targets: `dev`, `dev-local`, `stop`, `logs`, `build`, `migrate`,
`migration`, `seed`, `seed-questions`, `seed-phase2`, `test`, `test-security`,
`test-backend`, `test-frontend`, `test-e2e`, `lint`, `lint-backend`,
`lint-frontend`, `typecheck`, `fmt`, `secret-scan`, `audit`, `calibration`,
`fairness`, `production-check`, `cleanup-demo`, `smoke`, `docker-reset`.

> All `scripts/*.py` need `PYTHONPATH=.` **and** to be run from
> `placemate/backend`, exactly as the Makefile does.

---

## 13. Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `SyntaxError: expected '('` at `def call_with_resilience[T](` | Python 3.11 | Use Python **3.12+** and recreate `.venv` |
| `ImportError while loading conftest` / `ModuleNotFoundError: app` | `PYTHONPATH` unset | Run from `backend` with `$env:PYTHONPATH="."` |
| `No config file 'alembic.ini' found` | Ran alembic from `placemate/` | `cd backend` first |
| `error while attempting to bind ... 10048` | Port already used | Choose another `--port`, or stop the old process |
| Phase 2 page or endpoint returns 404 | Feature flag off | See section 8, then restart the API |
| Officer analytics shows `Hidden student` / `readiness: null` | Student has not opted in | Student → Settings → privacy, or `POST /api/v1/auth/consent {"share_analytics": true}` |
| `npm run dev` can't reach the API (CORS) | Origin mismatch | `CORS_ORIGINS` must list the exact web origin with scheme and port |
| Changed `NEXT_PUBLIC_*` but the browser keeps the old URL | Values are build-time | Rebuild / restart `npm run dev` |
| `docker info` → `500` / `dockerDesktopLinuxEngine not found` | Engine still starting | Wait 30–60 s, retry |
| `pip install` fails on `psycopg-binary` | Python too new for the pinned wheel | Use Python 3.12 |
| Worker not picking up jobs | Redis not running / `REDIS_URL` wrong | Start `docker compose up -d redis`, set `REDIS_URL` |
| API refuses to boot in `ENV=production` | Production guard | Run `make production-check` to see the exact violations |
| Voice recording does nothing | `VOICE_ENABLED` off or no mic permission | Enable the flag; `localhost` is a secure context |
| Coding tests error | `JUDGE0_ENABLED=false` | Start the `sandbox` profile or stay on the mock |
| Tests pass but the dev API behaves differently | Tests force all flags on | Compare `GET /api/v1/config` with `backend/tests/conftest.py` |

---

## 14. Production checklist

Before exposing the app to real users:

1. `ENV=production`, `DEBUG=false`, `DEMO_MODE=false`.
2. Real `JWT_SECRET` (48+ random chars), real `DATABASE_URL` (Postgres with
   pgvector), TLS-terminated `CORS_ORIGINS` and `API_PUBLIC_URL`.
3. A real `LLM_PROVIDER` with a key — production **refuses to start on `mock`**.
4. Set the spend caps deliberately: `DAILY_SPEND_CAP_USD`,
   `PER_USER_MONTHLY_BUDGET`, `PER_COLLEGE_MONTHLY_BUDGET`.
5. `STORAGE_BACKEND=s3` with a private bucket; `MIN_GROUP_SIZE` ≥ the college's
   privacy policy allows.
6. Run the private-beta data steps: `cleanup_demo_data.py`, then
   `make calibration` and `make fairness`.
7. Confirm: `make production-check` prints *"configuration is production-safe"*.
8. `/docs` and `/openapi.json` are disabled automatically when `ENV=production`.

See also: `REAL_USER_SETUP.md` (keys and providers), `SECURITY.md`,
`docs/deployment.md`, `docs/security-review-phase1.md`,
`docs/security-review-phase2.md`.
