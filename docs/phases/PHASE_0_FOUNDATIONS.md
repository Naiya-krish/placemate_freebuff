# Phase 0 — Foundations

> **State:** ✅ **Complete (100%)**
> **Purpose:** put in place everything that makes every later phase possible — the stack, the
> repository, the safety rails, and the engineering rules themselves.
> **Nothing in this phase is student-facing.**

---

## 1. What this phase had to achieve

Before a single question could be generated, the project needed:

1. A repository layout that survives growth.
2. An engineering authority that a new agent or engineer reads first.
3. A typed, tested stack on both sides.
4. Local run, one command (`make dev`), and one gate (`make test`).
5. Security rails that are on from day one, not retrofitted.
6. Mock-first external services, so nothing blocks on a paid key.

---

## 2. Delivered

### 2.1 Repository and stack

| Area | Choice | Where |
| --- | --- | --- |
| Frontend | Next.js App Router, TypeScript strict, Tailwind, shadcn-style primitives, Framer Motion, Recharts, TanStack Query, Zustand, next-intl | `frontend/` |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, ARQ + Redis, slowapi | `backend/` |
| Data | PostgreSQL + pgvector, Redis, S3-compatible storage (local fallback) | `backend/app/models`, `services/storage.py` |
| AI | Provider-agnostic wrappers; **mock provider is the default** | `backend/app/services/llm/`, `backend/app/providers/` |
| Tooling | Docker, docker-compose, GitHub Actions, ruff, mypy, pytest, eslint, prettier, Vitest, Playwright | `docker-compose.yml`, `.github/workflows/ci.yml`, `Makefile` |

### 2.2 The engineering authority

* **`AGENTS.md`** — §1 what we build · §2 stack · §3 folder layout · §4 how to work · §5 security
  rules · §6 AI rules · §7 fairness rules · §8 UI standards · §9 code quality · §10 report format ·
  §11 definition of done · §12 existing code wins · §13 Google Cloud/Vertex · §14 production safety ·
  §15 product vision and P0–P8 priorities.
* **`CLAUDE.md`** — must stay byte-identical to `AGENTS.md`. *(It drifted once — see Phase A, defect
  D7 — and is now guarded by a test.)*

### 2.3 The documents that govern everything after

`README.md`, `ARCHITECTURE.md` (with ADRs 001–010 inline), `PLANNING.md`, `WORKING.md`,
`SECURITY.md`, `CHECKLIST.md`, `SECURITY_CHECKLIST.md`, `CONTRIBUTING.md`, `CHANGELOG.md`,
`docs/{api,database,deployment,prompts,rubric,readiness}.md`, `docs/PROJECT_MAP.md`,
`docs/BACKLOG.md`, `docs/DATA_INVENTORY.md`.

> **Known gap carried forward:** `AGENTS.md` §8 pointed at `docs/design.md` and §4.5 at
> `docs/adr/`; **neither existed** until Phase A. Logged as risk R11 (docs ahead of code).

### 2.4 Local development ergonomics

| Target | What it does |
| --- | --- |
| `make dev` | API + web + worker + Postgres + Redis from `docker-compose.yml` |
| `make test` | backend pytest + frontend vitest |
| `make lint` | ruff, mypy, eslint, prettier |
| `make production-check` | refuses a production config that is unsafe |

### 2.5 Security rails, from the first commit

* `.env` gitignored; only `.env.example` with placeholders committed.
* `assert_production_safe` refuses to boot with mock LLM, demo login, default secrets, wildcard CORS,
  debug mode.
* PII-redacted structured logging.
* Rate limiting, strict CORS, security headers.
* Input validation via Pydantic; parameterised queries only.
* Upload rules: allow-listed types, magic-byte check, size limit, random names, stored outside root.

### 2.6 Mock-first everything

`LLMProvider`, `STTProvider`, `TTSProvider`, `EmbeddingProvider`, `SandboxProvider`, storage and email
all sit behind an interface with a working mock. **The app and the entire test suite run with no paid
keys.** This is `AGENTS.md` §4.7 and it is why CI can be honest.

---

## 3. Tests introduced

| Test file | Covers |
| --- | --- |
| CI workflow | backend lint/typecheck/test, frontend lint/typecheck/test/build |
| `SecurityTests` baseline | headers, CORS, rate limit smoke |

*(Most substantive tests arrive in Phase 1; Phase 0's own tests are structural — the pipeline and the
production guards.)*

---

## 4. Acceptance criteria — all met

- [x] `make dev` starts from a clean clone
- [x] `make lint` and `make test` pass
- [x] A production config with a mock provider **refuses to start**
- [x] No secret in the repository or its history
- [x] `AGENTS.md` and `CLAUDE.md` describe the same rules
- [x] Every external service has a working mock

---

## 5. Defects found later, traceable to this phase

| # | Defect | Why it matters | Fixed in |
| --- | --- | --- | --- |
| D-P0-1 | `CLAUDE.md` had drifted from `AGENTS.md` (§15 missing) | An agent reading only `CLAUDE.md` never saw the product vision | Phase A (A2) |
| D-P0-2 | `docs/design.md` and `docs/adr/` referenced but absent | A required document could not be read | Phase A (A2) |
| D-P0-3 | `.env.example` carried a real-looking `JWT_SECRET` | Would have *passed* the production guard, because the guard only rejects known placeholders | Phase A (A1) |
| D-P0-4 | `SETUP.md` listed 14 of what became 19 flags | Operators could not discover 5 switches | Phase A |

---

## 6. What remains

**Nothing.** Phase 0 is closed. Its only carry-forward is documentation debt, closed in Phase A.

---

## 7. Why this phase still matters

Every later phase inherits these rails. When Phase B adds model-generated probing, it inherits
fencing, schema validation and the evidence guard. When Phase C adds code execution, it inherits the
"never execute user code in the API process" rule. **None of that had to be invented later.**
