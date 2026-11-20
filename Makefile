SHELL := /bin/bash
COMPOSE := docker compose
BACKEND := cd backend && PYTHONPATH=. ../.venv/bin/python
VENV := .venv
PY := $(VENV)/bin/python
PIP := $(VENV)/bin/pip

.PHONY: help install install-backend install-frontend dev dev-local stop logs build \
	test test-backend test-frontend test-e2e test-security lint lint-backend lint-frontend \
	typecheck migrate migration seed seed-questions seed-phase2 fmt docker-reset \
	secret-scan audit calibration fairness production-check cleanup-demo smoke

help:
	@echo "PlaceMate — make targets"
	@echo "  make dev            Start web, api, worker, postgres(pgvector), redis, minio via docker compose"
	@echo "  make dev-local      Run api + web locally (requires Postgres/Redis or DATABASE_URL sqlite)"
	@echo "  make install        Install backend venv + frontend node_modules"
	@echo "  make test           Backend pytest + frontend vitest"
	@echo "  make test-security  Route authz, injection corpus, tenant isolation only"
	@echo "  make test-e2e       Playwright interview flow (starts servers)"
	@echo "  make lint           ruff + mypy + eslint + prettier check"
	@echo "  make migrate        Alembic upgrade head (docker compose)"
	@echo "  make seed           Idempotent demo seed (docker compose)"
	@echo "  make seed-phase2    Tracks, roadmap roles, tests, GD topics, mentor"
	@echo "  make secret-scan    gitleaks over the repo and history"
	@echo "  make audit          pip-audit + npm audit (fail on high)"
	@echo "  make calibration    AI vs blind human report -> docs/calibration-report.md"
	@echo "  make fairness       Fairness audit -> docs/fairness-report.md"
	@echo "  make production-check  Fail if the config is unsafe for production"
	@echo "  make smoke [API_URL=...]  Live endpoint check against a running API"
	@echo "  make cleanup-demo   Delete seeded demo accounts (supports --dry-run)"
	@echo "  make stop           Stop containers"

install: install-backend install-frontend

install-backend:
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r backend/requirements.txt

install-frontend:
	cd frontend && npm ci

dev:
	$(COMPOSE) up --build

dev-local:
	@echo "Starting API (:8000) and web (:3000). Use 'make stop' or Ctrl-C."
	@$(MAKE) -j2 api-local web-local

api-local:
	cd backend && PYTHONPATH=. ../$(VENV)/bin/uvicorn app.main:app --reload --port 8000

web-local:
	cd frontend && npm run dev

stop:
	$(COMPOSE) down --remove-orphans

logs:
	$(COMPOSE) logs -f --tail=120 api web worker

build:
	$(COMPOSE) build

migrate:
	$(COMPOSE) run --rm api alembic upgrade head

migration:
	@read -p "Migration message: " msg; \
	$(COMPOSE) run --rm api alembic revision --autogenerate -m "$$msg"

seed:
	$(COMPOSE) run --rm api python /app/scripts/seed_demo_data.py

seed-questions:
	$(COMPOSE) run --rm api python /app/scripts/seed_questions.py

seed-phase2:
	cd backend && PYTHONPATH=. ../$(VENV)/bin/python ../scripts/seed_demo_data.py --if-empty

secret-scan:
	@command -v gitleaks >/dev/null 2>&1 && gitleaks detect --no-banner --redact || \
		echo "gitleaks not installed: https://github.com/gitleaks/gitleaks"

audit:
	$(PIP) install pip-audit && $(PIP) run pip-audit -r backend/requirements.txt
	cd frontend && npm audit --audit-level=high

calibration:
	cd backend && PYTHONPATH=. ../$(VENV)/bin/python ../scripts/calibration_report.py

fairness:
	cd backend && PYTHONPATH=. ../$(VENV)/bin/python ../scripts/fairness_audit.py --synthetic

production-check:
	cd backend && PYTHONPATH=. ../$(VENV)/bin/python -c "\
		from app.core.config import production_violations; \
		problems = production_violations(); \
		print('\n'.join(problems) if problems else 'configuration is production-safe'); \
		raise SystemExit(1 if problems else 0)"

cleanup-demo:
	cd backend && PYTHONPATH=. ../$(VENV)/bin/python ../scripts/cleanup_demo_data.py --dry-run
smoke:
	cd backend && PYTHONPATH=. ../$(VENV)/bin/python smoke_check.py --base $(or $(API_URL),http://127.0.0.1:8000)

test: test-backend test-frontend

test-security:
	cd backend && PYTHONPATH=. ../$(VENV)/bin/pytest -q tests/security tests/test_auth_tenancy.py

test-backend:
	cd backend && PYTHONPATH=. ../$(VENV)/bin/pytest -q

test-frontend:
	cd frontend && npm run test -- --run

test-e2e:
	cd frontend && npm run test:e2e

lint: lint-backend lint-frontend

lint-backend:
	cd backend && ../$(VENV)/bin/ruff check . && ../$(VENV)/bin/ruff format --check .
	cd backend && ../$(VENV)/bin/mypy app

lint-frontend:
	cd frontend && npm run lint && npm run format:check

typecheck:
	cd frontend && npm run typecheck

fmt:
	cd backend && ../$(VENV)/bin/ruff check --fix . && ../$(VENV)/bin/ruff format .
	cd frontend && npm run format

docker-reset:
	$(COMPOSE) down -v --remove-orphans
