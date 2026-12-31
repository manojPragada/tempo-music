.PHONY: help install dev dev-backend dev-frontend lint test build up down update

BACKEND_PORT ?= 8000

help:
	@echo "Tempo — targets:"
	@echo "  install        install backend (uv) and frontend (npm) deps"
	@echo "  dev-backend    run FastAPI with reload on :$(BACKEND_PORT) (BACKEND_PORT=8010 to change)"
	@echo "  dev-frontend   run Vite dev server on :5173 (proxies /api)"
	@echo "  lint           ruff + mypy + eslint + tsc"
	@echo "  test           pytest + vitest"
	@echo "  build          build frontend and copy into backend/static"
	@echo "  up / down      docker compose up / down"
	@echo "  update         git pull, rebuild, restart"

install:
	cd backend && uv sync --extra dev
	cd frontend && npm install

dev-backend:
	cd backend && APP_BASE_URL=http://localhost:5173 uv run uvicorn app.main:app --reload --port $(BACKEND_PORT)

dev-frontend:
	cd frontend && VITE_API_TARGET=http://localhost:$(BACKEND_PORT) npm run dev

lint:
	cd backend && uv run ruff check . && uv run mypy app
	cd frontend && npm run lint && npm run typecheck

test:
	cd backend && uv run pytest -q
	cd frontend && npm run test

build:
	cd frontend && npm run build
	rm -rf backend/static && cp -r frontend/dist backend/static

up:
	docker compose up -d --build

down:
	docker compose down

update:
	git pull && docker compose up -d --build
