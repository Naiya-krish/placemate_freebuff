# PlaceMate — real user setup (Phase 1 + Phase 2)

This is the one page you need to run PlaceMate with real AI and, optionally, real
voice, email and code execution. Everything works **without any key** on the mock
provider; each section below says exactly what to paste where.

> Never commit `.env`. It is gitignored. Keep real values on the machine only.

---

## 0. Prerequisites

| Tool | Why | Check |
| --- | --- | --- |
| Python 3.12 | API, worker, scripts | `python --version` |
| Node.js 20+ | Web app | `node --version` |
| Docker Desktop (optional) | Postgres + Redis + MinIO | `docker --version` |
| Make (optional, Git Bash on Windows) | Short commands | `make --version` |

---

## 1. Local run without Docker (fastest path)

```powershell
cd placemate
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
cd frontend; npm install; cd ..

copy .env.example .env
# Edit .env — see section 3. For a first run keep LLM_PROVIDER=mock.
```

```powershell
# Database (SQLite is fine for a local pilot demo)
cd backend
$env:PYTHONPATH="."
..\.venv\Scripts\python -m alembic upgrade head
..\.venv\Scripts\python ..\scripts\seed_demo_data.py
..\.venv\Scripts\python ..\scripts\seed_questions.py --if-empty
..\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

In a second terminal:

```powershell
cd frontend
npm run dev
```

Open <http://localhost:3000>. With `DEMO_MODE=true` you can sign in with the demo
buttons, or with the seeded accounts (password `Demo@1234`):

| Role | Email |
| --- | --- |
| Student | `student@placemate.dev` |
| Officer | `officer@placemate.dev` |
| Admin | `admin@placemate.dev` |
| Mentor | `mentor@placemate.dev` |

## 2. Local run with Docker (Postgres + pgvector + Redis + MinIO)

```powershell
copy .env.example .env
docker compose up --build
```

The API container waits for Postgres, runs `alembic upgrade head` and seeds the
demo data. Web is on `:3000`, API on `:8000`, MinIO console on `:9001`.

---

## 3. Environment variables that matter

Full list with comments is in `.env.example`. These are the ones that change behaviour.

| Variable | Values | What it does |
| --- | --- | --- |
| `LLM_PROVIDER` | `mock` \| `gemini` \| `vertex` \| `gemini\|vertex\|mock` | Provider or fallback chain. The first one with usable credentials wins. |
| `GEMINI_API_KEY` | key | Google AI Studio key. Simplest real-AI path. |
| `GOOGLE_CLOUD_PROJECT` / `GOOGLE_CLOUD_LOCATION` | project id / `us-central1` | Vertex AI path (ADC auth, no key file). |
| `LLM_MODEL_CHEAP` / `LLM_MODEL_SCORING` | model ids | Pin the models you validated. |
| `DAILY_SPEND_CAP_USD` | number | **Hard** app-level cap. Google budget alerts do not stop spend; this does. |
| `PER_USER_MONTHLY_BUDGET` / `PER_COLLEGE_MONTHLY_BUDGET` | USD | Per-user and per-college caps. |
| `CALIBRATION_PASSED` | `true`/`false` | While `false`, the "scores are being calibrated" banner shows everywhere. |
| `MIN_GROUP_SIZE` | number (default 10) | Below this, officer cells are suppressed. |
| Flags (`*_ENABLED`) | `true`/`false` | Every Phase 2 feature. Off by default. |

### Flags to turn on for real use

```dotenv
INTEGRITY_ENABLED=true          # interview integrity metadata + review queue
ANALYTICS_ENABLED=true          # pseudonymous funnel counts
TRACKS_ENABLED=true             # branch tracks
ROADMAP_ENABLED=true            # domain roadmap engine
HUMAN_MOCK_ENABLED=true         # mentor review requests
MENTOR_REVIEW_ENABLED=true      # mentor console + blind scoring
PEER_ROUNDS_ENABLED=true        # peer practice
LIVE_SESSIONS_ENABLED=true      # live mentor sessions
VOICE_ENABLED=true              # voice interviews
APTITUDE_ENABLED=true           # aptitude tests
CODING_TESTS_ENABLED=true       # coding tests
GD_ENABLED=true                 # group discussion practice
ASSESSMENT_MODE_ENABLED=true    # assessment (proctored metadata) mode
INTEGRITY_SIGNALS_ENABLED=true  # signal collection for assessments
```

---

## 4. Real LLM with a Google AI Studio key (easiest)

1. Open <https://aistudio.google.com/apikey> → **Create API key**.
2. Paste into `.env`:

```dotenv
LLM_PROVIDER=gemini
GEMINI_API_KEY=your-key-here
LLM_MODEL_CHEAP=gemini-2.0-flash-001
LLM_MODEL_SCORING=gemini-2.5-pro
```

3. Restart the API. Check:

```powershell
curl http://localhost:8000/api/v1/config
# env + flags only; no secret is ever returned
```

4. Run one interview in the browser and watch the log line
   `api_started ... llm_provider=gemini`.

> **Model names change.** If a call returns 404, open the Gemini docs, pick a
> current model id and update `LLM_MODEL_CHEAP`/`LLM_MODEL_SCORING`. Nothing else
> changes.

## 5. Real LLM with Vertex AI (production path)

1. Create a Google Cloud project and link billing.
2. Enable the API: `gcloud services enable aiplatform.googleapis.com`.
3. Authenticate locally: `gcloud auth application-default login`.
   For production use a Cloud Run service account (workload identity) — **never a
   key file in the image**.
4. `.env`:

```dotenv
LLM_PROVIDER=vertex
GOOGLE_CLOUD_PROJECT=your-project-id
GOOGLE_CLOUD_LOCATION=asia-south1   # check your model is available in the region
LLM_MODEL_CHEAP=gemini-2.0-flash-001
LLM_MODEL_SCORING=gemini-2.5-pro
```

5. Set a **budget alert** in billing (notification) **and** `DAILY_SPEND_CAP_USD`
   in `.env` (hard stop). Both are required; only the second actually stops spend.

---

## 6. Voice (Phase 2E)

| Variable | Value | Notes |
| --- | --- | --- |
| `STT_PROVIDER` | `mock` \| `google` | `google` uses Cloud Speech-to-Text with ADC. |
| `TTS_PROVIDER` | `mock` \| `google` | `google` uses Cloud Text-to-Speech with ADC. |
| `GOOGLE_STT_LANGUAGE` | `en-IN` | Used when the request has no language. |
| `VOICE_MONTHLY_MINUTES` | number | Per-user minute budget. |

Raw audio is transcribed **in memory** and dropped. A test asserts that the
audio directory never changes after a transcription call.

If your browser blocks the microphone, the recorder falls back to text mode and
says so — a voice interview can never become an unanswerable dead end.

---

## 7. Email and meetings (Phase 2D)

```dotenv
# Mock writes messages to storage/outbox.jsonl — perfect for local tests.
EMAIL_PROVIDER=mock

# Real SMTP (use an app password; SPF + DKIM must be set on the domain)
EMAIL_PROVIDER=smtp
SMTP_HOST=smtp.yourdomain.com
SMTP_PORT=587
SMTP_USER=no-reply@yourdomain.com
SMTP_PASSWORD=app-password
EMAIL_FROM=no-reply@yourdomain.com

# Meeting links: paste an external link template, or keep the mock.
MEETING_PROVIDER=external_link
MEETING_EXTERNAL_URL_TEMPLATE=https://meet.google.com/{code}
```

There is **no in-app video** in this release and recording is off by default.

---

## 8. Code sandbox (Phase 2F)

The API never runs user code. With `JUDGE0_ENABLED=false` (default) the mock
sandbox returns deterministic verdicts and never executes anything. To run real
code, start Judge0 on its own network:

```dotenv
JUDGE0_ENABLED=true
JUDGE0_URL=http://judge0:2358
CODE_MAX_BYTES=60000
```

Docker Compose ships a `judge0` service on the `sandbox` network with no outbound
access. If the sandbox is unavailable the API returns `verdict="unavailable"`
rather than executing locally.

---

## 9. Production checklist (your side of the work)

The app **refuses to start** when `ENV=production` and any of these is wrong:

- [ ] `JWT_SECRET` is at least 32 random characters (`python -c "import secrets;print(secrets.token_urlsafe(48))"`)
- [ ] `LLM_PROVIDER` does **not** resolve to `mock`
- [ ] `DEMO_MODE=false` and `DEBUG=false`
- [ ] `CORS_ORIGINS` lists your real https origin only (no `*`, no localhost)
- [ ] `API_PUBLIC_URL` and `FRONTEND_URL` use `https`
- [ ] `RATE_LIMIT_STORAGE_URI=redis://...` (shared, not `memory://`)
- [ ] `STORAGE_BACKEND=s3` with real credentials, or a managed bucket
- [ ] No seeded demo accounts:
      `python scripts/cleanup_demo_data.py --yes`
- [ ] `CALIBRATION_PASSED=true` only after the mentor calibration report meets
      the target kappa (see `docs/calibration-report.md`)
- [ ] Question bank reviewed: Admin → Content gate shows zero required items
- [ ] Legal pages reviewed (they ship marked **DRAFT**)

Run these before flipping the switch:

```powershell
python scripts/cleanup_demo_data.py --dry-run
python scripts/cleanup_demo_data.py --yes
cd backend; $env:PYTHONPATH="."; ..\.venv\Scripts\python -c "from app.core.config import production_violations; print(production_violations())"
```

`production_violations()` prints a list; it must be **empty**.

---

## 10. Seeding and content

```powershell
# Whole demo world (college, students, resumes, interviews, tracks, mentor)
python scripts/seed_demo_data.py

# Question bank only (safe to re-run)
python scripts/seed_questions.py --if-empty

# CSV imports
python scripts/import_questions_csv.py --file questions.csv --college NOVA
python scripts/import_aptitude_csv.py --file aptitude.csv --college NOVA
```

Every seeded question is `status=draft`. Assessment mode only serves
`status=reviewed` questions in production, so review them in
**Admin → Content gate** before turning assessment mode on.

---

## 11. Calibration and fairness (Phase 2H)

```powershell
# Compare AI scores with blind mentor scores
python scripts/calibration_report.py --out docs/calibration-report.md

# Label bias by language, register, accent and branch
python scripts/fairness_audit.py --synthetic --out docs/fairness-report.md
python scripts/fairness_audit.py --fixture docs/fairness-fixtures/sample.jsonl
```

Both scripts are deterministic on the mock provider, so they run in CI with no
key. Set `CALIBRATION_PASSED=true` only when the calibration table meets the
target kappa on a **frozen, held-out** set.

---

## 12. Tests and quality gates

```powershell
# Backend (no external services, mock LLM, SQLite)
cd backend; $env:PYTHONPATH="."; ..\.venv\Scripts\python -m pytest -q

# Frontend
cd frontend; npx vitest run; npx tsc --noEmit

# Everything through make
make test
make lint
```

What the suite proves:

- 171 route/method pairs reject anonymous callers and students cannot reach staff routes
- 15 adversarial resumes and 8 adversarial answers cannot change a score
- A mentor never sees the AI score before submitting, and human scores never overwrite AI scores
- Small groups are suppressed and differencing is blocked
- Revoking consent takes effect immediately
- Voice audio is never written to disk
- Production configuration with mock/demo/default secrets is refused

---

## 13. Troubleshooting

| Symptom | Fix |
| --- | --- |
| `The AI provider is unavailable` | Key missing or wrong. Check `LLM_PROVIDER` and the key, then `GET /api/v1/config`. |
| `AI is busy right now` | Circuit breaker open after repeated 429s. Wait a minute; check quota. |
| `Monthly AI budget ... exhausted` | Expected. Raise `PER_USER_MONTHLY_BUDGET` or wait for the reset. |
| `PlaceMate has paused AI calls for today` | `DAILY_SPEND_CAP_USD` reached. Raise it deliberately. |
| Score stuck on "Scoring is delayed" | Open the report again; a worker retries every 20 minutes. Check `docker logs worker`. |
| Voice recorder says microphone blocked | Browser permission. The text box still works. |
| Officer sees "Hidden" rows | Working as intended: consent ledger opt-in, not a bug. |
| App refuses to start in production | Read the message. It names the exact variable. |

---

## 14. What you still own

- A real Google Cloud project, billing and budget alerts
- OAuth client and redirect URIs for your domain
- Domain, TLS and an email sender with SPF/DKIM/DMARC
- Mentor recruitment, blind scoring and the calibration run
- Legal review of the DRAFT pages and the college's integrity policy
- Cloud deployment (the app, compose files and CI are ready for it)
